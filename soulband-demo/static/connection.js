function connectionKind(){return ui.connectionDevice||(window.qt?'pc':'phone');}
function roomSetupModal(replacing=false){
 const {min,max}=ui.state.room_limits;
 const current=replacing?ui.state.members.length:null;
 const options=Array.from({length:max-min+1},(_,i)=>i+min).map(count=>`<option value="${count}" ${count===current?'selected':''}>${count} 人</option>`).join('');
 const title=replacing?'创建新寝室':'创建寝室';
 const notice=replacing?'<p class="panel-sub">确认后会关闭原寝室的联机，归档原有记录，并打开新寝室。原成员需要新的邀请才能加入。</p>':'';
 openModal(`<div class="modal-header"><h2>${title}</h2><button type="button" class="close" data-action="close-modal" aria-label="关闭">×</button></div><form id="room-setup-form" data-replacing="${replacing}">${notice}${!replacing&&ui.state.identity.guided?'<p class="guide-tip"><img src="/static/milk/brand.svg" alt="奶蛙">把你自己也算上哦。建好寝室后，到「成员与联机」邀请室友。</p>':''}<div class="field"><label for="room-member-count">寝室人数（包含房主）</label><select id="room-member-count" required><option value="" disabled ${current===null?'selected':''}>请选择寝室人数</option>${options}</select></div><div class="modal-footer"><button class="btn secondary" type="button" data-action="close-modal">取消</button><button class="btn" type="submit">${replacing?'归档旧寝室并创建':'创建并开启联机'}</button></div></form>`);
}
function connectionPage(embedded=false,members=''){
 if(window.milkTheme&&!embedded&&!ui.state.room_setup_pending&&ui.state.mode!=='unconfigured')return milkTheme.settings();
 const title=embedded?'':heading('设备联机','');
 if(!ui.state.identity?.local_demo)return title+`<section class="panel"><h2>已连接宿主</h2><p>${esc(me().name)} · 已配对身份</p><p class="fineprint">联机及设备授权由宿主电脑管理。</p></section>`;
 const c=ui.connection,member=ui.connectionMember||ui.member,kind=connectionKind();
 const pending=Boolean(ui.state.room_setup_pending),canInvite=c?.enabled&&!pending;
 const hasInvite=c?.members.find(m=>m.id===member)?.pending_invites?.includes(kind);
 const code=hasInvite&&ui.connectionCode?.member_id===member&&ui.connectionCode?.device===kind?ui.connectionCode:null;
 const owner=ui.state.local_sensor.member_id?person(ui.state.local_sensor.member_id):null;
 return title+`${embedded?'<div class="settings-grid member-overview">'+members:''}<section class="panel"><div class="panel-title">这台电脑</div><p class="panel-sub">${owner?'当前绑定：'+esc(owner.name):'尚未绑定成员'}</p><div class="sensor-actions">${hostSensingButton()}${button('加入已有寝室','connection-join','secondary')}</div></section>${embedded?'</div>':''}<div class="settings-grid"><section class="panel wide"><div class="panel-title">寝室联机<span class="tag">${pending?'尚未创建':`${ui.state.members.length} 人 · ${canInvite?'已开启':'仅本机使用'}`}</span></div><div class="affairs-actions">${pending?button('创建寝室并开启联机','connection-create'):button(canInvite?'关闭联机':'开启局域网联机',canInvite?'connection-stop':'connection-start','','',c?.enabled&&!c.managed?'disabled data-fixed-disabled="true"':'')}${pending?'':button('创建新寝室','connection-new-room','secondary')}${button('刷新连接状态','connection-refresh','secondary')}</div>${ui.roomArchive?`<p class="fineprint" title="${esc(ui.roomArchive)}">原寝室已归档到 room-archives/${esc(ui.roomArchive.split(/[\\/]/).at(-1))}</p>`:''}${ui.connectionError?`<p class="error-bar">${esc(ui.connectionError)}</p>`:''}${canInvite?c.addresses.map(address=>`<div class="connection-address"><code>${esc(address)}</code>${kind==='pc'?'':button('复制地址','connection-copy','small secondary','',`data-address="${esc(address)}"`)}</div>`).join(''):''}${canInvite&&c.certificate_fingerprint?`<details id="certificate-info" class="more-info"><summary>核对证书指纹</summary><p class="fineprint connection-fingerprint">SHA-256 <span>${esc(c.certificate_fingerprint.toUpperCase().match(/.{1,8}/g).join(' '))}</span></p></details>`:''}<p class="fineprint">所有设备连接同一 Wi-Fi 或热点。关闭联机不删除数据；退出宿主后联机也会关闭。</p>${canInvite?'<p class="fineprint">连接失败时检查 Windows 专用网络防火墙及校园网设备隔离。</p>':''}</section>
 <section class="panel"><div class="panel-title">添加成员设备</div><div class="field"><label for="connection-member">设备所属成员</label><select id="connection-member">${ui.state.members.map(m=>`<option value="${m.id}" ${m.id===member?'selected':''}>${esc(m.name)}</option>`).join('')}</select></div><div class="field"><label for="connection-device">设备类型</label><select id="connection-device">${[['phone','Android 手机'],['pc','Windows 电脑'],['web','浏览器']].map(([id,name])=>`<option value="${id}" ${id===kind?'selected':''}>${name}</option>`).join('')}</select></div>${kind==='pc'?button('复制加入邀请','connection-quick-invite','','',canInvite?'':'disabled data-fixed-disabled="true"'):button('生成配对码','connection-code','','',canInvite?'':'disabled data-fixed-disabled="true"')}${code?`<div class="pairing-note"><strong data-pair-code>${esc(code.code)}</strong><p>${esc(person(member).name)} · ${kind==='phone'?'手机配对码':'成员登录码'} · 剩余 <span data-code-expiry>${Math.max(0,Math.ceil((code.expiry-Date.now())/1000))}</span> 秒 · 仅可用一次</p></div>`:''}${!canInvite?'<p class="fineprint">先开启寝室联机，才能邀请成员。</p>':''}<ol class="connection-steps">${kind==='phone'?'<li><a href="/downloads/soulband.apk">下载 Android 安装包</a>，安装后打开宿伴。</li><li>填写宿主地址和手机配对码，点击绑定。</li><li>按需授权并开启采集，或仅接收提醒。</li>':kind==='pc'?'<li>为上方成员复制加入邀请，五分钟内可使用一次。</li><li>另一台电脑进入“加入已有寝室”，点击“粘贴邀请并加入”。</li>':'<li>在另一设备浏览器打开宿主地址。</li><li>首次 HTTPS 使用需信任本寝室的项目公有证书。</li><li>输入成员登录码；浏览器不采集原生设备状态。</li>'}</ol>${kind==='web'?'<p class="fineprint"><a href="/api/connection/ca" download="soulband-ca.crt">下载项目公有证书</a>，只安装确认来自本寝室宿主的证书，不分发私钥。</p>':''}</section>
 <section class="panel"><div class="panel-title">已配对设备</div>
 <p class="fineprint">已配对不代表在线。重新邀请同一成员的同类设备会替换旧邀请。</p>
 ${c?c.members.map(deviceSummary).join(''):'<p>正在读取连接状态…</p>'}</section></div>`;
}
const deviceLabels={phone:'手机',pc:'电脑',web:'浏览器',legacy:'通用登录码'};
function deviceSummary(m){
 const pending=m.pending_invites||[];
 const rows=[['phone','phone_paired'],['pc','computer_paired'],['web','web_paired']];
 if(pending.includes('legacy'))rows.push(['legacy',null]);
 return `<div class="connection-member"><strong>${esc(person(m.id)?.name||m.name)}</strong>
 ${rows.map(([id,key])=>{
   const attrs=`data-member="${m.id}" data-device="${id}"`;
   return `<div class="device-line"><span>${deviceLabels[id]} · ${m[key]?'已配对':pending.includes(id)?'等待加入':'未配对'}</span>
   ${pending.includes(id)?button('撤回邀请','connection-cancel','small secondary','',attrs):''}
   ${m[key]?button('解除','connection-revoke','small secondary','',attrs):''}</div>`;
 }).join('')}</div>`;
}
async function loadConnection(){
 if(!ui.state?.identity?.local_demo)return;
 try{ui.connection=await api('/connection/status');ui.connectionError=ui.connection.network_changed?'网络地址已变化，请关闭后重新开启联机以更新证书。':null;}catch(e){ui.connectionError=e.message;}
 if(ui.page==='connection'||(ui.page==='settings'&&document.getElementById('connection-member')))render();
}
document.addEventListener('change',event=>{
 if(event.target.id==='connection-member'){ui.connectionMember=event.target.value;ui.connectionCode=null;render();}
 if(event.target.id==='connection-device'){ui.connectionDevice=event.target.value;ui.connectionCode=null;render();}
});
document.addEventListener('submit',event=>{
 if(event.target.id!=='room-setup-form')return;
 event.preventDefault();
 const count=Number(event.target.querySelector('#room-member-count').value);
 const replacing=event.target.dataset.replacing==='true';
 return act(async()=>{
  if(replacing){
   const result=await api('/connection/new-room','POST',{member_count:count,current_room_id:ui.state.room_id??null});
   selectDemoMember('m1');ui.proposal=null;ui.connection=null;ui.roomArchive=result.previous_archive;
  }else{
   await api('/room/setup','PUT',{member_count:count});
  }
  ui.connectionMember=null;ui.connectionCode=null;
  closeModal();
  ui.connection=await api(ui.connection?.enabled?'/connection/status':'/connection/start',ui.connection?.enabled?'GET':'POST');
  ui.connectionError=null;
 },`${count} 人寝室已创建，联机已开启。`);
});
document.addEventListener('click',event=>{
 const b=event.target.closest('[data-action]');if(!b||b.disabled||ui.busy)return;
 const a=b.dataset.action;
 if(a==='member-devices'){
  ui.connectionMember=b.dataset.member;
  ui.connectionCode=null;
  render();
  const field=document.getElementById('connection-member');
  field.value=ui.connectionMember;
  field.focus({preventScroll:true});
  field.scrollIntoView({block:'center',behavior:'smooth'});
  return;
 }
 if(a==='connection-create')return roomSetupModal();
 if(a==='connection-new-room')return roomSetupModal(true);
 if(a==='connection-join'){
  if(!window.qt||!window.QWebChannel)return toast('当前是浏览器模式。加入并采集电脑状态请使用宿伴桌面窗口。');
  new QWebChannel(qt.webChannelTransport,channel=>{
   if(!channel.objects.memberMode)return toast('请重启宿伴桌面窗口以加载加入功能。');
   channel.objects.memberMode.open(value=>{const result=JSON.parse(value);if(!result.ok)toast(result.error);});
  });return;
 }

 if(a==='connection-refresh')return loadConnection();
 if(a==='connection-quick-invite')return act(async()=>{
  const value=await api('/connection/join-invitation','POST',{member_id:ui.connectionMember||ui.member});
  ui.connectionCode=null;
  ui.connection.members=value.members;
  await copyConnection(value.invitation,'已为'+value.member_name+'复制加入邀请，五分钟内可使用一次。');
 });
 if(a==='connection-copy')return copyConnection(b.dataset.address,'地址已复制。').catch(e=>toast(e.message));
 if(a==='connection-start')return act(async()=>{ui.connection=await api('/connection/start','POST');ui.connectionError=null;},'联机已开启。');
 if(a==='connection-stop')return act(async()=>{await api('/connection/stop','POST');ui.connection=await api('/connection/status');ui.connectionCode=null;},'局域网联机已关闭。');
 if(a==='connection-code')return act(async()=>{ui.connectionCode={...await api('/connection/pair-code','POST',{member_id:ui.connectionMember||ui.member,device:connectionKind()}),expiry:Date.now()+300000};ui.connection.members=ui.connectionCode.members;},'配对码已生成。');
 if(a==='connection-revoke'||a==='connection-cancel'){
  const {member,device}=b.dataset,cancel=a==='connection-cancel';
  const target=`${person(member).name}的${deviceLabels[device]}`;
  const msg=cancel?`撤回${target}邀请？已配对的设备会保持连接。`:`解除${target}授权？该成员的所有同类设备都需要重新配对，待用邀请也会失效。`;
  if(!confirm(msg))return;
  return act(async()=>{
   const result=await api(cancel?'/connection/cancel-invite':'/connection/revoke','POST',{member_id:member,device});
   ui.connection.members=result.members;
   if(ui.connectionCode?.member_id===member&&ui.connectionCode.device===device)ui.connectionCode=null;
  },cancel?'已撤回待用邀请。':'授权已解除。');
 }
});
setInterval(()=>{const code=ui.connectionCode,el=document.querySelector('[data-code-expiry]');if(code&&el)el.textContent=Math.max(0,Math.ceil((code.expiry-Date.now())/1000));},1000);

async function copyConnection(text,message){
 if(window.qt&&window.QWebChannel){
  await new Promise((resolve,reject)=>new QWebChannel(qt.webChannelTransport,channel=>{
   if(!channel.objects.cacheChooser)return reject(new Error('请重新打开宿伴以加载复制功能'));
   channel.objects.cacheChooser.copyText(text,ok=>ok?resolve():reject(new Error('复制失败，请重试')));
  }));toast(message);return;
 }
 if(navigator.clipboard){try{await navigator.clipboard.writeText(text);toast(message);return;}catch(_){}}
 openModal(`<div class="modal-header"><h2>复制加入邀请</h2><button class="close" data-action="close-modal" aria-label="关闭">×</button></div><textarea id="connection-copy-text" readonly rows="6">${esc(text)}</textarea>`);
 document.getElementById('connection-copy-text').select();
}
