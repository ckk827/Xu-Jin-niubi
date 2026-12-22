/* User-reviewed operations, shared by desktop and the mobile browser. */
function localPasswordFields(){
  return `<div class="field"><label for="new-password">登录密码</label>
    <input id="new-password" type="password" autocomplete="new-password" required minlength="8" maxlength="128" placeholder="8 至 128 个字符"></div>
    <div class="field"><label for="repeat-password">再输一次密码</label>
    <input id="repeat-password" type="password" autocomplete="new-password" required minlength="8" maxlength="128"></div>
    <small>仅用于本机登录，暂不支持找回密码。</small>`;
}
function localAccountControls(){
  const identity=ui.state.identity;
  if(!identity.local_demo||!identity.profile_ready||ui.member!=='m1'||ui.tour)return '';
  return `<div class="local-security">
    ${identity.account?`<small>登录账号：${esc(identity.account)}</small>`:''}
    <details><summary>${identity.password_set?'修改登录密码':'设置登录密码'}</summary>
    <form id="password-form">${identity.password_set?'<div class="field"><label for="old-password">当前密码</label><input id="old-password" type="password" autocomplete="current-password" required></div>':''}
    ${localPasswordFields()}<button class="btn">保存密码</button></form></details>
    ${identity.password_set?'<button class="text-button" type="button" id="local-logout">退出本机登录</button>':''}</div>`;
}
const SAVED_AUTH_KEY='soulband-saved-local-auth';
function loadSavedAuth(){
  try{
    const raw=localStorage.getItem(SAVED_AUTH_KEY);
    if(!raw)return null;
    const data=JSON.parse(raw);
    return data&&typeof data==='object'?{account:String(data.account||''),password:String(data.password||''),auto:Boolean(data.auto)}:null;
  }catch{return null;}
}
function saveSavedAuth(remember,account,password,auto){
  try{
    if(!remember){localStorage.removeItem(SAVED_AUTH_KEY);return;}
    localStorage.setItem(SAVED_AUTH_KEY,JSON.stringify({account,password,auto:Boolean(auto)}));
  }catch{}
}
let authGeneration=0;
function renderLocalAuth(mode='login'){
  authGeneration++;
  const isReg=mode==='register';
  const saved=loadSavedAuth();
  patchApplication(`<main class="content"><section class="card panel login-card">
    <h1>${isReg?'注册宿伴账号':'欢迎回来'}</h1>
    <div class="login-mode-switch" role="tablist" aria-label="登录或注册">
      <button type="button" role="tab" aria-selected="${!isReg}" class="${isReg?'':'active'}" data-auth-mode="login">登录</button>
      <button type="button" role="tab" aria-selected="${isReg}" class="${isReg?'active':''}" data-auth-mode="register">注册</button>
    </div>
    ${isReg?`<form id="local-register-form">
      <div class="field"><label for="reg-account">登录账号</label>
        <input id="reg-account" autocomplete="username" required maxlength="20" placeholder="用于登录的账号，1 至 20 个字符"></div>
      <div class="field"><label for="reg-nickname">自定义昵称（选填）</label>
        <input id="reg-nickname" autocomplete="nickname" maxlength="20" placeholder="显示给室友看的名字，不填保留默认"></div>
      <div class="field"><label for="reg-password">设置密码</label>
        <input id="reg-password" type="password" autocomplete="new-password" required minlength="8" maxlength="128" placeholder="8 至 128 个字符"></div>
      <div class="field"><label for="reg-password-repeat">确认密码</label>
        <input id="reg-password-repeat" type="password" autocomplete="new-password" required minlength="8" maxlength="128" placeholder="再次输入密码"></div>
      <button class="btn">注册并登录</button></form>`:
      `<form id="login-form">
      <div class="field"><label for="login-account">登录账号</label>
        <input id="login-account" value="${esc(saved?.account||'')}" autocomplete="username" required maxlength="20" placeholder="请输入登录账号"></div>
      <div class="field"><label for="login-password">密码</label>
        <input id="login-password" type="password" value="${esc(saved?.password||'')}" autocomplete="current-password" required maxlength="128" placeholder="请输入密码"></div>
      <div class="login-options">
        <label><input id="login-remember" type="checkbox" ${saved?'checked':''}> 记住账号密码</label>
        <label><input id="login-auto" type="checkbox" ${saved?.auto?'checked':''}> 自动登录</label>
      </div>
      <button class="btn">登录宿伴</button></form>`}
    <p id="login-error" role="alert"></p></section></main>`);
  document.getElementById(isReg?'reg-account':(saved?.account?'login-password':'login-account'))?.focus();
}
function showLocalLogin(){
  if(ui.localLocked)return;
  ui.localLocked=true;
  ui.member='m1';
  localStorage.removeItem('soulband-member');
  ui.state=null;
  guideGeneration++;
  document.getElementById('modal')?.close();
  document.getElementById('toast').textContent='';
  renderLocalAuth('login');
}
document.addEventListener('change',event=>{
  if(event.target.id==='login-auto'&&event.target.checked){
    const rem=document.getElementById('login-remember');
    if(rem)rem.checked=true;
  }
  if(event.target.id==='login-remember'&&!event.target.checked){
    const auto=document.getElementById('login-auto');
    if(auto)auto.checked=false;
    saveSavedAuth(false,'','',false);
  }
});
document.addEventListener('click',async event=>{
  const tab=event.target.closest?.('.login-mode-switch [data-auth-mode]');
  if(tab&&!tab.disabled&&ui.localLocked){
    renderLocalAuth(tab.dataset.authMode);
    return;
  }
  if(event.target.id!=='local-logout')return;
  try{await api('/local-account/logout','POST',{});location.reload();}
  catch(error){toast(error.message);}
});

function loginView(){
  ui.state=null;
  document.getElementById('app').innerHTML='<main class="content"><section class="card panel login-card"><h1>连接我们的寝室</h1><p class="panel-sub">请在宿主电脑「设备联机」选择浏览器，为本人生成登录码。</p><form id="login-form"><div class="field"><label for="login-code">10 位登录码</label><input id="login-code" required minlength="10" maxlength="10" autocomplete="off"></div><button class="btn">配对并登录</button></form><p id="login-error" role="alert"></p></section></main>';
}

function reviewStatus(value){return ({pending:'待审批',approved:'已同意',rejected:'已拒绝',cancelled:'已取消'})[value]||value;}
function optionMembers(){return ui.state.members.map(m=>`<option value="${m.id}">${esc(m.name)}</option>`).join('');}
function taskOptions(own){return ui.state.tasks.filter(t=>!t.done&&(own?t.owner===ui.member:t.owner!==ui.member)).map(t=>`<option value="${t.id}">${esc(t.title)} · ${esc(person(t.owner).name)} · ${esc(t.due)}</option>`).join('');}
function workflowPage(){
  const s=ui.state,p=active();
  return heading(pages.workflows[0],'所有建议可先预览；公约变更与临时安排必须经过审核。')+`<div class="settings-grid">
  <section class="card panel"><div class="panel-title"><span class="panel-head">${icon('spark',17)}查询寝室记录</span></div><form id="assistant-form"><div class="field"><label for="question">想了解什么？</label><textarea id="question" required maxlength="1500" placeholder="今晚几点需要安静？今天谁值日？"></textarea></div><button class="btn">查询正式记录</button></form>${ui.assistantReply?`<pre class="tool-result">${esc(ui.assistantReply)}</pre>`:''}${ui.confirmTask?button('确认完成建议任务','complete-suggested','secondary'):''}</section>
  <section class="card panel"><div class="panel-title"><span class="panel-head">${icon('edit',17)}整理我的诉求</span></div><form id="need-prepare-form"><div class="field"><label for="need-raw">我的原始需求</label><textarea id="need-raw" required maxlength="1500"></textarea></div><button class="btn">先整理为需求卡</button></form>${ui.need?`<form id="need-save-form"><div class="field"><label for="need-final">本人检查与修正</label><textarea id="need-final" maxlength="1500" required>${esc(ui.need.text)}</textarea></div><p class="panel-note">${ui.need.questions.map(esc).join('<br>')}</p><div class="field"><label for="need-visibility">公开范围</label><select id="need-visibility"><option value="public">公开并参与公约生成</option><option value="private">仅本人保存，不进入共同公约</option></select></div><button class="btn">确认保存需求卡</button></form>`:''}</section>
  <section class="card panel"><div class="panel-title"><span class="panel-head">${icon('clock',17)}临时调整申请</span></div><p class="panel-sub">全员同意后，可暂停一条静音约定，最长 24 小时，到期自动恢复。</p><form id="adjustment-form"><div class="field"><label for="adjust-clause">生效条款</label><select id="adjust-clause">${(p?.clauses||[]).filter(c=>c.kind==='quiet').map(c=>`<option value="${c.id}">${esc(c.title)}</option>`).join('')}</select></div><div class="field"><label for="adjust-reason">原因（公开）</label><input id="adjust-reason" required minlength="2" maxlength="500"></div><div class="field"><label for="adjust-start">开始（业务时钟）</label><input id="adjust-start" type="datetime-local" value="${s.clock.date}T${s.clock.time}" required></div><div class="field"><label for="adjust-end">结束</label><input id="adjust-end" type="datetime-local" required></div><button class="btn" ${p?'':'disabled'}>提交临时安排</button></form>${s.adjustments.map(a=>`<article class="panel-tip"><b>${esc(a.reason)}</b><br>${esc(a.starts)} 至 ${esc(a.ends)}<br>${esc(reviewStatus(a.status))} · ${a.approvals.length}/${s.members.length} 已同意${a.status==='pending'&&!a.approvals.includes(ui.member)?`<br>${button('同意临时安排','adjust-vote','small', '',`data-id="${a.id}" data-approve="true"`)} ${button('拒绝临时安排','adjust-vote','small secondary','',`data-id="${a.id}" data-approve="false"`)}`:''}</article>`).join('')}</section>
  ${feedbackPanel()}<section class="card panel"><div class="panel-title"><span class="panel-head">${icon('chat',17)}提出不同意见</span></div><form id="opinion-preview-form"><div class="field"><label for="opinion-category">问题类型</label><select id="opinion-category"><option value="quiet">希望安静</option><option value="duties">分工有疑问</option><option value="other">其他共同事项</option></select></div><div class="field"><label for="opinion-raw">原始表达（不会自动公开）</label><textarea id="opinion-raw" maxlength="1500" required></textarea></div><button class="btn">预览中性表达</button></form>${ui.opinion?`<form id="opinion-commit-form"><div class="field"><label for="opinion-neutral">将公开的内容，请检查修改</label><textarea id="opinion-neutral" maxlength="2500">${esc(ui.opinion.neutral)}</textarea></div><button class="btn secondary">确认公开并发起协商</button></form>`:''}${s.negotiations.map(n=>`<article class="panel-tip"><b>${esc(n.title)}</b><p>${esc(n.status)}</p>${n.suggestion?`<p>${esc(n.suggestion)} · ${esc(n.suggestion_source)}</p>`:''}${button('整理待审核协商建议','suggest','small secondary','',`data-id="${n.id}"`)}</article>`).join('')}</section>
${window.milkTheme?covenantControls(p):profilePanel()}</div>`;
}

document.addEventListener('submit',async event=>{
  const f=event.target, val=id=>document.getElementById(id).value;
  if(ui.localLocked&&(f.id==='login-form'||f.id==='local-register-form')){
    event.preventDefault();
    const submit=f.querySelector('button');
    if(submit.disabled)return;
    const generation=authGeneration;
    const current=()=>generation===authGeneration&&ui.localLocked&&f.isConnected;
    const register=f.id==='local-register-form';
    const prefix=register?'reg':'login';
    const account=val(prefix+'-account').trim(),password=val(prefix+'-password');
    const errEl=document.getElementById('login-error');
    if(!account){errEl.textContent='请输入登录账号';return;}
    if(register&&password!==val('reg-password-repeat')){
      errEl.textContent='两次输入的密码不一致';
      document.getElementById('reg-password-repeat').focus();
      return;
    }
    const payload={account,password};
    const remember=Boolean(document.getElementById('login-remember')?.checked);
    const autoLogin=Boolean(document.getElementById('login-auto')?.checked);
    if(register)payload.nickname=val('reg-nickname').trim()||null;
    else payload.auto_login=autoLogin;
    const buttons=[submit,...document.querySelectorAll('.login-mode-switch button')];
    buttons.forEach(b=>b.disabled=true);
    errEl.textContent='';
    try{
      await api(register?'/local-account/register':'/local-account/login','POST',payload);
      if(!register)saveSavedAuth(remember||autoLogin,account,password,autoLogin);
      if(current())location.reload();
    }catch(error){
      if(!current())return;
      buttons.forEach(b=>b.disabled=false);
      errEl.textContent=error.message;
      if(!register){
        const input=f.querySelector('#login-password');
        input.value='';
        input.focus();
      }
    }
    return;
  }
  if(f.id==='password-form'||f.id==='register-form'){
    event.preventDefault();
    if(val('new-password')!==val('repeat-password')){
      toast('两次输入的密码不一致');
      document.getElementById('repeat-password').focus();
      return;
    }
    if(f.id==='password-form'){
      const submit=f.querySelector('button');
      submit.disabled=true;
      try{
        await api('/local-account/password','POST',{password:val('new-password'),current_password:document.getElementById('old-password')?.value});
        f.reset();
        f.closest('details').open=false;
        await refresh(true);
        toast('密码已保存');
      }catch(error){toast(error.message);}
      finally{submit.disabled=false;}
      return;
    }
  }
  if(f.id==='login-form'){
    event.preventDefault();
    try{const r=await api('/access/redeem','POST',{code:val('login-code').trim(),platform:'web'});sessionStorage.setItem('soulband-token',r.token);ui.member=r.member_id;await refresh();}catch(e){const error=document.getElementById('login-error');if(error)error.textContent=e.message;}return;
  }
  const operations={
    'register-form':()=>api('/local-account','PUT',{account:val('profile-account').trim(),password:val('new-password'),name:val('profile-name'),avatar:f.elements.namedItem('avatar').value}),
    'profile-form':()=>api('/profile','PUT',{name:val('profile-name'),avatar:f.elements.namedItem('avatar')?.value}),
    'member-add-form':()=>api('/members','POST',{name:val('new-member-name')}),
    'assistant-form':async()=>{const r=await api('/assistant','POST',{text:val('question')});ui.assistantReply=r.reply;ui.confirmTask=r.confirm_task_id;},
    'need-prepare-form':async()=>{ui.need=await api('/needs/prepare','POST',{text:val('need-raw')});},
    'need-save-form':async()=>{await api('/needs','POST',{text:val('need-final'),visibility:val('need-visibility')});ui.need=null;},
    'adjustment-form':()=>api('/adjustments','POST',{clause_id:val('adjust-clause'),reason:val('adjust-reason'),starts:val('adjust-start'),ends:val('adjust-end')}),
    'opinion-preview-form':async()=>{const category=val('opinion-category');ui.opinion={...await api('/opinions/preview','POST',{text:val('opinion-raw'),category}),category};},
    'opinion-commit-form':async()=>{await api('/opinions','POST',{category:ui.opinion.category,neutral:val('opinion-neutral')});ui.opinion=null;},
    'task-create-form':async()=>{await api('/tasks','POST',{title:val('task-title'),owner:val('task-owner'),due:val('task-due')});closeModal();},
    'swap-form':async()=>{await api('/swaps','POST',{task_id:val('swap-own'),other_task_id:val('swap-other')});closeModal();},
    'participation-form':()=>api('/participation','PUT',{devices:[...document.querySelectorAll('[name="participant-device"]:checked')].map(v=>v.value)})
  };
  if(operations[f.id]){event.preventDefault();return act(operations[f.id],({'profile-form':'个人资料已保存','participation-form':'参与设备已更新','member-add-form':'已添加室友'})[f.id]||'已完成');}
});
document.addEventListener('click',event=>{
  const b=event.target.closest('[data-action]');if(!b||b.disabled)return;
  const action=b.dataset.action,id=b.dataset.id;
  if(action==='affairs-task-modal')return affairsTaskModal(b.dataset.form);
  if(action==='avatar-upload'){document.getElementById('avatar-upload-input')?.click();return;}
  if(action==='avatar-crop-confirm'){confirmAvatarCrop();return;}
  const operations={
    'complete-suggested':async()=>{await api('/tasks/'+ui.confirmTask+'/complete','POST');ui.confirmTask=null;},
    'adjust-vote':()=>api('/adjustments/'+id+'/vote','POST',{approve:b.dataset.approve==='true'}),
    'swap-vote':()=>api('/swaps/'+id+'/vote','POST',{approve:b.dataset.approve==='true'}),
    'suggest':()=>api('/negotiations/'+id+'/suggest','POST'),
    'access-code':async()=>{const r=await api('/access/code','POST',{member_id:document.getElementById('access-owner').value});ui.accessCode=r.code;},
    'access-revoke':()=>api('/access/revoke','POST',{member_id:document.getElementById('access-owner').value}),
    'check-model':async()=>{const r=await api('/models');ui.modelStatus=r.available?'已连接：'+r.models.join('、'):r.message;},
    'revoke-covenant':()=>api('/covenant/revoke-request','POST'),
    'settle':()=>api('/bills/'+id+'/settle','POST')
  };
  if(action==='logout'){api('/access/logout','POST').finally(()=>{sessionStorage.removeItem('soulband-token');loginView();});return;}
  if(operations[action])return act(operations[action],action==='settle'?
    bill=>bill.settled_at?'全员已结清，账单已归档。':'已确认本人结清。':'已完成');
});

// Task operations live on Public Affairs; reuse the existing server permissions.
function affairsTaskModal(kind){
  const s=ui.state;
  const forms={
'task-create-form':{title:'新增公共任务',html:`<form id="task-create-form"><div class="field"><label for="task-title">任务内容</label><input id="task-title" required maxlength="120"></div><div class="field"><label for="task-owner">负责人</label><select id="task-owner">${optionMembers()}</select></div><div class="field"><label for="task-due">到期日期</label><input id="task-due" type="date" value="${s.clock.date}" required></div><button class="btn">创建公共任务</button></form>`},
'swap-form':{title:'申请任务互换',html:`<form id="swap-form"><div class="field"><label for="swap-own">我的未完成任务</label><select id="swap-own">${taskOptions(true)}</select></div><div class="field"><label for="swap-other">希望交换的任务</label><select id="swap-other">${taskOptions(false)}</select></div><button class="btn secondary">申请互换</button></form>`},
  };
  const form=forms[kind];if(!form)return;
  openModal(`<div class="modal-header"><h2>${form.title}</h2><button class="close" data-action="close-modal" aria-label="关闭">×</button></div>${form.html}`);
}
function affairsSwapRequests(){
  const s=ui.state;
  return `<section class="card panel"><div class="panel-title">${icon('users',17)}任务互换记录</div>${s.swaps.map(v=>`<p class="swap-line">${esc(person(v.requester).name)} → ${esc(person(v.target).name)} · ${esc(reviewStatus(v.status))} ${v.target===ui.member&&v.status==='pending'?button('同意交换','swap-vote','small','',`data-id="${v.id}" data-approve="true"`)+button('拒绝交换','swap-vote','small secondary','',`data-id="${v.id}" data-approve="false"`):''}</p>`).join('')}${s.swaps.length?'':'<p class="fineprint">暂无互换申请。</p>'}</section>`;
}

function covenantControls(p){
  if(!p)return '';
  return `<section class="card panel"><div class="panel-title">撤销公约</div>
    <p class="panel-sub">全员同意后，当前公约才会失效。</p>
    ${button('同意撤销当前公约','revoke-covenant','ghost small')}</section>`;
}
function profilePanel(){
  const s=ui.state,p=active();
  return `  <section class="card panel"><div class="panel-title"><span class="panel-head">${icon('pc',17)}个人资料与设备</span></div><p class="panel-sub">只使用勾选设备的状态。没有数据时显示未知。</p>${nicknameForm()}${participationForm()}<hr>${s.identity?.local_demo?`${memberForm()}${button('打开设备联机','to-connection','secondary')}`:button('退出当前设备登录','logout','secondary')}${window.milkTheme?'':`<hr>${button('检查真实模型连接','check-model','secondary')}${ui.modelStatus?`<p class="panel-sub mt-3">${esc(ui.modelStatus)}</p>`:''}${p?`<hr><p class="panel-sub">撤销当前公约需全员分别确认。</p>${button('同意撤销当前公约','revoke-covenant','ghost small')}`:''}`}</section>`;
}

function avatarChoices(saved){
  const growth=ui.state?.identity?.growth;
  const pets=growth?.unlocked_avatars??growth?.characters?.filter(c=>c.unlocked).map(c=>c.key)??[];
  const allowed=new Set(['initial','big','little',saved,...pets]);
  const choices=[['initial','昵称缩写'],['big','大奶蛙'],['little','小奶蛙'],['milk_egg','奶蛋'],['milk_dog','奶狗'],['milk_capy','奶豚'],['milk_mouse','奶鼠']];
  if(saved?.startsWith('custom:'))choices.push([saved,'自定义头像']);
  choices.push(['soy_milk','豆奶']);
  return choices.filter(([key])=>allowed.has(key));
}

function nicknameForm(first=false){
  const id=first?'register-form':'profile-form';
  const current=first?{...me(),avatar:'little',name:''}:me();
  const saved=current.avatar||'initial';
  const owner=JSON.stringify([ui.state.room_id,ui.member,current.name,saved]);
  const form=document.getElementById(id);
  // Read only public draft fields. Never copy passwords during a background repaint.
  const draft=form?.dataset.owner===owner&&form.dataset.dirty==='true';
  const name=draft?form.querySelector('#profile-name').value:current.name;
  const selected=draft?form.elements.namedItem('avatar').value:saved;
  const choices=avatarChoices(saved);
  return `<form id="${id}" data-owner="${esc(owner)}" data-dirty="${!!draft}">
    <div id="profile-preview">${avatar({...current,avatar:selected,name})}<strong>${esc(name.trim()||'你的昵称')}</strong></div>
    <fieldset class="frog-avatars"><legend>我的头像</legend>
    ${choices.map(([key,title])=>
      `<label><input type="radio" name="avatar" value="${esc(key)}" ${key===selected?'checked':''}>${avatar({...current,name,avatar:key})}${title}</label>`).join('')}
    </fieldset><div class="avatar-upload-row">
      <input type="file" id="avatar-upload-input" class="avatar-upload-input" accept="image/png,image/jpeg,image/webp" hidden>
      <button type="button" class="btn secondary avatar-upload-btn" data-action="avatar-upload">上传头像</button>
    </div><div class="field"><label for="profile-name">我的昵称</label><input id="profile-name" value="${esc(name)}" placeholder="室友怎么称呼你？" maxlength="20" required></div>
    ${first?`<div class="field"><label for="profile-account">登录账号</label>
      <input id="profile-account" value="${esc(draft?form.querySelector('#profile-account').value:'')}" autocomplete="username" required maxlength="20" placeholder="用于登录的账号，1 至 20 个字符"></div>${localPasswordFields()}`:`<button type="button" class="text-button" id="profile-revert" ${draft?'':'hidden'}>撤销修改</button>`}
    <button class="btn ${first?'':'secondary'}">${first?'创建本机账户':'保存个人资料'}</button></form>`;
}

const AVATAR_CROP_VIEW=240;
const AVATAR_CROP_OUTPUT=256;
let avatarCrop=null;

function clampAvatarCrop(){
  const state=avatarCrop;
  if(!state)return;
  const scale=state.baseScale*state.zoom;
  const maxX=Math.max(0,(state.img.naturalWidth*scale-AVATAR_CROP_VIEW)/2);
  const maxY=Math.max(0,(state.img.naturalHeight*scale-AVATAR_CROP_VIEW)/2);
  state.offsetX=Math.max(-maxX,Math.min(maxX,state.offsetX));
  state.offsetY=Math.max(-maxY,Math.min(maxY,state.offsetY));
}

function paintAvatarCrop(){
  const state=avatarCrop;
  if(!state)return;
  clampAvatarCrop();
  const scale=state.baseScale*state.zoom;
  const width=state.img.naturalWidth*scale;
  const height=state.img.naturalHeight*scale;
  const left=(AVATAR_CROP_VIEW-width)/2+state.offsetX;
  const top=(AVATAR_CROP_VIEW-height)/2+state.offsetY;
  const image=document.getElementById('avatar-crop-image');
  if(image){
    image.style.width=width+'px';
    image.style.height=height+'px';
    image.style.transform=`translate(${left}px, ${top}px)`;
  }
  const range=document.getElementById('avatar-crop-range');
  if(range&&Math.abs(Number(range.value)-state.zoom)>0.005)range.value=String(state.zoom);
  const output=document.getElementById('avatar-crop-zoom-value');
  if(output)output.textContent=state.zoom.toFixed(1)+'x';
}

function setAvatarCropZoom(value){
  if(!avatarCrop)return;
  const zoom=Number(value);
  avatarCrop.zoom=Math.max(1,Math.min(3,Number.isFinite(zoom)?zoom:1));
  paintAvatarCrop();
}

function startAvatarCropDrag(event){
  const state=avatarCrop;
  if(!state||state.busy)return;
  if(event.pointerType==='mouse'&&event.button!==0)return;
  state.dragging=true;
  state.pointerId=event.pointerId;
  state.startX=event.clientX;
  state.startY=event.clientY;
  state.startOffsetX=state.offsetX;
  state.startOffsetY=state.offsetY;
  const viewport=event.currentTarget;
  try{viewport.setPointerCapture(event.pointerId);}catch{}
  viewport.classList.add('dragging');
  event.preventDefault();
}

function moveAvatarCropDrag(event){
  const state=avatarCrop;
  if(!state||!state.dragging||event.pointerId!==state.pointerId)return;
  state.offsetX=state.startOffsetX+(event.clientX-state.startX);
  state.offsetY=state.startOffsetY+(event.clientY-state.startY);
  paintAvatarCrop();
  event.preventDefault();
}

function endAvatarCropDrag(event){
  const state=avatarCrop;
  if(!state||!state.dragging)return;
  if(event&&event.pointerId!==undefined&&event.pointerId!==state.pointerId)return;
  state.dragging=false;
  state.pointerId=null;
  document.getElementById('avatar-crop-viewport')?.classList.remove('dragging');
}

function openAvatarCropModal(img,source){
  avatarCrop={
    img,
    baseScale:Math.max(AVATAR_CROP_VIEW/img.naturalWidth,AVATAR_CROP_VIEW/img.naturalHeight),
    zoom:1,
    offsetX:0,
    offsetY:0,
    busy:false,
    dragging:false,
    pointerId:null,
    startX:0,
    startY:0,
    startOffsetX:0,
    startOffsetY:0
  };
  openModal(`<div class="avatar-crop-modal">
    <div class="modal-header">
      <div class="avatar-crop-heading"><span class="avatar-crop-kicker">个人头像</span><h2>裁剪头像</h2></div>
      <button class="close" type="button" data-action="close-modal" aria-label="关闭">×</button>
    </div>
    <p class="avatar-crop-sub">拖动图片调整位置，滚轮或滑块缩放。圆形区域内的内容会成为你的新头像。</p>
    <div class="avatar-crop-mask">
      <div class="avatar-crop-viewport" id="avatar-crop-viewport" role="img" aria-label="头像圆形裁剪视口">
        <img class="avatar-crop-image" id="avatar-crop-image" alt="" draggable="false">
      </div>
    </div>
    <div class="avatar-crop-zoom">
      <label for="avatar-crop-range">缩放</label>
      <input id="avatar-crop-range" type="range" min="1" max="3" step="0.01" value="1">
      <output id="avatar-crop-zoom-value" for="avatar-crop-range">1.0x</output>
    </div>
    <div class="avatar-crop-hint"><span>按住拖动平移</span><span>滚轮缩放 1x–3x</span></div>
    <div class="modal-footer">
      <button class="btn secondary" type="button" data-action="close-modal">取消</button>
      <button class="btn" type="button" id="avatar-crop-confirm" data-action="avatar-crop-confirm">确认截取并保存</button>
    </div>
  </div>`);
  const image=document.getElementById('avatar-crop-image');
  if(image)image.src=source;
  const viewport=document.getElementById('avatar-crop-viewport');
  const range=document.getElementById('avatar-crop-range');
  if(range)range.addEventListener('input',()=>setAvatarCropZoom(Number(range.value)));
  if(viewport){
    viewport.addEventListener('pointerdown',startAvatarCropDrag);
    viewport.addEventListener('pointermove',moveAvatarCropDrag);
    viewport.addEventListener('pointerup',endAvatarCropDrag);
    viewport.addEventListener('pointercancel',endAvatarCropDrag);
    viewport.addEventListener('lostpointercapture',endAvatarCropDrag);
    viewport.addEventListener('wheel',event=>{
      if(!avatarCrop)return;
      event.preventDefault();
      setAvatarCropZoom(avatarCrop.zoom+(event.deltaY<0?0.12:-0.12));
    },{passive:false});
  }
  paintAvatarCrop();
}

function openAvatarCropFile(file){
  const allowed=['image/png','image/jpeg','image/webp'];
  if(!allowed.includes(String(file?.type||'').toLowerCase())){toast('请选择 PNG、JPG 或 WebP 图片');return;}
  if(file.size>15*1024*1024){toast('图片过大，请选择 15MB 以内的图片');return;}
  const reader=new FileReader();
  reader.onload=()=>{
    const source=String(reader.result||'');
    const img=new Image();
    img.onload=()=>{
      if(!img.naturalWidth||!img.naturalHeight){toast('无法读取图片尺寸，请更换图片');return;}
      openAvatarCropModal(img,source);
    };
    img.onerror=()=>toast('图片解析失败，请更换一张图片');
    img.src=source;
  };
  reader.onerror=()=>toast('图片读取失败，请重试');
  reader.readAsDataURL(file);
}

function avatarCropDataUrl(){
  const state=avatarCrop;
  if(!state)return null;
  clampAvatarCrop();
  const canvas=document.createElement('canvas');
  canvas.width=AVATAR_CROP_OUTPUT;
  canvas.height=AVATAR_CROP_OUTPUT;
  const ctx=canvas.getContext('2d');
  if(!ctx)return null;
  ctx.imageSmoothingEnabled=true;
  if('imageSmoothingQuality' in ctx)ctx.imageSmoothingQuality='high';
  const ratio=AVATAR_CROP_OUTPUT/AVATAR_CROP_VIEW;
  const scale=state.baseScale*state.zoom*ratio;
  const width=state.img.naturalWidth*scale;
  const height=state.img.naturalHeight*scale;
  const x=(AVATAR_CROP_OUTPUT-width)/2+state.offsetX*ratio;
  const y=(AVATAR_CROP_OUTPUT-height)/2+state.offsetY*ratio;
  ctx.drawImage(state.img,x,y,width,height);
  return canvas.toDataURL('image/png');
}

async function confirmAvatarCrop(){
  const state=avatarCrop;
  if(!state||state.busy)return;
  const dataUrl=avatarCropDataUrl();
  if(!dataUrl){toast('无法导出头像，请重新选择图片');return;}
  state.busy=true;
  const button=document.getElementById('avatar-crop-confirm');
  if(button){button.disabled=true;button.textContent='正在保存…';}
  try{
    const result=await api('/profile/avatar','POST',{data_url:dataUrl});
    const modal=document.getElementById('modal');
    if(modal?.open)modal.close();
    avatarCrop=null;
    await refresh(true);
    toast('头像已更新');
    return result;
  }catch(error){
    state.busy=false;
    if(button){button.disabled=false;button.textContent='确认截取并保存';}
    toast(error.message);
  }
}

function previewProfile(form){
  const input=form.querySelector('#profile-name');
  const name=input.value.trim(),choice=form.elements.namedItem('avatar').value;
  input.setCustomValidity(name?'':'请输入昵称');
  const dirty=input.value!==me().name||choice!==(me().avatar||'initial');
  form.dataset.dirty=String(form.id==='register-form'||dirty);
  const revert=form.querySelector('#profile-revert');
  if(revert)revert.hidden=!dirty;
  const preview=form.querySelector('#profile-preview');
  patchApplication(`${avatar({...me(),name,avatar:choice})}<strong>${esc(name||'你的昵称')}</strong>`,preview);
  form.querySelector('input[value="initial"] + .avatar').textContent=Array.from(name).at(-1)||'我';
}
document.addEventListener('input',event=>{
  const input=event.target;
  if(input.matches('#profile-name,input[name="avatar"]')&&input.form?.matches('#register-form,#profile-form'))previewProfile(input.form);
});
document.addEventListener('click',event=>{
  if(event.target.id!=='profile-revert')return;
  const form=event.target.form;
  form.querySelector('#profile-name').value=me().name;
  form.elements.namedItem('avatar').value=me().avatar||'initial';
  previewProfile(form);
});
document.addEventListener('change',event=>{
  const input=event.target;
  if(input.id!=='avatar-upload-input')return;
  const file=input.files&&input.files[0];
  input.value='';
  if(file)openAvatarCropFile(file);
});

function participationForm(){
  return `<form id="participation-form"><div class="check-row">${me().devices.map(d=>`<label><input type="checkbox" name="participant-device" value="${d.id}" ${d.participating===false?'':'checked'}> ${esc(d.label)}</label>`).join('')}</div><button class="btn secondary mt-3">保存参与设备</button></form>`;
}

function memberForm(){
  const s=ui.state;
  return `<form id="member-add-form"><div class="field"><label for="new-member-name">${window.milkTheme?'新成员昵称':`添加成员昵称（当前 ${s.members.length} 人，最多 ${s.room_limits.max} 人；无生效公约时可添加）`}</label><input id="new-member-name" required maxlength="20" autocomplete="off" placeholder="${window.milkTheme?'输入新成员昵称':''}"></div><button class="btn secondary">添加寝室成员</button></form>`;
}
