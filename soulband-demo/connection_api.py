"""Optional TLS listener on the same ASGI application and business runtime."""
import asyncio
from contextlib import contextmanager
import ipaddress
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import time
import uuid

from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import uvicorn
import storage as db
import access
import mobile_api
import prepare_tls
import lan_trust
from members import new_member, require_member
from policy import MAX_ROOM_MEMBERS, MIN_ROOM_MEMBERS

router=APIRouter(prefix='/api/connection',tags=['设备联机'])
FIRST_RUN = os.getenv("SOULBAND_FIRST_RUN") == "1"
EDITION = os.getenv("SOULBAND_EDITION")
PORT = {"user":28766,"developer":38766}.get(EDITION,18766 if FIRST_RUN else 8766)
TLS_DIR = db.DB_PATH.parent / "tls" if FIRST_RUN or EDITION else prepare_tls.TLS
server=None
task=None
listener=None
lock=asyncio.Lock()
certificate=None

def host_only(request):
    if not access.local(request) or not getattr(request.state,'local_demo',False):
        raise HTTPException(403,'设备联机管理仅允许宿主本机操作')

def addresses():
    if os.name=='nt':
        result=subprocess.run(['powershell.exe','-NoProfile','-Command',
            "Get-NetIPAddress -AddressFamily IPv4 | Select-Object -ExpandProperty IPAddress | ConvertTo-Json -Compress"],
            capture_output=True,text=True,timeout=12,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:raise RuntimeError('无法读取网络地址，请检查网络连接')
        values=json.loads(result.stdout or '[]')
        if isinstance(values,str):values=[values]
    else:
        values=[entry[4][0] for entry in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET)]
    found=[]
    for value in values:
        ip=ipaddress.ip_address(value)
        if ip.version==4 and ip.is_private and not(ip.is_loopback or ip.is_link_local or ip.is_unspecified):found.append(str(ip))
    return sorted(set(found))

def prepare(address_list):
    result=prepare_tls.prepare(TLS_DIR,address_list)
    if os.name=='nt':
        identity=subprocess.check_output(['whoami.exe'],text=True,creationflags=subprocess.CREATE_NO_WINDOW).strip()
        for name in ('ca.key','server.key'):
            check=subprocess.run(['icacls.exe',str(TLS_DIR/name),'/inheritance:r','/grant:r',identity+':(F)','*S-1-5-18:(F)'],
                capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
            if check.returncode:raise RuntimeError('不能保护联机私钥，未开启联机')
    return result

class SharedServer(uvicorn.Server):
    @contextmanager
    def capture_signals(self):
        yield
    def install_signal_handlers(self):
        pass

async def stop():
    global server,task,listener
    if server:server.should_exit=True
    if task:
        try:await asyncio.wait_for(asyncio.shield(task),5)
        except asyncio.TimeoutError:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
    if listener:listener.close()
    server=task=listener=None

def device_members():
    state=db.read()
    sessions=[v for v in state.get('client_sessions',{}).values() if v.get('expires',float('inf'))>time.time() and not v.get('demo_seat')]
    mobile=state.get('mobile_sessions',{}).values()
    members=[]
    now = time.time()
    for m in state['members']:
        invites = [v.get('platform') or 'legacy' for v in state.get('access_codes', {}).values()
                   if v['member_id']==m['id'] and v['expires']>now]
        if any(v['member_id']==m['id'] and v['expires']>now for v in state.get('mobile_pair_codes', {}).values()):
            invites.append('phone')
        members.append({'id':m['id'],'name':m['name'],
            'pending_invites':sorted(set(invites)),
            'computer_paired':any(v['member_id']==m['id'] and v.get('platform')=='pc' for v in sessions),
            'web_paired':any(v['member_id']==m['id'] and v.get('platform')=='web' for v in sessions),
            'phone_paired':any(v['member_id']==m['id'] for v in mobile)})
    return members


def describe(request,ips):
    managed=bool(server and server.started and task and not task.done())
    external=request.url.scheme=='https' and not managed
    network_changed=managed and not set(ips).issubset(set((certificate or {}).get('ips',[])))
    if managed:ips=[ip for ip in ips if ip in (certificate or {}).get('ips',[])]
    fingerprint=(certificate or {}).get('ca_sha256')
    if external and not fingerprint:
        try:fingerprint=lan_trust.certificate((TLS_DIR/'soulband-ca.crt').read_text(encoding='ascii'))['ca_sha256']
        except (OSError,ValueError):pass
    return {'enabled':managed or external,'managed':managed,'port':PORT,'network_changed':network_changed,
            'addresses':[f'https://{ip}:{PORT}' for ip in ips],
            'certificate_fingerprint':fingerprint, 'members':device_members(),
            'restart_resets':True}

@router.get('/status')
async def status(request:Request):
    host_only(request)
    try:ips=await asyncio.to_thread(addresses)
    except (OSError,RuntimeError,ValueError,subprocess.SubprocessError) as exc:raise HTTPException(503,str(exc)) from exc
    return describe(request,ips)

@router.post('/start')
async def start(request:Request):
    global server,task,listener,certificate
    host_only(request)
    if db.read().get("room_setup_pending"):
        raise HTTPException(409, "请先创建寝室并选择人数")
    async with lock:
        try:ips=await asyncio.to_thread(addresses)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:raise HTTPException(503,str(exc)) from exc
        if server and server.started and task and not task.done():return describe(request,ips)
        if request.url.scheme=='https':return describe(request,ips)
        if not ips:raise HTTPException(409,'未找到局域网地址，请连接 Wi-Fi、路由器或开启热点')
        try:
            # Bind first: a port conflict must never stop another running host.
            listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
            listener.bind(('0.0.0.0',PORT));listener.listen(128);listener.setblocking(False)
            certificate=await asyncio.to_thread(prepare,ips)
            config=uvicorn.Config(request.app,host='0.0.0.0',port=PORT,lifespan='off',proxy_headers=False,
                ssl_keyfile=str(TLS_DIR/'server.key'),ssl_certfile=str(TLS_DIR/'server.crt'),
                log_level='warning',timeout_graceful_shutdown=2)
            server=SharedServer(config)
            task=asyncio.create_task(server.serve(sockets=[listener]))
            for _ in range(100):
                if server.started:return describe(request,ips)
                if task.done():
                    await task
                    raise RuntimeError('HTTPS 联机入口启动失败')
                await asyncio.sleep(.05)
            raise RuntimeError('HTTPS 联机启动超时')
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
            await stop()
            raise HTTPException(409,'无法开启联机：'+str(exc)) from exc

@router.post('/stop')
async def stop_route(request:Request):
    host_only(request)
    if request.url.scheme=='https':raise HTTPException(409,'请在本机软件窗口关闭联机；旧加密启动器请关闭其控制台')
    async with lock:await stop()
    return {'enabled':False}


class NewRoomInput(BaseModel):
    member_count: int = Field(ge=MIN_ROOM_MEMBERS, le=MAX_ROOM_MEMBERS)
    current_room_id: str | None


def replace_room(body):
    with db.LOCK:
        previous = db.read()
        if previous.get("room_id") != body.current_room_id:
            raise HTTPException(409, "当前寝室已变化，请刷新后重试")
        if previous.get("room_setup_pending"):
            raise HTTPException(409, "请先完成首次建房")
        archive = db.archive_room()

        def save(state, conn):
            room = db.seed(sample_room=False)
            room.update(room_setup_pending=False, room_id=uuid.uuid4().hex, revision=state["revision"])
            room["members"][0]["name"] = state["members"][0]["name"]
            if "avatar" in state["members"][0]:
                room["members"][0]["avatar"]=state["members"][0]["avatar"]
            room["members"].extend(new_member(i, f"成员 {i}") for i in range(2, body.member_count + 1))
            for key in ("guided_start", "profile_ready", "starter_steps", "mode", "model", "model_configured", "model_connection_revision", "api_base_url",
                        "clock", "simulate_devices", "environment"):
                if key in state:
                    room[key] = state[key]
            # The archive already includes the private tables. Clear their live rows for the new room.
            conn.execute("DELETE FROM private_needs")
            conn.execute("DELETE FROM message_senders")
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='frog_memories'").fetchone():
                if state.get("profile_ready"):
                    conn.execute("DELETE FROM frog_memories WHERE owner != 'm1' OR kind != 'personal'")
                else:
                    conn.execute("DELETE FROM frog_memories")
            state.clear()
            state.update(room)
            db.trace(state, "寝室已创建", f"{body.member_count} 人寝室")
            return {"member_count": body.member_count, "previous_archive": str(archive)}

        return db.transact(save)


@router.post('/new-room')
async def new_room(body: NewRoomInput, request: Request):
    host_only(request)
    if request.url.scheme == "https":
        raise HTTPException(409, "请通过本机软件窗口创建新寝室")
    async with lock:
        current = db.read()
        if current.get("room_id") != body.current_room_id:
            raise HTTPException(409, "当前寝室已变化，请刷新后重试")
        if current.get("room_setup_pending"):
            raise HTTPException(409, "请先完成首次建房")
        await stop()
        try:
            return await asyncio.to_thread(replace_room, body)
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(409, "原寝室归档或新寝室保存失败，原有记录已保留") from exc


class PairInput(BaseModel):
    member_id:str
    device:str

@router.post('/pair-code')
def pair_code(body:PairInput,request:Request):
    host_only(request)
    require_member(db.read(),body.member_id)
    if body.device=='phone':result=mobile_api.pair_code(request,body.member_id)
    elif body.device in ('pc','web'):result=access.issue_code(body.member_id,body.device)
    else:raise HTTPException(400,'请选择电脑、Android 手机或浏览器')
    return {**result,'member_id':body.member_id,'device':body.device,'expires_seconds':300,'members':device_members()}

@router.post('/cancel-invite')
def cancel_invite(body: PairInput, request: Request):
    host_only(request)
    if body.device not in ('pc','phone','web','legacy'):
        raise HTTPException(400, '请选择设备类型')
    def change(state):
        require_member(state, body.member_id)
        access.cancel_codes(state, body.member_id, body.device)
        return {'ok': True}
    db.mutate(change)
    return {'ok':True,'members':device_members()}


@router.post('/revoke')
def revoke(body:PairInput,request:Request):
    host_only(request)
    require_member(db.read(),body.member_id)
    if body.device=='phone':mobile_api.revoke(request,body.member_id)
    elif body.device in ('pc','web'):access.revoke_sessions(body.member_id,body.device)
    else:raise HTTPException(400,'请选择设备类型')
    return {'ok':True,'members':device_members()}

class JoinInput(BaseModel):
    member_id:str

@router.post('/join-invitation')
def join_invitation(body:JoinInput,request:Request):
    host_only(request)
    info=describe(request,addresses())
    if not info['enabled'] or not info['addresses']:raise HTTPException(409,'请先开启局域网联机')
    try:pem=(TLS_DIR/'soulband-ca.crt').read_text(encoding='ascii');lan_trust.certificate(pem)
    except (OSError,ValueError) as exc:raise HTTPException(409,str(exc)) from exc
    person=require_member(db.read(),body.member_id)
    login=access.issue_code(body.member_id,'pc')
    expiry=time.time()+login['expires_seconds']
    value=lan_trust.join_invitation(info['addresses'],pem,login['code'],expiry)
    return JSONResponse({'invitation':value,'members':device_members(),'member_id':person['id'],'member_name':person['name'],
                         'expires_at':expiry,'expires_seconds':login['expires_seconds']},
                        headers={'Cache-Control':'no-store'})

@router.get('/ca')
def public_ca(request:Request):
    from fastapi.responses import FileResponse
    host_only(request)
    path=TLS_DIR/'soulband-ca.crt'
    if not path.is_file():raise HTTPException(409,'请先开启联机，准备公有证书')
    return FileResponse(path,filename='soulband-ca.crt',media_type='application/x-x509-ca-cert')

@router.get('/invitation')
def invitation(request:Request,address:str):
    host_only(request)
    info=describe(request,addresses())
    if not info['enabled']:raise HTTPException(409,'请先开启局域网联机')
    try:
        base=lan_trust.address(address)
        if base not in info['addresses']:raise ValueError('请选择当前显示的宿主地址')
        pem=(TLS_DIR/'soulband-ca.crt').read_text(encoding='ascii')
        ca=lan_trust.certificate(pem)
        return {'address':base,'invitation':lan_trust.invitation(base,pem),'ca_sha256':ca['ca_sha256']}
    except (OSError,ValueError) as exc:raise HTTPException(409,str(exc)) from exc
