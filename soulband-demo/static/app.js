'use strict';
const icons = {
  home:'<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1Z"/><path d="M9 21v-8h6v8"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
  chat:'<path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7A8.4 8.4 0 0 1 4 11.5a8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8Z"/><path d="M8 10h8M8 14h5"/>',
  tasks:'<rect x="4" y="5" width="16" height="16" rx="3"/><path d="M9 3h6v4H9ZM8 12l2 2 5-4M8 18h8"/>',
  heart:'<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/>',
  settings:'<path d="m9.5 3-.6 2.1-2 .9-2-.5-2.4 4 1.5 1.5v2l-1.5 1.5 2.4 4 2-.5 2 .9.6 2.1h5l.6-2.1 2-.9 2 .5 2.4-4L20 13v-2l1.5-1.5-2.4-4-2 .5-2-.9-.6-2.1Z"/><circle cx="12" cy="12" r="3"/>',
  bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',
  moon:'<path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8Z"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  spark:'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5ZM20 2v4m-2-2h4"/>',
  arrow:'<path d="M5 12h14m-5-5 5 5-5 5"/>',
  chevron:'<path d="m9 5 7 7-7 7"/>',
  pc:'<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8m-4-4v4"/>',
  phone:'<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M10 18h4"/>',
  check:'<path d="m5 12 4 4L19 6"/>',
  users:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m20 0v-2a4 4 0 0 0-3-3.9M15 3.1a4 4 0 0 1 0 7.8"/><circle cx="9" cy="7" r="4"/>',
  shield:'<path d="m12 3 9 4v6c0 5-9 9-9 9s-9-4-9-9V7Z"/><path d="m8 12 3 3 5-6"/>',
  leaf:'<path d="M20 3C8 1 2 8 6 15s17 2 14-12ZM3 21l12-12"/>',
  edit:'<path d="m16 3 5 5-12 12-6 1 1-6Z"/><path d="m13 6 5 5"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  lock:'<rect x="4" y="10" width="16" height="11" rx="3"/><path d="M8 10V6a4 4 0 0 1 8 0v4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  send:'<path d="m22 2-7 20-4-9-9-4Z"/><path d="m22 2-11 11"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>',
  refresh:'<path d="M20 7v5h-5M4 17v-5h5"/><path d="M6 6a8 8 0 0 1 13 2M5 16a8 8 0 0 0 13 2"/>',
  wallet:'<rect x="3" y="5" width="18" height="15" rx="3"/><path d="M3 8V5a2 2 0 0 1 2-2h12m4 8h-6v5h6m-3-2.5h.1"/>',
};
const icon = (name, size=19) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.info}</svg>`;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pages = {room:['奶蛙','heart'], overview:['寝室概览','grid'], models:['模型连接','spark'], agreement:['诉求与公约','chat'], affairs:['公共事务','tasks'], workflows:['协商与工具','chat'], private:['私密沟通','heart'], connection:['设备联机','pc'], settings:['演示与设置','settings']};
const navGroups = [['从这里开始',['overview','models']],['一起生活',['agreement','affairs','workflows']],['我的空间',['private','connection','settings']]];
function emptyBillDraft(){return {title:'',amount:'',participants:null,manual:{}};}
const ui = {billDraft:emptyBillDraft(),page:'overview', member:localStorage.getItem('soulband-member') || 'm1', state:null, busy:false, busyLabel:'', demand:'', privateText:'', privateStyle:'gentle', privateReply:'', privateRecipient:'', privateRequest:'', privateContext:'', proposal:null, inbox:false, error:null};
const deviceType = new URLSearchParams(location.search).get('device') === 'phone' ? 'phone' : 'pc';
const signalOptions = [['active','活动'],['idle','无操作'],['unknown','未知']];
let toastTimer, pollInFlight=false, seenNotifications=new Set();
// A full re-render between mousedown and mouseup cancels the browser's click, which
// looked like "the button needs several clicks". Defer paints while a press is open.
let pointerActive=false, pendingPaint=false, flushTimer;

function formatIdle(seconds){if(seconds===null||seconds===undefined)return '不可用';const n=Math.floor(seconds);return n<60?n+' 秒':Math.floor(n/60)+' 分 '+n%60+' 秒';}
function memberSensingHint(){
  return ui.state.identity?.platform==='pc'
    ? '使用宿伴窗口顶部的「采集这台电脑状态」开启或暂停采集。'
    : '网页可查看设备状态。Windows 采集需通过宿伴桌面端加入；Android 采集需使用原生应用。';
}
function sensorBanner(){
  if(!ui.state.identity?.local_demo){
    if(ui.state.identity?.seat)return '';
    return `<div class="sensor-banner"><div>${icon('pc',17)}<span><strong>成员设备状态</strong><small>${memberSensingHint()}</small></span></div></div>`;
  }
  const cfg=ui.state.local_sensor,owner=cfg?.member_id?person(cfg.member_id):null;
  return `<div class="sensor-banner"><div>${icon('pc',17)}<span><strong>${cfg?.enabled?'Windows 真实采集中 · '+esc(owner.name):'Windows 真实感知已接入'}</strong><small>每位成员可在自己的宿伴客户端开启采集，此处显示寝室内各设备的状态。</small></span></div>${button('设备感知设置','to-settings','small secondary','settings')}</div>`;
}
function hostSensingButton(){
  const cfg=ui.state.local_sensor;
  if(!ui.state.identity?.local_demo||!cfg.available||deviceType==='phone')return '';
  const collectingMine=cfg.enabled&&cfg.member_id===ui.member;
  return button(collectingMine?'暂停采集':'绑定这台电脑',collectingMine?'pause-sensing':'start-sensing','small secondary','pc');
}
function sensingPayload(enabled,panel){
  const cfg=ui.state.local_sensor;
  return {enabled,expected_generation:cfg.generation,
    active_within_seconds:Number(panel?.querySelector('#sensor-active-window')?.value??cfg.active_within_seconds),
    rest_after_seconds:Number(panel?.querySelector('#sensor-rest-window')?.value??cfg.rest_after_seconds)};
}
function deviceControl(m,d){
  if(['windows_live','android_live'].includes(d.source)){
    return `<div class="device-control live-device" data-live-device="${m.id}:${d.id}" title="${esc(d.error||'原生设备信号')}">${icon(d.id,12)}<span data-live-label>${liveSignalLabel(d)}</span><b>实测</b></div>`;
  }
  const paired=(d.id==='pc'?ui.state.windows_paired:ui.state.mobile_paired)?.includes(m.id);
  if(paired||!ui.state.simulate_devices||!ui.state.identity?.local_demo){
    return `<div class="device-control" data-device-status="${m.id}:${d.id}">${icon(d.id,12)}<span>${d.id==='pc'?'电脑':'手机'} · ${paired?'已配对，暂无数据':'暂无数据'}</span></div>`;
  }
  const label=`${esc(m.name)} ${d.label} 模拟信号`;
  const current=(signalOptions.find(s=>s[0]===d.signal)||signalOptions[2])[1];
  return `<div class="signal-picker" title="${label}">${icon(d.id,12)}<button type="button" class="signal-trigger" data-action="signal-toggle" data-signal-member="${m.id}" data-device="${d.id}" aria-label="${label}" aria-haspopup="listbox" aria-expanded="false" aria-controls="signal-menu-${m.id}-${d.id}"><span class="signal-value">${current}</span><span class="signal-caret" aria-hidden="true"></span></button><span class="sim-label">模拟</span><ul class="signal-menu" id="signal-menu-${m.id}-${d.id}" role="listbox" hidden>${signalOptions.map(([v,l])=>`<li role="option" data-action="signal-option" data-signal-value="${v}" data-signal-member="${m.id}" data-device="${d.id}" aria-selected="${d.signal===v}">${l}</li>`).join('')}</ul></div>`;
}
function closeSignalMenus(){document.querySelectorAll('.signal-menu:not([hidden])').forEach(menu=>{menu.hidden=true;menu.parentElement.querySelector('.signal-trigger')?.setAttribute('aria-expanded','false');});}
function mobilePanel(){
  const paired=ui.state.mobile_paired?.includes(ui.member);
  const phone=me().devices.find(d=>d.id==='phone');
  const code=ui.mobileCode?.member===ui.member?ui.mobileCode:null;
  const disabled=deviceType==='phone';
  return `<section class="card panel mobile-panel"><div class="panel-title">${icon('phone',17)}原生 Android 配对与采集<span class="tag ${paired?'green':'gray'}">${paired?'手机已配对':'待配对'}</span></div><p class="panel-sub">先启动局域网联调服务，将 APK 安装到 Android 手机；为当前成员生成一次性配对码，在手机填写宿主局域网地址和配对码。</p><div class="sensor-actions">${button('为'+esc(me().name)+'生成手机配对码','mobile-code','','phone',disabled?'disabled data-fixed-disabled="true"':'')}${button('解除当前成员手机配对','mobile-revoke','secondary','',!paired||disabled?'disabled data-fixed-disabled="true"':'')}${button('当前身份手机切回模拟','simulate-phone','ghost small','',paired?'disabled data-fixed-disabled="true"':'')}</div>${code?`<div class="sensor-reading"><strong>一次性配对码：<code class="pairing-code">${esc(code.code)}</code></strong><p>仅用于 ${esc(me().name)}，5 分钟内有效。请勿把配对码发给无关人员。</p></div>`:''}${phone.source==='android_live'?`<div class="sensor-reading"><strong>Android 原生来源 · ${phone.stale?'暂停 / 数据过期':'近期有采样'}</strong><p>${esc(phone.error||'锁屏：'+(phone.locked?'是':'否')+' · 屏幕交互态：'+(phone.interactive?'亮屏':'熄屏'))}</p></div>`:''}<div class="panel-tip">需要手机开启采集及通知权限；缺少权限或数据过期时显示未知。</div></section>`;
}
function sensorDetails(m){
  if(window.milkTheme&&ui.page==='overview')return '';
  return m.devices.filter(d=>['windows_live','android_live'].includes(d.source)).map(d=>`<div class="sensor-details" data-live-idle="${m.id}:${d.id}">${d.id==='pc'?'电脑':'手机'}实测：${liveDetailText(d)}<br><span>来源：${d.id==='pc'?'Windows API':'Android 原生 APK'}</span></div>`).join('');
}
function sensingPanel(){
  if(!ui.state.identity?.local_demo){
    const current=me();
    return `<section class="card panel sensing-panel"><div class="panel-title">${icon('pc',17)}我的设备状态</div><p class="panel-sub">${memberSensingHint()}</p>${sensorDetails(current)}<div class="device-row">${current.devices.map(d=>deviceControl(current,d)).join('')}</div></section>`;
  }
  const cfg=ui.state.local_sensor;const owner=cfg.member_id?person(cfg.member_id):null;const pc=owner?.devices.find(d=>d.id==='pc');
  const disabled=!cfg.available||deviceType==='phone';
  return `<section class="card panel sensing-panel"><div class="panel-title">${icon('pc',17)}电脑状态采集<span class="tag ${cfg.enabled?'green':'gray'}">${cfg.enabled?'采集中':'未开启 / 已暂停'}</span></div><p class="panel-sub">切换成员后，当前成员的采集会暂停。</p>
  <div class="sensor-reading"><strong>${owner?'当前绑定：'+esc(owner.name):'尚未绑定成员'}</strong><p>${pc?.source==='windows_live'?`电脑信号：${esc(({active:'近期有操作',idle:'持续无操作',away:'暂未操作，尚不足以判断休息',unknown:'未知'})[pc.signal])}<br>输入空闲：${formatIdle(pc.idle_seconds)} · 锁屏：${pc.locked===true?'是':pc.locked===false?'否':'未知'}<br>${pc.error?esc(pc.error):pc.stale?'数据已过期':'已收到本机状态'}`:'开启后会显示实际输入空闲时长与锁屏状态。'}</p></div>
  <div class="inline-fields"><div class="field"><label for="sensor-active-window">近期操作窗口（秒）</label><input id="sensor-active-window" type="number" min="1" max="300" value="${cfg.active_within_seconds}"></div><div class="field"><label for="sensor-rest-window">持续无操作观察时间（秒）</label><input id="sensor-rest-window" type="number" min="30" max="7200" value="${cfg.rest_after_seconds}"></div></div>
  <div class="sensor-actions">${button(cfg.enabled&&cfg.member_id===ui.member?'保存参数并继续采集':'绑定到'+esc(me().name)+'并开始采集','start-sensing','','pc',disabled?'disabled data-fixed-disabled="true"':'')}${button('暂停采集','pause-sensing','secondary','',!cfg.enabled||disabled?'disabled data-fixed-disabled="true"':'')}${window.milkTheme?'':button('当前身份电脑切回模拟','simulate-pc','ghost small','',cfg.enabled&&cfg.member_id===ui.member?'disabled data-fixed-disabled="true"':'')}</div>
  <div class="panel-tip">只采集输入空闲和锁屏状态，不采集按键内容、屏幕或应用明细。</div>${disabled?'<p class="fineprint mt-3">请在宿主 Windows 的本机页面控制采集；手机入口不能采集 Android 状态。</p>':''}</section>`;
}

function toast(text){const box=document.getElementById('toast');box.textContent=text;box.classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>box.classList.remove('visible'),5000);}
async function api(path, method='GET', data){
  const token=sessionStorage.getItem('soulband-token');
  const response=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json','X-Member-Id':ui.member,...(token?{Authorization:'Bearer '+token}:{})},...(data!==undefined?{body:JSON.stringify(data)}:{})});

  let result;try{result=await response.json();}catch{throw Error('服务返回异常，请检查启动窗口。');}
  if(response.status===401&&result.local_login){showLocalLogin();throw Error('请登录本机账户');}
  if(response.status===401){if(typeof loginView==='function')loginView();throw Error('请使用宿主机生成的登录码登录');}
  if(!response.ok){throw Error(typeof result.detail==='string'?result.detail:'输入格式不正确，请检查填写内容。');}return result;
}
function person(id){return ui.state?.members?.find(m=>m.id===id)||{id:String(id||''),name:id==='m4'?'往期成员':('成员 '+(id||'')),color:'slate',avatar:'initial',devices:[],title:''};}
function me(){return ui.state?.members?.find(m=>m.id===ui.member)||ui.state?.members?.[0]||person(ui.member);}
function active(){return ui.state.proposals.find(p=>p.id===ui.state.active_id);}
function latest(){return ui.state.proposals.at(-1);}
function avatar(m,cls=''){
  const color=esc(m?.color||'');
  const value=typeof m?.avatar==='string'?m.avatar:'initial';
  const image=(src,extra='')=>`<div class="avatar ${color} ${cls}" style="border-radius:50%;overflow:hidden"><img class="avatar-img" alt="" src="${esc(src)}" style="width:100%;height:100%;display:block;object-fit:cover;object-position:center;border-radius:50%;${extra}"></div>`;
  if(value.startsWith('custom:')){
    const filename=value.slice(7);
    if(filename)return image('/api/avatars/'+encodeURIComponent(filename));
  }
  if(value==='big')return image('/static/milk/big-frog.jpg');
  if(['little','milk_egg','milk_dog','milk_capy','milk_mouse','soy_milk'].includes(value)){
    return image(`/static/milk/avatars/${value}.jpg`);
  }
  const face=esc(Array.from((m?.name||'').trim()).at(-1)||'我');
  return `<div class="avatar ${color} ${cls}">${face}</div>`;
}
function titleBadge(member){
  const title=String(member?.title??'').trim();
  if(!title)return '';
  return `<span class="title-capsule" data-title-badge>${icon('spark',11)}${esc(title)}</span>`;
}
function syncEquippedTitle(result){
  if(!result||!ui.state?.identity)return;
  const identity=ui.state.identity;
  if(Array.isArray(result.achievement_items)){
    identity.achievement_items=result.achievement_items;
    identity.achievements=result.achievement_items.filter(item=>item.unlocked).map(item=>item.key);
  }
  if(Object.prototype.hasOwnProperty.call(result,'equipped_title'))identity.equipped_title=result.equipped_title||null;
  const mine=person(ui.member);
  if(mine)mine.title=identity.equipped_title?.title||'';
}
function modeTag(){return `<span class="mode-tag ${['ollama','external'].includes(ui.state.mode)?'real':''}">${icon(ui.state.mode==='demo'?'spark':'shield',12)}${modelLabel()}</span>`;}
function empty(text,name='leaf'){return `<div class="empty">${icon(name,27)}${text}</div>`;}
function button(text,action,kind='',name='',attrs=''){return `<button type="button" class="btn ${kind}" data-action="${action}" ${attrs} ${ui.busy?'disabled':''}>${name?icon(name,15):''}${text}</button>`;}
function guide(title,steps,hint){return `<section class="guide" aria-label="${esc(title)}"><div class="guide-title">${icon('spark',15)}${esc(title)}</div><div class="guide-steps">${steps.map(([text,state],i)=>`${i?'<span class="guide-arrow">›</span>':''}<span class="guide-step ${state||''}">${state==='done'?icon('check',12):''}${esc(text)}</span>`).join('')}</div><p class="guide-hint">${hint}</p></section>`;}
function go(page){ui.tour=null;ui.bookOpen=false;ui.page=page;ui.inbox=false;pendingPaint=false;render();if(page==='connection')loadConnection();window.scrollTo(0,0);}

const busyLabels={analysis:'判断寝室状态并安排提醒',proposal:'综合需求生成公约草案'};
function busyBarText(runtime){
  if(!runtime?.busy)return '';
  if(window.milkTheme)return ({analysis:'正在检查提醒',proposal:'正在生成公约草案'})[runtime.busy_task]||'奶蛙正在处理';
  return '宿主正在'+(busyLabels[runtime.busy_task]||'处理模型任务')+'，页面可以继续浏览；模型返回后按钮会自动恢复。';
}
function updateRuntimeBar(){
  if(ui.gift||ui.tour||ui.bookOpen)return;
  const text=busyBarText(ui.state?.runtime);
  let bar=document.getElementById('runtime-busy');
  if(!text){if(bar)bar.remove();return;}
  if(!bar){
    const content=document.querySelector('.content');
    if(!content)return;
    bar=document.createElement('div');bar.id='runtime-busy';bar.className='model-state';
    bar.setAttribute('role','status');content.prepend(bar);
  }
  if(bar.dataset.text!==text){bar.dataset.text=text;bar.innerHTML=`<i class="spinner"></i>${esc(text)}`;}
}
function showActionBusy(text){
  if(!text)return;
  const content=document.querySelector('.content');if(!content)return;
  let bar=document.getElementById('action-busy');
  if(!bar){
    bar=document.createElement('div');bar.id='action-busy';bar.className='model-state';
    bar.setAttribute('role','status');content.prepend(bar);
  }
  bar.innerHTML=`<i class="spinner"></i>${esc(text)}`;
}
function hideActionBusy(){document.getElementById('action-busy')?.remove();}
function liveSignalLabel(d){
  if(d.stale)return '已过期 / 已暂停';
  return ({active:'近期有操作',idle:'持续无操作',away:'暂未操作',unknown:'未知'})[d.signal]||'未知';
}
function liveDetailText(d){
  if(d.error)return esc(d.error);
  if(d.stale)return '暂停或数据过期';
  return `无操作 ${formatIdle(d.idle_seconds)} · ${d.locked===true?'已锁屏':d.locked===false?'未锁屏':'锁屏未知'}`;
}
// Poll replies stay "unchanged" for device timestamps only; patch those labels in
// place so the page does not have to be rebuilt every three seconds.
function applyLive(live){
  if(!live||ui.gift||ui.tour||ui.bookOpen)return;
  for(const d of live.devices||[]){
    const key=d.member_id+':'+d.device_id;
    document.querySelectorAll(`[data-live-device="${key}"] [data-live-label]`).forEach(el=>{
      const text=liveSignalLabel(d);if(el.textContent!==text)el.textContent=text;
    });
    document.querySelectorAll(`[data-live-idle="${key}"]`).forEach(el=>{
      const text=`${d.device_id==='pc'?'电脑':'手机'}实测：${liveDetailText(d)}<br><span>来源：${d.device_id==='pc'?'Windows API':'Android 原生 APK'}</span>`;
      if(el.dataset.text!==text){el.dataset.text=text;el.innerHTML=text;}
    });
  }
  if(ui.state&&live.runtime)ui.state.runtime={...(ui.state.runtime||{}),...live.runtime};
  updateRuntimeBar();
}

let guideGeneration=0;
async function refresh(force=true){
  if(ui.localLocked)return;
  const generation=guideGeneration;
  const previousGrowth=ui.state?.identity?.growth;
  const previous=ui.state?.revision;
  const affairsKey=s=>s?JSON.stringify([s.tasks,s.task_settings,s.bills,s.swaps,s.members.map(m=>[m.id,m.name,m.color,m.avatar]),s.identity,s.mode,s.runtime?.error,s.reminders.filter(n=>!n.read).map(n=>n.id)]):null;
  const previousAffairs=ui.page==='affairs'?affairsKey(ui.state):null;
  const previousConnection=JSON.stringify([ui.state?.mode,ui.state?.model,ui.state?.api_base_url,ui.state?.api_key_saved,ui.state?.identity?.local_demo,ui.state?.room_setup_pending]);
  const previousView=JSON.stringify([ui.state?.clock,ui.state?.members,ui.state?.analysis?.context_key,ui.state?.local_sensor]);
  const role=ui.member;
  const received=await api('/state'+(force||!ui.state?'':`?since=${ui.state.revision}`));
  if(role!==ui.member||generation!==guideGeneration)return;
  document.getElementById('connection-error')?.remove();
  ui.error=null;
  if(received.unchanged){
    if(ui.state){
      ui.state.runtime=received.runtime;
      if(received.identity){
        const oldGrowth=ui.state.identity?.growth;
        ui.state.identity={...ui.state.identity,...received.identity};
        window.milkTheme?.checkAchievements?.(ui.state.identity,previous!==undefined);
        if(!ui.tour&&window.milkTheme&&JSON.stringify(oldGrowth)!==JSON.stringify(ui.state.identity.growth))updateGuide();
      }
      applyLive(received.live);
    }
    return;
  }
  if(ui.member!==received.identity?.member_id||ui.state?.room_id!==received.room_id)ui.homeDraft='';
  ui.state=received;ui.member=received.identity?.member_id||ui.member;ui.error=null;
  window.milkTheme?.checkAchievements?.(ui.state.identity,previous!==undefined);
  if(!force&&ui.page==='affairs'&&previousAffairs===affairsKey(received)){
    applyLive(received.live);
    return;
  }
  if(previous===undefined&&ui.state.mode==='external'&&/^https?:\/\//i.test(ui.state.model))ui.page='models';
  for(const n of ui.state.reminders){
    if(!window.soulbandCompanion&&!seenNotifications.has(n.id)&&previous!==undefined&&!n.read&&n.devices.includes(deviceType)) toast(n.message);
    seenNotifications.add(n.id);
  }
  if(!force&&(ui.bookOpen||ui.tour||ui.gift)&&received.identity?.starter&&!received.room_setup_pending){
    pendingPaint=true;
    if(ui.bookOpen&&JSON.stringify(previousGrowth)!==JSON.stringify(received.identity.growth))updateGuide();
    return;
  }
  // Device sampling and room activity must not replace an open connection form.
  const connectionView=ui.page==='models'||(ui.state.mode==='unconfigured'&&ui.state.identity?.local_demo&&!ui.skipModelSetup);
  const sameConnection=previousConnection===JSON.stringify([ui.state.mode,ui.state.model,ui.state.api_base_url,ui.state.api_key_saved,ui.state.identity?.local_demo,ui.state.room_setup_pending]);
  if(!force&&connectionView&&sameConnection&&ui.page!=='connection')return;
  const typing=!!document.querySelector('#password-form[open],details[open] #password-form')||['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName)||!!document.querySelector('.signal-menu:not([hidden])');
  const changedView=previousView!==JSON.stringify([ui.state.clock,ui.state.members,ui.state.analysis?.context_key,ui.state.local_sensor]);
  if(force || previous!==ui.state.revision || changedView){
    if(!force&&(pointerActive||typing||document.getElementById('modal').open||ui.busy||document.body.dataset.selectMenuOpen)){
      // Repaint as soon as the press/caret/modal/busy state clears instead of throwing
      // the update away; otherwise a slow tick could freeze the page visibly.
      pendingPaint=true;
    }else{
      pendingPaint=false;
      render();
    }
  }else{
    applyLive(received.live);
  }
}
async function act(fn, success, busyText){
  if(ui.busy){toast('正在处理，请稍候。');return;}
  ui.busy=true;
  document.querySelectorAll('button[data-action]:not(#starter-slot *):not(.nav [data-action="nav"])').forEach(b=>b.disabled=true);
  document.body.setAttribute('aria-busy','true');
  showActionBusy(busyText);
  try{const result=await fn();ui.busy=false;hideActionBusy();await refresh();if(success)toast(typeof success==='function'?success(result):success);return result;}
  catch(error){ui.busy=false;hideActionBusy();toast(error.message);try{await refresh();}catch{ui.error=error.message;render();}}
  finally{ui.busy=false;hideActionBusy();document.body.removeAttribute('aria-busy');document.querySelectorAll('button[data-action]').forEach(b=>{if(b.dataset.fixedDisabled!=='true')b.disabled=false;});}
}

document.addEventListener('pointerdown',()=>{pointerActive=true;},{passive:true});
function flushPendingPaint(){
  pointerActive=false;
  const typing=!!document.querySelector('#password-form[open],details[open] #password-form')||['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName);
  if(!pendingPaint||ui.gift||ui.tour||ui.bookOpen||ui.busy||typing||document.getElementById('modal').open||document.body.dataset.selectMenuOpen)return;
  pendingPaint=false;
  render();
}
['pointerup','pointercancel'].forEach(name=>document.addEventListener(name,()=>{
  // The click event is dispatched right after pointerup; painting synchronously here
  // would replace the node before the browser sends the click.
  clearTimeout(flushTimer);
  flushTimer=setTimeout(()=>{if(pendingPaint)flushPendingPaint();else pointerActive=false;},250);
},{passive:true}));

function render(){
  if(ui.localLocked)return;
  // Patch the existing tree and keep the parts of
  // the view the user is holding on to: scroll position, focus and text caret.
  const scroller=document.querySelector('.content');
  const scroll=scroller?scroller.scrollTop:0;
  const pageY=window.scrollY;
  const focused=document.activeElement;
  const focusId=focused&&focused.id&&focused!==document.body?focused.id:null;
  const selection=focusId&&typeof focused.selectionStart==='number'?[focused.selectionStart,focused.selectionEnd]:null;
  const visiting=ui.justVisited&&ui.tour===ui.page;
  paint();
  if(visiting)return;
  const again=document.querySelector('.content');
  if(again&&scroll)again.scrollTop=scroll;
  if(Math.abs(window.scrollY-pageY)>1)window.scrollTo({top:pageY});
  if(focusId){
    const el=document.getElementById(focusId);
    if(el&&el!==document.activeElement){
      try{el.focus({preventScroll:true});if(selection&&typeof el.setSelectionRange==='function')el.setSelectionRange(selection[0],selection[1]);}catch{}
    }
  }
}

function paint(){
  if(!ui.state){document.getElementById('app').innerHTML=`<div class="boot">${esc(ui.error||'正在连接寝室…')}<br><br><button class="btn" onclick="location.reload()">重新连接</button></div>`;return;}
  if(window.milkTheme&&ui.state.room_setup_pending&&ui.state.identity?.local_demo&&ui.page!=='connection'){
    patchApplication(milkTheme.welcome());return;
  }
  if(ui.state.mode==='unconfigured'&&ui.state.identity?.local_demo&&!ui.skipModelSetup&&ui.page!=='connection'){
    patchApplication(modelSetupPage());return;
  }
  const current=me();const unread=ui.state.reminders.filter(n=>!n.read).length;
  const roomName=ui.state.room_name||'我们的寝室';
  if(window.milkTheme)pages.overview[0]=roomName;
  document.title=roomName+' · 宿伴 Soulband';
  const section=window.milkTheme?(ui.page==='settings'&&ui.settingsSection==='activity'?'overview':{room:'private',models:'settings',connection:'settings',workflows:'agreement'}[ui.page]||ui.page):ui.page;
  const navButton=(id,[title,name])=>`<button type="button" data-action="nav" data-page="${id}" class="${section===id&&!ui.inbox?'active':''}" ${section===id?'aria-current="page"':''}>${icon(name,20)}<span>${esc(title)}</span></button>`;
  const navHtml=navGroups.map(([label,ids])=>`${ids.filter(id=>pages[id]).map(id=>navButton(id,pages[id])).join('')}`).join('');
  const guide=window.milkTheme?.starter()||'';
  patchApplication(`<div class="layout"${ui.bookOpen&&guide?' inert':''}>
  <aside class="sidebar"><div class="brand"><div class="brand-mark">${icon('home',27)}</div><div class="brand-name">宿伴</div></div>
    <nav class="nav" aria-label="主导航">${navHtml}</nav>${window.milkTheme?milkTheme.account(current,unread):''}
    <div class="side-bottom"><div class="room-pill"><div class="room-icon">${icon('home',19)}</div><div><strong>${esc(roomName)}</strong></div></div></div>
  </aside><main class="main"><header class="topbar"><div class="crumb">${esc(roomName)} ${icon('chevron',12)} <b>${ui.inbox?'提醒收件箱':esc(pages[ui.page][0])}</b></div>
    ${window.milkTheme?'':`    <div class="top-actions"><button class="btn small secondary model-connection-shortcut" data-action="to-models">${icon('spark',15)}切换模型来源</button>${modeTag()}${ui.state.identity?.seat?`<span class="tag" title="这台电脑上的独立演示座位 ${esc(ui.member)}">同机座位 · ${esc(current.name)}</span>`:''}<button class="inbox-button" type="button" data-action="inbox" title="我的提醒" aria-label="我的提醒">${icon('bell',20)}${unread?`<span class="count">${unread}</span>`:''}</button><div class="identity">${avatar(current)}<select id="identity-select" aria-label="切换演示成员身份">${ui.state.members.map(m=>`<option value="${m.id}" ${m.id===ui.member?'selected':''}>${m.name} · 演示身份</option>`).join('')}</select></div></div>`}

  </header><div class="content ${!ui.inbox&&['agreement','affairs'].includes(ui.page)?'reading-page':''}" data-page-view="${ui.inbox?'inbox':esc(ui.page)}">${ui.error?`<div class="error-bar">${esc(ui.error)}</div>`:''}${ui.state.runtime.error?`<div class="error-bar">${esc(ui.state.runtime.error)}</div>`:''}
  ${ui.inbox?inboxPage():({room:()=>heading((typeof activeManualPet==='function'?activeManualPet(ui.state.identity?.growth)?.name:'奶蛙')+'的小屋')+'<div id="frog-room-slot"></div>',overview:overviewPage,models:modelsPage,agreement:agreementPage,affairs:affairsPage,workflows:()=>window.milkTheme?agreementPage():workflowPage(),private:()=>window.milkTheme?(heading((typeof activeManualPet==='function'?activeManualPet(ui.state.identity?.growth)?.name:'奶蛙')+'的小屋')+'<div id="frog-room-slot"></div>'):privatePage(),settings:settingsPage,connection:connectionPage}[ui.page])()}
  </div></main></div><div id="starter-slot">${guide}</div>`);
  syncGuide();
  if(!window.milkTheme&&!ui.state.identity?.local_demo){const picker=document.getElementById('identity-select');picker.disabled=true;picker.options.length=0;picker.add(new Option(current.name+(ui.state.identity?.seat?' · 同机座位':' · 已配对'),current.id));}
  updateRuntimeBar();
}

// Only the guide changes when opening, closing or acknowledging a lesson.
function updateGuide(){
  const slot=document.getElementById('starter-slot');
  if(!slot)return;
  patchApplication(milkTheme.starter(),slot);
  document.querySelector('.guide-focus')?.classList.remove('guide-focus');
  syncGuide();
}

function syncGuide(){
  const manual=document.querySelector('.manual-layer,.gift-scene');
  const layout=document.querySelector('.layout');
  if(!layout)return;
  document.body.classList.toggle('manual-open',!!manual);
  layout.querySelectorAll('[inert]').forEach(el=>{el.inert=false;});
  layout.querySelectorAll('.guide-focus').forEach(el=>el.classList.remove('guide-focus'));
  if(layout.inert!==!!manual)layout.inert=!!manual;
  if(manual){
    if(!manual.contains(document.activeElement))(manual.hasAttribute('tabindex')?manual:manual.querySelector('.manual-close')||manual.querySelector('button')).focus({preventScroll:true});
  }
  if(!ui.tour||ui.inbox){guideResize.disconnect();return;}
  const steps=exercises[ui.tour],n=ui.lesson;
  const panel=document.getElementById('practice-panel');
  const selector=steps[n]?.[0]||'.practice-result';
  let target=null;
  if(n<0){
    if(ui.tour==='connection'){
      target=(ui.page==='settings'||ui.page==='connection')
        ?document.querySelector('.settings-menu [data-action="to-connection"]')
        :document.querySelector('.nav [data-page="settings"]');
    }else{
      target=document.querySelector(`.nav [data-page="${ui.tour}"]`);
    }
  }else{
    target=panel?.querySelector(selector);
  }
  if(panel){
    const result=panel.querySelector('.practice-result');
    for(const field of [...panel.children].slice(1)){
      field.inert=field!==target;
      field.hidden=(field===result)!==(target===result);
    }
    if(target===result)practiceResult(panel,n,n===steps.length);
  }
  if(target){
    // Keep the practice path and the separate guide controls interactive.
    for(let node=panel||target;node!==layout&&layout.contains(node);node=node.parentElement){
      for(const sibling of node.parentElement.children)if(sibling!==node)sibling.inert=true;
    }
    target.classList.add('guide-focus');
    if(ui.justVisited){
      const rect=target.getBoundingClientRect();
      const bottom=innerWidth<850?innerHeight*.60:innerHeight-16;
      if(n<0||rect.top<12||rect.bottom>bottom)
        target.scrollIntoView({block:n<0?'nearest':'center',inline:'nearest',behavior:'instant'});
    }
    positionGuide();
    guideResize.disconnect();
    guideResize.observe(target);
    guideResize.observe(document.querySelector('.guide-note'));
  }
  ui.justVisited=false;
}

// A single clear window above the whole page also works for clipped, sticky navigation.
function positionGuide(){
  const shade=document.querySelector('.guide-shade');
  const target=document.querySelector('.guide-focus');
  if(!shade||!target)return;
  const r=target.getBoundingClientRect();
  const pad=target.closest('.nav')?0:7;
  // Bound paint to the viewport, including when the target is partly offscreen.
  const w=shade.clientWidth,h=shade.clientHeight;
  const x1=Math.max(0,Math.floor(r.left-pad)),x2=Math.min(w,Math.ceil(r.right+pad));
  const y1=Math.max(0,Math.floor(r.top-pad)),y2=Math.min(h,Math.ceil(r.bottom+pad));
  const radius=Math.min(10,(x2-x1)/2,(y2-y1)/2);
  const hole=radius>0?`M${x1+radius} ${y1}H${x2-radius}Q${x2} ${y1} ${x2} ${y1+radius}
    V${y2-radius}Q${x2} ${y2} ${x2-radius} ${y2}H${x1+radius}Q${x1} ${y2} ${x1} ${y2-radius}
    V${y1+radius}Q${x1} ${y1} ${x1+radius} ${y1}Z`:'';
  const path=shade.firstElementChild,d=`M0 0H${w}V${h}H0Z${hole}`;
  if(path.getAttribute('d')!==d)path.setAttribute('d',d);
  const note=document.querySelector('.guide-note');
  note.classList.toggle('guide-left',r.left+r.width/2>innerWidth/2);
  const x=note.getBoundingClientRect();
  note.classList.toggle('guide-top',x.right>r.left&&x.left<r.right&&r.bottom>innerHeight-x.height-96&&r.top>innerHeight-r.bottom);
}
const guideResize=new ResizeObserver(positionGuide);
window.addEventListener('resize',positionGuide);
document.addEventListener('scroll',()=>{if(ui.tour)positionGuide()},true);

function practiceStep(n){
  ui.lesson=n;
  ui.justVisited=true;
  updateGuide();
}

function practiceNext(){
  const panel=document.getElementById('practice-panel');
  if(!panel||!ui.tour)return;
  const steps=exercises[ui.tour],n=ui.lesson;
  if(!steps[n])return;
  const field=panel.querySelector(steps[n][0]);
  const input=field.querySelector('input,textarea');
  if(input){
    if(input.matches('[type=radio],[type=checkbox]')){
      if(!field.querySelector(':checked'))return toast('先选一项，再继续吧。');
    }else if(!input.reportValidity()||!input.value.trim()){
      input.focus();return;
    }
  }
  if(field.matches('.practice-members')&&![...field.querySelectorAll(':checked')].some(el=>el.value===ui.member))
    return toast('请勾选自己，才能练习确认本人已结清。');
  if(n===steps.length-1)practiceResult(panel,n+1,true);
  practiceStep(n+1);
}

function heading(title,sub,action=''){
  if(window.milkTheme){
    if(ui.page==='connection'&&title!=='设置')action+=button('返回设置','to-settings','secondary small');
    title=({agreement:'寝室公约',affairs:'共同生活'}[ui.page]||title);
  }
  return `<div class="page-heading"><div><h1>${title}</h1></div>${action}</div>`;}
function overviewPage(){
  if(window.milkTheme)return window.milkTheme.overview();
  const proposal=active()||latest();const a=ui.state.analysis;const completed=ui.state.tasks.filter(t=>t.done).length;
  return heading('寝室概览')+
  `${sensorBanner()}<div class="dashboard-grid"><div><section class="overview-actions"><div class="hero-actions">${button(proposal?'查看我们的公约':'开始共建公约','to-agreement','','chat')}${button('体验主动提醒','analyze','secondary','spark')}</div></section>
  <div class="section-title"><h2>${icon('users',17)}伙伴此刻</h2>${hostSensingButton()}</div>
  <div class="members">${ui.state.members.map(memberCard).join('')}</div><div class="member-footer">${button('纠正我的状态','manual','small ghost','edit')}</div>
  ${a?`<div class="panel-tip"><strong>${icon('spark',12)} ${esc(a.source)} · ${a.elapsed}s</strong><br>${esc(a.summary)}${a.blocked.length?'<br>程序拦截：'+esc(a.blocked.join('；')):''}</div>`:''}
  <div class="lower-grid"><section><div class="section-title"><h2>${icon('tasks',16)}一起完成的小事</h2><button class="text-button" data-action="to-affairs">${completed}/${ui.state.tasks.length} 已完成 ${icon('chevron',12)}</button></div><div class="card panel">${taskLines()}</div></section><section><div class="section-title"><h2>${icon('clock',16)}寝室动态</h2><button class="text-button" data-action="to-settings">查看记录 ${icon('chevron',12)}</button></div><div class="card panel">${events(3)}</div></section></div></div>
  <div class="right-col"><section class="card panel"><div class="panel-title">${icon('shield',17)} 我们的共同公约 <span class="tag ${active()?'green':'amber'}">${active()?'已生效':'待共建'}</span></div>${proposal?`<div class="covenant-preview">${proposal.clauses.slice(0,3).map((c,i)=>`<div class="clause-mini"><div><h4>${esc(c.title)}</h4><p>${esc(c.text.length>65?c.text.slice(0,65)+'…':c.text)}</p></div></div>`).join('')}</div>${approvalDots(proposal)}`:`${empty('还没有共同公约','chat')}`} ${button(proposal?'查看公约与审核':'整理第一版公约','to-agreement','full-width ghost','arrow')}</section>
  <section class="card panel">${button('和宿伴私下说说','to-private','full-width secondary','lock')}</section>
  </div></div>`;
}

function memberCard(m){
  const state=ui.state.analysis?.states.find(s=>s.member_id===m.id);
  const status=state?.status||'unchecked';const labels={active:'有活动',resting:'可能休息',unknown:'状态未知',unchecked:'等待判断'};
  const name=status==='active'?'sun':status==='resting'?'moon':'info';
  const manual=m.manual&&m.manual.expires>Date.now()/1000?m.manual:null;
  return `<article class="card member-card"><div class="member-top">${avatar(m)}${m.id===ui.member?'<span class="you">我</span>':''}</div><div class="member-name">${esc(m.name)}${titleBadge(m)}</div><span class="status ${status}">${icon(name,12)}${labels[status]}</span>${manual||state?.reason?`<p class="member-reason">${esc(manual?'本人设置：'+(manual.activity||labels[manual.status]):state.reason)}</p>`:''}${sensorDetails(m)}<div class="device-row">${m.devices.map(d=>deviceControl(m,d)).join('')}</div></article>`;
}
function approvalDots(p){return `<div class="progress-row">${ui.state.members.map(m=>`<span class="progress-dot ${p.approvals.includes(m.id)?'done':''}" title="${esc(m.name)}">${p.approvals.includes(m.id)?icon('check',12):esc(m.name.slice(-1))}</span>`).join('')}<small class="muted">${p.approvals.length}/${ui.state.members.length} 已确认 · v${p.version}</small></div>`;}
function events(count=100){
  const rows=window.milkTheme&&count<=3?ui.state.traces.filter(t=>!['宿主环境已准备','模型连接已保存','模拟时间调整','已切换到北京时间'].includes(t.action)):ui.state.traces;
  return rows.length?rows.slice(0,count).map(t=>`<div class="event"><span class="event-dot"></span><div class="event-body"><strong>${esc(t.action)}</strong><p>${esc(t.detail)}</p><small>${esc(t.at)}${window.milkTheme&&count<=3?'':` · ${esc(t.source)}`}</small></div></div>`).join(''):empty('暂无动态','leaf');}

function agreementPage(){
  const milk=window.milkTheme;
  let p=ui.state.proposals.find(p=>p.id===ui.proposal)||latest();
  const isLatest=p&&p.id===latest()?.id;const isActive=p?.id===ui.state.active_id;
  const disabled=p&&(p.status==='archived'||p.status==='revoked'||!isLatest||p.approvals.includes(ui.member)||p.conflicts.length||isActive);
  const modelBusy=Boolean(ui.state.runtime?.busy);
  const questions=ui.state.proposal_questions||[];
  return heading('诉求与公约','先收集诉求，再由大家一起审核共同公约。')+
  `

  <div class="two-col agreement-columns"><section class="card panel"><div class="panel-title">${icon('chat',17)} 大家的诉求 <span class="tag">${ui.state.demands.length} 条公开需求</span></div>
  ${ui.state.demands.map(d=>`<article class="demand-card" data-demand-id="${esc(d.id)}"><div class="demand-head">${avatar(person(d.member_id))}<strong>${esc(person(d.member_id).name)}</strong>${titleBadge(person(d.member_id))}${canManageDemand(d)?button('编辑','demand-edit','small secondary','',`data-id="${esc(d.id)}" aria-label="编辑诉求：${esc(d.text)}"`):''}</div><p>${esc(d.text)}</p></article>`).join('')}
  ${ui.tour==='agreement'&&ui.lesson>=0?practicePanel():`<form id="demand-form" class="mt-5"><div class="field"><label for="demand-text">${esc(me().name)}，你希望怎样一起生活？</label><textarea id="demand-text" maxlength="1500" required placeholder="例如：晚上 11 点后，请戴耳机玩游戏。">${esc(ui.demand)}</textarea></div><div class="form-footer">${milk?'':'<small class="fineprint">寝室内公开，请勿填写隐私。</small>'}<button class="btn small" type="submit" ${ui.busy?'disabled':''}>${icon('plus',13)}提交诉求</button></div></form>`}<div class="affairs-actions">${ui.state.demands.length?button('删除诉求','demands-delete','small secondary task-delete'):''}</div></section>
  <div class="stack"><section class="card panel"><div class="panel-title">${icon('spark',17)} ${milk||p?'共同公约':'准备好，共建第一版公约'} ${p?`<span class="tag ${isActive?'green':'amber'}">${milk?'v'+p.version+' · ':''}${isActive?'生效中':p.status==='archived'?'历史版本':p.status==='revoked'?'已撤销':'待审核'}</span>`:''}</div>
  ${questions.length?`<div class="conflict"><strong>综合公约前需要补充</strong>${questions.map((q,i)=>{
    const d=ui.state.demands.find(d=>d.id===q.demand_id);
    if(!d)return '';
    return `<div class="mt-3"><p>${esc(q.question)}</p><p class="fineprint">${esc(person(d.member_id).name)}${titleBadge(person(d.member_id))} · ${esc(d.text)}</p>${canManageDemand(d)?button('补充诉求','demand-edit','small secondary','',`data-id="${esc(d.id)}" data-question-index="${i}"`):''}</div>`;
  }).join('')}<p class="mt-3">保存补充内容后，点击下方按钮重新综合。</p></div>`:''}
  ${!milk&&ui.state.proposals.length?`<div class="version-tabs">${ui.state.proposals.map(v=>`<button type="button" data-action="select-proposal" data-id="${v.id}" class="${p?.id===v.id?'selected':''}">v${v.version}${v.id===ui.state.active_id?' · 生效':''}</button>`).join('')}</div>`:''}
  ${p?`${milk?milk.agreementBody(p):`<h3 class="proposal-title">${esc(p.title)}</h3>${p.conflicts.length?`<div class="conflict">待协商，暂不能确认：<br>${p.conflicts.map(esc).join('<br>')}</div>`:''}${p.clauses.map((c,i)=>`<div class="clause-block"><h3>${esc(c.title)}</h3><p>${esc(c.text)}</p><div class="clause-details">${c.kind!=='quiet'?'<small>共同文字约定 · 当前不根据设备状态自动执行</small>':''}${c.kind==='quiet'?`<small>${icon('moon',12)} 提醒适用时段：${esc(c.start)} — ${esc(c.end)}<br>${esc(scopeLabel(c))}</small>`:''}<small>${window.milkTheme?milkTheme.clauseSource(c):'来源：'+(c.sources.map(esc).join('、')||'人工补充，待审核')}</small></div></div>`).join('')}`}
  ${window.milkTheme?milkTheme.reviewPanel(p,isLatest&&p.status==="draft"):`<div class="approval-list">${ui.state.members.map(m=>`<span class="approval ${p.approvals.includes(m.id)?'done':''}">${p.approvals.includes(m.id)?icon('check',12):icon('clock',12)}${esc(m.name)}${titleBadge(m)} · ${p.approvals.includes(m.id)?'已确认':'待审核'}</span>`).join('')}</div>` }<div class="form-footer">${button('修改为新版本','revise','secondary small','edit',`data-id="${p.id}" ${!isLatest?'disabled data-fixed-disabled="true"':''}`)}<button type="button" class="btn" data-action="approve" data-id="${p.id}" ${disabled?'disabled data-fixed-disabled="true"':''}>${icon('check',15)}${isActive?'已全员确认生效':milk&&p.status!=='draft'?'此版本不可确认':milk&&p.conflicts.length?'需先解决分歧':p.approvals.includes(ui.member)?'你已确认此版本':'以'+esc(me().name)+'身份确认'}</button></div>${milk?'':'<p class="fineprint mt-3">修改后需全员重新确认。</p>'}`:milk?(ui.state.demands.length?'':'') :empty('先提交公开诉求<br>再生成可审核的共同公约','users')}
${milk?`<div class="draft-action">${button(p||questions.length?'重新生成草案':'生成公约草案','generate',p?'small secondary':'small','spark',modelBusy||!ui.state.demands.length?'disabled data-fixed-disabled="true"':'')}</div>`: `  <div class="mt-5">${button(modelBusy?'模型正在自动判断，稍候再生成':(p||questions.length?'重新综合需求生成草案':'综合需求，生成公约草案'),'generate','full-width ghost','spark',modelBusy?'disabled data-fixed-disabled="true"':'')}</div>` }</section>
${milk?.alarmPanel?milk.alarmPanel():''}
</div></div>`;
}

function billList(){
  const bills=ui.state.bills.slice().reverse();
  const history=bills.filter(b=>b.archived);
  const row=b=>{
    const id=esc(b.id), paid=b.settled||[];
    const mine=b.shares.some(v=>v.member_id===ui.member);
    const removable=b.created_by?b.created_by===ui.member:ui.state.identity?.local_demo;
    const status=b.cancelled_at?'已撤销':b.archived?'已结清':paid.length+' / '+b.shares.length+' 已结清';
    const modeTag=b.split_mode==='manual'?'<span class="bill-mode-tag is-manual">手动分摊</span>':'<span class="bill-mode-tag">均分</span>';
    const shareRows=b.shares.map(s=>{
      const m=person(s.member_id);
      const isPaid=paid.includes(s.member_id);
      return `<div class="bill-share-row ${isPaid?'is-paid':''}">
        <div class="bill-share-person">${avatar(m)}<span class="bill-share-name">${esc(m.name)}${titleBadge(m)}</span><span class="bill-share-state ${isPaid?'done':'pending'}">${isPaid?'已结清':'待结清'}</span></div>
        <b class="bill-share-amount">¥ ${(s.cents/100).toFixed(2)}</b>
      </div>`;
    }).join('');
    return `<article class="bill"><div class="bill-head"><div class="bill-title-wrap"><strong>${esc(b.title)}</strong>${modeTag}</div><b>¥ ${(b.total_cents/100).toFixed(2)}</b></div>
      <small class="bill-status">${status}</small>
      <div class="bill-shares bill-shares-list">${shareRows}</div>
      <div class="bill-actions">${!b.archived&&mine&&!paid.includes(ui.member)?button('确认本人已结清','settle','small secondary','',`data-id="${id}"`):''}
      ${!b.archived&&removable?button('撤销账单','cancel-bill','small ghost','',`data-id="${id}"`):''}</div></article>`;
  };
  return (bills.filter(b=>!b.archived).map(row).join('')||empty('暂无待结清账单','wallet'))+
    (history.length?`<details id="bill-history" class="more-info"><summary>已归档账单（${history.length}）</summary>${history.map(row).join('')}</details>`:'');
}

async function submitBill(payload){
  const result=await api('/bills','POST',payload);
  ui.billDraft=emptyBillDraft();
  return result;
}

function billFormHtml(){
  const draft=ui.billDraft;
  const manual=ui.billMode==='manual';
  const toggle=`<div class="bill-mode-switch" role="group" aria-label="分摊方式">
    <button type="button" class="${manual?'':'active'}" data-action="bill-mode" data-mode="equal">按人数均分</button>
    <button type="button" class="${manual?'active':''}" data-action="bill-mode" data-mode="manual">手动记账</button>
  </div>`;
  const equalFields=`<div class="field"><label for="bill-amount">总金额（元）</label><input id="bill-amount" value="${esc(draft.amount)}" inputmode="decimal" pattern="[0-9]{1,6}([.][0-9]{1,2})?" placeholder="例如：39.90" required></div>
    <div class="field"><label>参与分账成员</label><div class="check-row bill-member-checks">${ui.state.members.map(m=>`<label><input name="bill-member" type="checkbox" value="${m.id}" ${draft.participants===null||draft.participants.includes(m.id)?'checked':''}> ${avatar(m)}<span class="bill-member-name">${esc(m.name)}</span></label>`).join('')}</div></div>`;
  const manualFields=`<div class="field"><label>手动填写每人应付金额（不参与可留空或填 0）</label>
    <div class="bill-manual-list">${ui.state.members.map(m=>`<div class="bill-manual-row">
      <div class="bill-share-person">${avatar(m)}<span class="bill-share-name">${esc(m.name)}${titleBadge(m)}</span></div>
      <label class="bill-manual-input"><span>¥</span><input name="bill-manual-amount" value="${esc(draft.manual[m.id]||'')}" data-member="${esc(m.id)}" inputmode="decimal" placeholder="0.00" autocomplete="off"></label>
    </div>`).join('')}</div>
    <div class="bill-manual-total" id="bill-manual-total">${manualBillTotal()}</div></div>`;
  return `<form id="bill-form">${toggle}<div class="field"><label for="bill-title">账单名称</label><input id="bill-title" value="${esc(draft.title)}" maxlength="80" placeholder="例如：聚餐 / 洗衣液与垃圾袋" required></div>${manual?manualFields:equalFields}<button class="btn small" type="submit">${icon('plus',13)}${manual?'保存手动分摊账单':'记一笔公共账单'}</button></form>`;
}

function affairsPage(){const milk=window.milkTheme;return heading('公共事务','公共事务清楚记录，计算交给程序。')+`<div class="two-col"><div class="stack"><section class="card panel"><div class="panel-title">${icon('tasks',17)}公共待办<span class="tag">${ui.state.tasks.filter(t=>!t.done).length} 项未完成</span></div><div class="affairs-actions">${button('新增任务','affairs-task-modal','small','plus','data-form="task-create-form"')}${ui.state.tasks.length?button('删除任务','tasks-delete','small secondary task-delete'):''}${milk?'':button('任务设置','task-settings','small secondary','settings')}${milk?'':button('任务互换','affairs-task-modal','small secondary','users','data-form="swap-form"')}</div>${milk?'':taskSettingsSummary()}${ui.state.tasks.length?taskLines(true):empty('还没有待办，点击「新增任务」开始。','tasks')}</section>${milk?'':affairsSwapRequests()}</div><section class="card panel"><div class="panel-title">${icon('wallet',17)}公共记账</div>${ui.tour==='affairs'&&ui.lesson>=0?practicePanel():billFormHtml()}${billList()}</section></div>`;}

function privatePage(){return heading('私密沟通','先说说我的处境和需要，再整理成我可以对舍友说的话。')+`<div class="private-layout"><section class="card panel"><div class="panel-title">${icon('lock',17)}表达内容</div><p class="panel-sub">原文不保存。整理后可编辑，确认后才发送。</p><form id="private-form"><div class="field"><label for="private-text">发生了什么，对我有什么影响？</label><textarea id="private-text" maxlength="1500" required class="tall" placeholder="比如：晚上能听见唱歌，有点影响休息，但我怕直接说会尴尬…">${esc(ui.privateText)}</textarea></div>${window.milkTheme?'<details class="more-info" id="expression-extra"><summary>补充对象、期望与顾虑（可选）</summary>':''}<div class="field"><label for="private-recipient">想和谁说？（可选）</label><input id="private-recipient" maxlength="100" value="${esc(ui.privateRecipient)}" placeholder="比如：晚上会唱歌的舍友"></div><div class="field"><label for="private-request">希望对方怎样配合？（可选）</label><textarea id="private-request" maxlength="500" placeholder="比如：我准备睡觉时先不唱，其他时间可以一起商量">${esc(ui.privateRequest)}</textarea></div><div class="field"><label for="private-context">有什么顾虑？（可选）</label><input id="private-context" maxlength="500" value="${esc(ui.privateContext)}" placeholder="比如：关系不错，不想让对方觉得我在指责"></div>${window.milkTheme?'</details>':''}<div class="field"><label for="private-style">希望怎样表达？</label><select id="private-style">${[['gentle','温和商量'],['friendly','轻松友好'],['direct','清晰直接']].map(([v,l])=>`<option value="${v}" ${ui.privateStyle===v?'selected':''}>${l}</option>`).join('')}</select></div><div class="form-footer"><small class="fineprint">${ui.state.mode==='demo'?'当前使用固定话术模板，非模型生成。':ui.state.mode==='external'?'内容会发送给所选外部服务商，本软件不存数据库。':'仅发送给宿主机本地 Ollama，不存数据库。'}</small><button type="submit" class="btn" ${ui.busy?'disabled':''}>${icon('spark',15)}帮我整理表达</button></div></form>${ui.privateReply?`<p class="fineprint">我可以这样对舍友说：</p><div class="reply">${esc(ui.privateReply)}</div><p class="fineprint mt-3">未发送内容刷新后清除。</p>${peerMessageForm()}`:''}</section></div>`;}

function settingsPage(){if(window.milkTheme)return milkTheme.settings();return heading('演示与设置','看见判断依据，也保留自己的选择。')+`<details class="bench" open><summary class="bench-summary">${icon('settings',17)}测试与演示台</summary><div class="bench-body">

${ui.state.identity?.local_demo?`<section class="card panel wide"><div class="panel-title">${icon('users',17)}同机 ${ui.state.members.length} 座位演示</div><p class="panel-sub">仅限宿主本机，各窗口使用独立成员身份。</p><div class="seat-links">${ui.state.members.map(m=>`<a class="btn small secondary" href="/?seat=${esc(m.id)}" target="_blank" rel="noopener">${icon('arrow',13)}${esc(m.name)} · 座位 ${esc(m.id)}</a>`).join('')}</div></section>`:''}
${sensingPanel()}${modelPanel()}
${clockPanel()}
${notificationPanel()}
<section class="card panel"><div class="panel-title">${icon('users',17)}本人状态与模拟设备</div><p class="panel-sub">本人状态有效 30 分钟，可随时清除。</p>${button('设置或清除我的状态','manual','ghost','edit')}</section>

<section class="card panel"><div class="panel-title">${icon('clock',17)}判断与执行记录</div><div class="trace-list">${events(30)}</div></section></div></details>`;}

function inboxPage(){const milk=window.milkTheme;return heading('我的提醒','提醒是共同生活的提示，不是对个人的评价。')+`<div class="${milk?'stack':'two-col'}"><section class="card panel"><div class="panel-title">${icon('bell',17)}${esc(me().name)}的提醒<span class="tag">${ui.state.reminders.length} 条</span></div>${ui.state.reminders.length?ui.state.reminders.slice().reverse().map(n=>`<article class="notification ${n.read?'':'unread'}"><div class="notification-head"><strong>${n.kind==='peer_message'?'舍友留言 · '+esc(n.sender_label):n.kind==='auto'?'按约预防性提醒':'反馈后的再次提醒'}</strong><span class="tag gray">${esc(n.time)}</span></div><p>${esc(n.message)}</p><div class="notification-meta">依据：${esc(n.reason)}<br>目标终端：${(n.original_devices||n.devices).map(d=>d==='pc'?'电脑':'手机').join('、')} · ${esc(n.source)}<br>状态：${n.read?'成员已读':esc(n.status)}</div>${n.read?'':`<div class="mt-3">${button('我已读到','read','small secondary','check',`data-id="${n.id}"`)}</div>`}</article>`).join(''):empty('暂无提醒','bell')}</section>${milk?'':`<section class="card panel">${button('查看公约与反馈','to-agreement','full-width ghost','arrow')}</section>`}</div>`;}

function openModal(content){const modal=document.getElementById('modal');modal.innerHTML=content;modal.showModal();}
function closeModal(){document.getElementById('modal').close();}
function manualModal(){const m=me().manual;openModal(`<div class="modal-header"><h2>我的状态</h2><button class="close" data-action="close-modal" aria-label="关闭">×</button></div><p class="panel-sub">纠正模型推断，或补充正在做的事情。仅更新当前成员的状态。</p><form id="manual-form"><div class="field"><label for="manual-status">本人状态</label><select id="manual-status">${[['active','我还在活动 / 还没休息'],['resting','我正在休息'],['unknown','暂不确定'],['clear','清除人工状态，恢复设备判断']].map(([v,l])=>`<option value="${v}" ${m?.status===v?'selected':''}>${l}</option>`).join('')}</select></div><div class="field"><label for="manual-activity">具体活动（选填）</label><input id="manual-activity" maxlength="50" placeholder="例如：戴耳机学习" value="${esc(m?.activity||'')}"></div><p class="fineprint">Demo 设置有效期为 30 分钟，按实际经过时间计算，不随模拟时钟跳变。</p><div class="modal-footer"><button class="btn secondary" type="button" data-action="close-modal">取消</button><button class="btn" type="submit">确认我的状态</button></div></form>`);}
function roomNameModal(){
  if(!ui.state?.identity?.local_demo||ui.member!=='m1')return;
  const current=ui.state.room_name||'我们的寝室';
  openModal(`<div class="modal-header"><h2>修改寝室名称</h2><button class="close" type="button" data-action="close-modal" aria-label="关闭">×</button></div>
    <form id="room-name-form"><div class="field"><label for="room-name-input">寝室名称</label><input id="room-name-input" value="${esc(current)}" required maxlength="30" autocomplete="off" placeholder="例如：我们的寝室"></div>
    <div class="modal-footer"><button class="btn secondary" type="button" data-action="close-modal">取消</button><button class="btn" type="submit">保存名称</button></div></form>`);
  const input=document.getElementById('room-name-input');
  input?.focus();
  input?.select();
}
const weekdayNames=['周一','周二','周三','周四','周五','周六','周日'];
function scopeLabel(c){const scope=c.execution_scope;if(scope?.issue)return '仅文字约定，不自动提醒：'+scope.issue;const days=scope?.weekdays||c.weekdays||[0,1,2,3,4,5,6];const ids=scope?.member_ids||c.member_ids||[];if(window.milkTheme){
    const who=ids.length&&ids.length!==ui.state.members.length?ids.map(id=>person(id)?.name||id).join('、'):'全体成员';
    return [days.length===7?'每天':days.map(d=>weekdayNames[d]).join('、'),who,c.starts_on&&'从 '+c.starts_on+' 起',c.ends_on&&'至 '+c.ends_on,c.start>c.end&&days.length!==7&&'跨夜按起始日'].filter(Boolean).join(' · ');
  }
  return '适用：'+days.map(d=>weekdayNames[d]).join('、')+'；'+(ids.length?ids.map(id=>person(id)?.name||id).join('、'):'全体成员')+'；'+(c.starts_on||'不限开始日期')+' 至 '+(c.ends_on||'不限结束日期')+'（跨夜按起始日）';}
function scopeFields(c){return `<div class="field"><label>适用星期（跨夜按开始日）</label><div class="check-inline">${weekdayNames.map((name,d)=>`<label><input class="clause-weekday" type="checkbox" value="${d}" ${(c.weekdays||[0,1,2,3,4,5,6]).includes(d)?'checked':''}>${name}</label>`).join('')}</div></div><div class="field"><label>适用成员</label><div class="check-inline">${ui.state.members.map(m=>`<label><input class="clause-member" type="checkbox" value="${m.id}" ${!c.member_ids?.length||c.member_ids.includes(m.id)?'checked':''}>${esc(m.name)}</label>`).join('')}</div></div><div class="inline-fields"><div class="field"><label>开始日期（可空）</label><input class="clause-from" type="date" value="${esc(c.starts_on||'')}"></div><div class="field"><label>结束日期（可空）</label><input class="clause-until" type="date" value="${esc(c.ends_on||'')}"></div></div><div class="field"><label>提醒执行方式</label><select class="clause-automation"><option value="automatic" ${c.automation!=='manual'?'selected':''}>按适用范围自动提醒</option><option value="manual" ${c.automation==='manual'?'selected':''}>仅文字约定，不自动提醒</option></select></div><div class="field"><label>需人工确认的其它例外（每行一条；填写后不自动提醒）</label><textarea class="clause-exceptions">${esc((c.exceptions||[]).join('\n'))}</textarea></div>`;}
function reviseModal(id){
 const p=ui.state.proposals.find(p=>p.id===id);
 openModal(`<div class="modal-header"><h2>修订公约 · 新版本需重新审核</h2><button class="close" data-action="close-modal" aria-label="关闭">×</button></div><form id="revise-form" data-id="${p.id}"><div class="field"><label for="revise-title">公约名称</label><input id="revise-title" value="${esc(p.title)}" maxlength="100" required></div><div class="edit-scroll"><div class="clause-edit-list">${p.clauses.map((c,i)=>clauseEditor(c,i)).join('')}</div><button type="button" class="btn secondary small" data-action="add-clause">新增文字板块</button><p class="fineprint mt-3">可以增删、重命名板块；文字约定不自动判断执行，静音条款才有设备状态提醒。</p><div class="field"><label for="revise-expiry">公约截止时间（可选，业务时钟；到期不再提醒）</label><input id="revise-expiry" type="datetime-local" value="${esc(p.valid_until||'')}"></div><div class="field"><label for="revise-conflicts">尚未解决的冲突（每行一条；只有实际解决后才清空）</label><textarea id="revise-conflicts">${esc(p.conflicts.join('\n'))}</textarea></div></div><p class="fineprint mt-3">文本和结构化时间需一致，请人工检查；保存仅生成草案，不直接替换当前生效公约。</p><div class="modal-footer"><button class="btn secondary" type="button" data-action="close-modal">取消</button><button class="btn" type="submit">保存为新版本</button></div></form>`);
}

document.addEventListener('click',async event=>{
  const b=event.target.closest('[data-action]');if(!b||b.disabled)return;
  const action=b.dataset.action;
  if(action==='manual-section'){
    if(ui.manualSection!==b.dataset.section){ui.manualSection=b.dataset.section;updateGuide();}
    if(event.detail>0)b.blur();
    return;
  }
  if(action==='gift-show')return presentManual();
  if(action==='gift-take'){
    const from=b.getBoundingClientRect();
    presentManual();
    const dock=document.querySelector('.gift-dock .guide-launch');
    const to=dock.getBoundingClientRect();
    if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
      const dx=from.left+from.width/2-to.left-to.width/2;
      const dy=from.top+from.height/2-to.top-to.height/2;
      dock.animate([{transform:`translate(${dx}px,${dy}px) scale(${from.width/to.width})`},
        {transform:'none'}],{duration:760,easing:'cubic-bezier(.32,.05,.22,1)'});
    }
    return;
  }
  if(action==='starter-open'||action==='gift-skip'){
    if(ui.gift){localStorage.setItem(ui.giftKey,'received');ui.gift=null;}
    ui.manualSection='starter';ui.bookOpen=action==='starter-open';
    if(ui.bookOpen)window.milkTheme?.playBookOpen?.();
    updateGuide();return;
  }
  if(action==='starter-close'){
    const repaint=ui.tour||pendingPaint;
    ui.bookOpen=false;ui.tour=null;ui.preview='';pendingPaint=false;
    if(repaint)render();else updateGuide();
    if(event.detail===0)document.querySelector('.guide-launch')?.focus({preventScroll:true});
    return;
  }
  if(action==='starter-visit'){
    ui.bookOpen=false;ui.tour=b.dataset.step;
    practiceStep(-1);
    return;
  }
  if(action==='practice-back')return practiceStep(ui.lesson-1);
  if(action==='practice-next')return practiceNext();
  if(action==='starter-read'){
    const step=ui.tour;
    if(!step||ui.lesson!==exercises[step].length)return;
    const member=ui.member,room=ui.state.room_id;
    if(!ui.state.identity.starter.includes(step)){
      b.disabled=true;
      try{
        const result=await api('/starter/'+step,'PUT',{});
        guideGeneration++;
        if(ui.member!==member||ui.state.room_id!==room)return;
        // Keep the room revision untouched so polling still sees concurrent changes.
        if(result.starter&&ui.state.identity.starter.every(s=>result.starter.includes(s))){
          Object.assign(ui.state.identity,{starter:result.starter,growth:result.growth});
        }else await refresh();
      }catch(error){toast(error.message);return;}
      finally{b.disabled=false;}
    }
    if(ui.tour===step&&ui.page===step){
      ui.tour=null;ui.preview='';ui.bookOpen=true;
      window.milkTheme?.playBookOpen?.();
      render();
    }
    return;
  }
  if(action==='meet-frog'){
    ui.firstMeet=true;
    render();
    document.getElementById('profile-name')?.focus();
    return;
  }
  if(action==='signal-toggle'){
    const menu=b.parentElement.querySelector('.signal-menu'),open=menu.hidden;
    closeSignalMenus();menu.hidden=!open;b.setAttribute('aria-expanded',String(open));return;
  }
  if(action==='signal-option'){
    const member=b.dataset.signalMember,device=b.dataset.device,value=b.dataset.signalValue;
    closeSignalMenus();
    return act(()=>api('/devices/'+member+'/'+device,'PUT',{signal:value}),'模拟信号已更新，公约生效时会自动安排判断。');
  }
  if(action==='settings-section'){
    ui.settingsSection=b.dataset.section;
    return go('settings');
  }
  if(action==='equip-title'){
    const key=b.dataset.key||null;
    const identity=ui.state.identity||{};
    const item=identity.achievement_items?.find(item=>item.key===key);
    const equipped=Boolean(item?.equipped||identity.equipped_title?.key===key);
    return act(async()=>{
      const result=await api('/growth/title','POST',{key:equipped?null:key});
      syncEquippedTitle(result);
      return result;
    },result=>result?.equipped_title?`已装备称号「${result.equipped_title.title}」`:'已卸下称号');
  }
  if(action==='character-select'){
    const key=b.dataset.key||'';
    if(!key)return;
    return act(()=>api('/growth/character/select','POST',{key}),result=>result?.message||'已切换出战伙伴。');
  }
  if(action==='character-unlock'){
    const key=b.dataset.key||'';
    if(!key)return;
    return act(()=>api('/growth/character/unlock','POST',{key}),result=>result?.message||'已解锁新的奶家伙伴。');
  }
  if(action==='bill-mode'){
    const mode=b.dataset.mode==='manual'?'manual':'equal';
    if(ui.billMode!==mode){ui.billMode=mode;render();}
    return;
  }
  if(action==='invasion-alert')return window.milkTheme?.previewInvasionAlert?.();
  if(action==='invasion-later'){closeModal();render();return;}
  if(action==='boss-next')return window.milkTheme?.bossNext();
  if(action==='boss-allout')return window.milkTheme?.bossAllOut();
  if(action==='boss-open'||action==='invasion-go')return window.milkTheme?.openBossBattle?.();
  if(action==='boss-move')return window.milkTheme?.bossMove?.(Number(b.dataset.move));
  if(action==='boss-complete')return window.milkTheme?.bossComplete?.();
  if(action==='use-clock'){
    if(!confirm('切换后将按北京时间安排值日和提醒，过期的约定可能立即失效。确认切换？'))return;
    const {date,time}=ui.state.clock;
    return act(()=>api('/clock','PUT',{date,time,mode:'real'}),'已切换到北京时间');
  }
  if(action==='home-ledger'){
    go('affairs');
    document.querySelector('#bill-form')?.closest('.panel')?.scrollIntoView();
    return;
  }
  if(action==='cancel-bill'){
    const bill=ui.state.bills.find(v=>v.id===b.dataset.id);
    if(!bill||!confirm('撤销「'+bill.title+'」？账单将移入归档，已付款项需自行协商退还。'))return;
    return act(()=>api('/bills/'+bill.id+'/cancel','POST'),'账单已撤销并归档。');
  }
  if(action==='home-bill'){
    const bill=ui.state.bills.filter(b=>!b.archived).at(-1);
    if(bill)openModal(`<div class="modal-header"><h2>${esc(bill.title)} · ¥${(bill.total_cents/100).toFixed(2)}</h2><button class="close" data-action="close-modal">×</button></div>${bill.shares.map(s=>`<p>${esc(person(s.member_id).name)}${titleBadge(person(s.member_id))} · ¥${(s.cents/100).toFixed(2)} ${bill.settled?.includes(s.member_id)?'已结清':'待结清'}</p>`).join('')}`);
    return;
  }
  if(action==='visit-room'||(action==='nav'&&b.dataset.page==='private'&&window.milkTheme)){
    const owner=ui.member, text=ui.page==='overview'?ui.homeDraft||'':'';
    go('room');
    window.scrollTo({top:0,behavior:'instant'});
    if(!(window.qt&&window.QWebChannel&&window.soulbandCompanion&&ui.state.identity?.local_demo)){
      const slot=document.getElementById('frog-room-slot');
      if(slot)slot.innerHTML='<section class="panel"><p class="fineprint">请在宿伴桌面端中打开宠物小屋。</p></section>';
      return;
    }
    const openNative=(retry=true)=>new QWebChannel(qt.webChannelTransport,channel=>{
      if(owner!==ui.member||ui.page!=='room')return;
      const mode=channel.objects.memberMode;
      if(!mode?.visit_frog)return;
      mode.visit_frog(text,ok=>{
        if(ok){ui.homeDraft='';return;}
        if(retry)setTimeout(()=>openNative(false),350);
      });
    });
    return openNative(true);
  }
  if(action==='nav'&&ui.tour==='connection'&&b.dataset.page==='settings'&&ui.lesson===-1){
    ui.settingsSection='personal';ui.page='settings';ui.justVisited=true;
    render();return;
  }
  if(action==='to-connection'&&ui.tour==='connection'&&ui.lesson===-1){
    ui.page='connection';ui.lesson=0;ui.justVisited=true;
    render();loadConnection();return;
  }
  if(action==='nav'&&ui.tour===b.dataset.page&&ui.lesson===-1){
    ui.settingsSection='personal';ui.page=ui.tour;ui.lesson=0;ui.justVisited=true;
    render();return;
  }
  if(action==='nav'){
    if(b.dataset.page==='settings')ui.settingsSection='personal';
    return go(b.dataset.page);
  }
  if(action==='to-agreement'&&ui.page==='overview'&&window.milkTheme)ui.proposal=null;
  if(action.startsWith('to-'))return go(action.slice(3));
  if(action==='inbox'){ui.inbox=true;render();return;}
  if(action==='close-modal')return closeModal();
  if(action==='manual')return manualModal();
  if(action==='room-rename')return roomNameModal();
  if(action==='mobile-code'){const owner=ui.member;return act(async()=>{const r=await api('/mobile/pair-code','POST');ui.mobileCode={...r,member:owner};return r;},'一次性配对码已生成，请在原生 APK 中输入。');}
  if(action==='mobile-revoke'){if(!confirm('解除后，这台手机的旧凭据会失效，需要重新配对。是否继续？'))return;return act(()=>api('/mobile/revoke','POST'),'手机配对已解除，设备状态改为未知。');}
  if(action==='simulate-phone')return act(()=>api('/devices/'+ui.member+'/phone','PUT',{signal:'unknown'}),'手机已切回模拟，请在概览页选择信号。');
  if(action==='start-sensing'||action==='pause-sensing'){
    const cfg=ui.state.local_sensor;
    const payload=sensingPayload(action==='start-sensing',b.closest('.sensing-panel'));
    if(payload.enabled&&cfg.enabled&&cfg.member_id!==ui.member&&!confirm('这台电脑将从'+person(cfg.member_id).name+'改绑到'+me().name+'，是否继续？'))return;
    return act(()=>api('/sensing','PUT',payload),payload.enabled?'Windows 真实采集已开启，未接入的手机仍为模拟或未知。':'真实采集已暂停，电脑状态改为未知。');
  }
  if(action==='simulate-pc')return act(()=>api('/devices/'+ui.member+'/pc','PUT',{signal:'unknown'}),'当前身份的电脑已切回模拟，请在概览页选择信号。');
  if(action==='revise')return reviseModal(b.dataset.id);
  if(action==='select-proposal'){ui.proposal=b.dataset.id;render();return;}
  if(action==='generate')return act(async()=>{const result=await api('/proposals/generate','POST');if(result.id)ui.proposal=result.id;return result;},result=>result.status==='clarification_required'?'请查看公约页中的问题，补充后再综合。':'草案已生成，请逐条核对后确认。','正在整理大家的诉求…');
  if(action==='approve')return act(()=>api('/proposals/'+b.dataset.id+'/approve','POST'),()=>ui.state.active_id===b.dataset.id?'全员已确认，公约已生效。':'已确认，等待其他室友。');
  if(action==='analyze')return act(()=>api('/analyze','POST'),'判断已完成。请查看状态、依据和提醒收件箱。','正在请求模型判断寝室状态，最多约两分钟；请不要重复点击。');
  if(action==='toggle-task')return act(()=>api('/tasks/'+b.dataset.id+'/toggle','POST'),'任务状态已同步。');
  if(action==='read')return act(()=>api('/reminders/'+b.dataset.id+'/read','POST'),'已标记为已读。');
  if(action==='notify-preference')return act(()=>api('/notification-preference','PUT',{strategy:b.dataset.value}),'通知偏好已保存。');
  if(action.startsWith('feedback-')){const target=document.getElementById('feedback-target').value;return act(()=>api('/feedback','POST',{target,result:action==='feedback-improved'?'improved':'still'}),r=>r.message);}
});
function selectDemoMember(member){
  if(window.soulbandCompanion && window.qt && window.QWebChannel && member!==ui.member){
    new QWebChannel(qt.webChannelTransport, channel=>channel.objects.memberMode?.changing_identity?.());
  }
  ui.member=member;localStorage.setItem('soulband-member',member);seenNotifications.clear();
  Object.assign(ui,{homeDraft:'',demand:'',privateText:'',privateReply:'',privateRecipient:'',privateRequest:'',privateContext:'',
    messageDraft:null,messageRecipients:null,messageAnonymous:false,messageSent:false,pendingMessage:null,messageKey:null,
    assistantReply:'',confirmTask:null,need:null,opinion:null,accessCode:null});
}
document.addEventListener('change',async event=>{
  const el=event.target;
  if(el.id==='identity-select'){
    const next=el.value;
    if(next===ui.member||!ui.state.identity?.local_demo)return;
    if(ui.busy){el.value=ui.member;return;}
    const cfg=ui.state.local_sensor;
    if(deviceType!=='phone'&&cfg.enabled&&cfg.member_id===ui.member){
      el.value=ui.member;
      return act(async()=>{
        await api('/sensing','PUT',sensingPayload(false));
        selectDemoMember(next);
      },'已切换身份，原身份的本机采集已暂停。');
    }
    return act(async()=>{selectDemoMember(next);},'已切换到 '+person(next).name);
    return;
  }
  if(el.dataset.signalMember)return act(()=>api('/devices/'+el.dataset.signalMember+'/'+el.dataset.device,'PUT',{signal:el.value}),'模拟信号已更新，公约生效时会自动安排判断。');
  if(el.id==='private-style')ui.privateStyle=el.value;
});
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'){closeSignalMenus();document.querySelector('.manual-close,.gift-skip,.guide-note [data-action=starter-close]')?.click();}
  const trigger=event.target.closest?.('.signal-trigger');if(!trigger)return;
  const menu=trigger.parentElement.querySelector('.signal-menu');if(!menu)return;
  const items=[...menu.querySelectorAll('[role="option"]')];if(!items.length)return;
  let index=items.findIndex(i=>i.getAttribute('aria-selected')==='true');
  if(event.key==='ArrowDown'||event.key==='ArrowUp'){
    event.preventDefault();menu.hidden=false;trigger.setAttribute('aria-expanded','true');
    index=(index+(event.key==='ArrowDown'?1:-1)+items.length)%items.length;
    items.forEach((i,n)=>i.setAttribute('aria-selected',String(n===index)));
  }else if(event.key==='Enter'||event.key===' '){
    event.preventDefault();const item=items[Math.max(index,0)];item.click();
  }
});
document.addEventListener('pointerdown',event=>{if(!event.target.closest?.('.signal-picker'))closeSignalMenus();});
document.addEventListener('input',event=>{if(event.target.id==='home-draft')ui.homeDraft=event.target.value;if(event.target.id==='demand-text')ui.demand=event.target.value;if(event.target.id==='private-text')ui.privateText=event.target.value;for(const [id,key] of [['private-recipient','privateRecipient'],['private-request','privateRequest'],['private-context','privateContext']])if(event.target.id===id)ui[key]=event.target.value;});
document.addEventListener('submit',async event=>{
  const form=event.target;event.preventDefault();if(ui.busy)return;
  const value=id=>document.getElementById(id).value;
  if(form.id==='home-talk'){
    ui.homeDraft=value('home-draft');
    if(window.qt&&window.QWebChannel&&window.soulbandCompanion&&ui.state.identity?.local_demo){
      document.querySelector('.nav [data-page="private"]').click();
    }else{
      if(ui.homeDraft)ui.privateText=ui.homeDraft;
      ui.homeDraft='';
      go('private');
    }
    return;
  }
  if(form.id==='demand-form')return act(async()=>{const r=await api('/demands','POST',{text:value('demand-text')});ui.demand='';return r;},'公开诉求已提交，重新生成草案后可纳入审核。');
  if(form.id==='bill-form'){
    if(ui.billMode==='manual'){
      const custom_shares=[];
      for(const inp of form.querySelectorAll('[name="bill-manual-amount"]')){
        const raw=inp.value.trim();
        if(!raw)continue;
        if(!/^\d{1,6}(?:\.\d{1,2})?$/.test(raw)){toast('请输入正确金额（最多两位小数）');inp.focus();return;}
        if(Number(raw)>0)custom_shares.push({member_id:inp.dataset.member,amount:raw});
      }
      if(!custom_shares.length){toast('请至少为一位成员填写大于零的金额');return;}
      return act(()=>submitBill({title:value('bill-title'),split_mode:'manual',custom_shares}),'手动分摊账单已记录。');
    }
    const payload={title:value('bill-title'),amount:value('bill-amount'),split_mode:'equal',participants:[...form.querySelectorAll('[name="bill-member"]:checked')].map(v=>v.value)};
    return act(()=>submitBill(payload),'账单已记录，分摊合计与总额一致。');
  }
  if(form.id==='clock-form'){const payload={date:value('clock-date'),time:value('clock-time'),mode:value('clock-mode')};return act(()=>api('/clock','PUT',payload),'业务时钟已更新，不会修改操作系统时间。');}
  if(form.id==='manual-form'){const payload={status:value('manual-status'),activity:value('manual-activity')};return act(async()=>{const r=await api('/manual','PUT',payload);closeModal();return r;},'本人状态已更新。');}
  if(form.id==='room-name-form'){
    const input=document.getElementById('room-name-input');
    const name=input.value.trim();
    if(!name){toast('请输入寝室名称');input.focus();return;}
    return act(async()=>{
      const result=await api('/room/name','PUT',{name});
      ui.state.room_name=result.room_name||name;
      closeModal();
      return result;
    },'寝室名称已更新。');
  }
  if(form.id==='private-form'){ui.privateText=value('private-text');ui.privateStyle=value('private-style');return act(async()=>{const r=await api('/private','POST',{text:ui.privateText,style:ui.privateStyle,recipient:ui.privateRecipient,request:ui.privateRequest,context:ui.privateContext});ui.privateReply=r.reply;ui.messageDraft=null;ui.messageSent=false;ui.messageKey=null;return r;},'表达建议已整理，没有发送给其他人。');}
  if(form.id==='revise-form'){
    const p=ui.state.proposals.find(p=>p.id===form.dataset.id);
    if([...form.querySelectorAll('[data-clause-index]')].some(row=>row.querySelector('.clause-member')&&!row.querySelector('.clause-member:checked'))){toast('至少选择一位适用成员');return;}
    const rows=[...form.querySelectorAll('[data-clause-index]')];if(!rows.length){toast('至少保留一个公约板块');return;}const clauses=rows.map(row=>{const c=p.clauses[Number(row.dataset.clauseIndex)]||{id:'c'+Date.now().toString(36)+Math.random().toString(36).slice(2,9),kind:'general',sources:[],automation:'manual'};const copy={...c,title:row.querySelector('.clause-title').value.trim(),text:row.querySelector('.clause-text').value};if(c.kind==='quiet'){copy.start=row.querySelector('.clause-start').value;copy.end=row.querySelector('.clause-end').value;copy.weekdays=[...row.querySelectorAll('.clause-weekday:checked')].map(v=>Number(v.value));copy.member_ids=[...row.querySelectorAll('.clause-member:checked')].map(v=>v.value);if(!copy.member_ids.length)throw Error('至少选择一位适用成员');copy.starts_on=row.querySelector('.clause-from').value||null;copy.ends_on=row.querySelector('.clause-until').value||null;copy.automation=row.querySelector('.clause-automation').value;copy.exceptions=row.querySelector('.clause-exceptions').value.split('\n').map(v=>v.trim()).filter(Boolean);}return copy;});
    const payload={title:value('revise-title'),valid_until:value('revise-expiry')||null,clauses,conflicts:value('revise-conflicts').split('\n').map(v=>v.trim()).filter(Boolean)};
    return act(async()=>{const r=await api('/proposals/'+p.id+'/revise','POST',payload);ui.proposal=r.id;closeModal();return r;},'新版本已生成，全员需要重新审核。');
  }
});

async function poll(){
  if(document.hidden||ui.localLocked||pollInFlight||ui.busy)return;
  pollInFlight=true;
  try{await refresh(false);}
  catch{
    if(ui.state){
      ui.error='与寝室的连接暂时中断，恢复后会自动同步。';
      let banner=document.getElementById('connection-error');
      if(!banner){banner=document.createElement('div');banner.id='connection-error';banner.className='error-bar';banner.setAttribute('role','alert');document.querySelector('.content,.model-onboarding')?.prepend(banner);}
      banner.textContent=ui.error;
    }
  }finally{pollInFlight=false;}
}
async function bootstrapSeat(){
  const seat=new URLSearchParams(location.search).get('seat');
  if(!seat)return false;
  try{
    const response=await fetch('/api/demo/seat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({member_id:seat})});
    const result=await response.json().catch(()=>({}));
    if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:'同机座位创建失败');
    sessionStorage.setItem('soulband-token',result.token);
    sessionStorage.setItem('soulband-member',result.member_id);
    ui.member=result.member_id;
    return true;
  }catch(error){ui.error=error.message;return false;}
}
// The first paint uses page functions declared by later deferred scripts.
document.addEventListener('DOMContentLoaded',async()=>{
  if(window.milkTheme&&typeof window.taskLines==='function'){
    const baseTaskLines=window.taskLines;
    window.taskLines=function(editable=false,tasks=ui.state.tasks){
      let html=baseTaskLines(editable,tasks);
      for(const task of tasks){
        const owner=person(task.owner),badge=titleBadge(owner);
        if(!badge||!owner?.name)continue;
        const needle=`<small>${esc(task.due)} · ${esc(owner.name)}负责</small>`;
        if(html.includes(needle))html=html.split(needle).join(`<small>${esc(task.due)} · ${esc(owner.name)}${badge}负责</small>`);
      }
      return html;
    };
  }
  if(window.milkTheme){
    pages.settings[0]='设置';
    pages.private[0]='奶蛙';
    pages.agreement[0]='寝室公约';
    pages.affairs[0]='共同生活';
    pages.overview[0]='我们的寝室';
    pages.workflows[0]='寝室协商';
    navGroups.splice(0,navGroups.length,['寝室',['overview','private','agreement','affairs','settings']]);
  }
  try{
    await bootstrapSeat();
    await refresh();
  }catch(error){
    ui.error=error.message;
    if(!document.getElementById('login-form'))render();
  }finally{
    setInterval(poll,3000);
  }
},{once:true});

function clauseEditor(c,index){
 return `<div class="edit-clause" data-clause-index="${index}"><div class="field"><label>板块标题</label><input class="clause-title" maxlength="80" required value="${esc(c.title)}"></div><div class="field"><label>具体约定</label><textarea class="clause-text" required maxlength="1500">${esc(c.text)}</textarea></div>${c.kind==='quiet'?`<div class="inline-fields"><div class="field"><label>开始时间</label><input type="time" class="clause-start" value="${esc(c.start)}" required></div><div class="field"><label>结束时间</label><input type="time" class="clause-end" value="${esc(c.end)}" required></div></div>${scopeFields(c)}`:'<p class="fineprint">此板块记录共同约定，当前不根据设备状态自动判断执行。</p>'}<button type="button" class="btn small secondary" data-action="remove-clause">删除此板块</button></div>`;
}
document.addEventListener('click',event=>{
 const b=event.target.closest('[data-action]');if(!b)return;
 if(b.dataset.action==='add-clause'){
  const list=document.querySelector('#revise-form .clause-edit-list');
  if(list.querySelectorAll('[data-clause-index]').length>=12){toast('本版每份公约最多 12 个板块');return;}
  list.insertAdjacentHTML('beforeend',clauseEditor({title:'新的共同约定',text:'',kind:'general'},-1));
  list.lastElementChild.scrollIntoView({block:'nearest'});
 }
 if(b.dataset.action==='remove-clause'){
  if(document.querySelectorAll('#revise-form [data-clause-index]').length<=1){toast('至少保留一个公约板块');return;}
  b.closest('[data-clause-index]').remove();
 }
});

function syncBillDraft(event){
  const input=event.target,form=input.form;
  if(form?.id!=='bill-form')return;
  const draft=ui.billDraft;
  if(input.id==='bill-title')draft.title=input.value;
  if(input.id==='bill-amount')draft.amount=input.value;
  if(input.name==='bill-member'){
    draft.participants=[...form.querySelectorAll('[name="bill-member"]:checked')].map(el=>el.value);
  }
  if(input.name==='bill-manual-amount'){
    draft.manual[input.dataset.member]=input.value;
    form.querySelector('#bill-manual-total').innerHTML=manualBillTotal();
  }
}
document.addEventListener('input',syncBillDraft);
document.addEventListener('change',syncBillDraft);

function manualBillTotal(){
  let cents=0,count=0;
  for(const member of ui.state.members){
    const raw=(ui.billDraft.manual[member.id]||'').trim();
    if(/^\d{1,6}(?:\.\d{1,2})?$/.test(raw)){
      const c=Math.round(Number(raw)*100);
      if(c>0){cents+=c;count++;}
    }
  }
  return `手动合计：<b>¥ ${(cents/100).toFixed(2)}</b><small>${count} 人参与</small>`;
}

function clockPanel(){return `<section class="card panel"><div class="panel-title">${icon('clock',17)}业务时钟</div><p class="panel-sub">实际模式按上海时区运行；模拟模式使用下方日期时间。均不修改电脑时间。</p><form id="clock-form"><div class="field"><label for="clock-mode">时钟来源</label><select id="clock-mode"><option value="simulation" ${ui.state.clock.mode!=='real'?'selected':''}>模拟时间 · 手动设置</option><option value="real" ${ui.state.clock.mode==='real'?'selected':''}>实际时间 · Asia/Shanghai</option></select></div><div class="inline-fields"><div class="field"><label for="clock-date">模拟日期</label><input id="clock-date" type="date" value="${esc(ui.state.clock.date)}" required></div><div class="field"><label for="clock-time">模拟时间</label><input id="clock-time" type="time" value="${esc(ui.state.clock.time)}" required></div></div><button class="btn small" type="submit">应用时钟设置</button></form></section>`;}
function notificationPanel(){return `<section class="card panel"><div class="panel-title">${icon('bell',17)}${window.milkTheme?'提醒接收方式':esc(me().name)+'的通知偏好'}</div><div class="radio-group">${[['active','优先活动设备'],['all','两端均提示'],['pc','主要通知电脑'],['phone','主要通知手机']].map(([id,label])=>`<button data-action="notify-preference" aria-pressed="${me().notify===id}" data-value="${id}" class="${me().notify===id?'selected':''}">${label}</button>`).join('')}</div></section>`;}
