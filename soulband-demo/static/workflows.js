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
  return `<div class="local-security"><details><summary>${identity.password_set?'修改登录密码':'设置登录密码'}</summary>
    <form id="password-form">${identity.password_set?'<div class="field"><label for="old-password">当前密码</label><input id="old-password" type="password" autocomplete="current-password" required></div>':''}
    ${localPasswordFields()}<button class="btn">保存密码</button></form></details>
    ${identity.password_set?'<button class="text-button" type="button" id="local-logout">退出本机登录</button>':''}</div>`;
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
  patchApplication(`<main class="content"><section class="card panel login-card">
    <img width="76" src="/static/milk/frog.png" alt="奶蛙">
    <h1>欢迎回来</h1><form id="login-form"><div class="field">
    <label for="login-password">本机账户密码</label>
    <input id="login-password" type="password" autocomplete="current-password" required maxlength="128"></div>
    <button class="btn">登录宿伴</button></form><p id="login-error" role="alert"></p></section></main>`);
  document.getElementById('login-password').focus();
}
document.addEventListener('click',async event=>{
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
  if(f.id==='login-form'&&ui.localLocked){
    event.preventDefault();
    const submit=f.querySelector('button');
    submit.disabled=true;
    try{await api('/local-account/login','POST',{password:val('login-password')});location.reload();}
    catch(error){
      document.getElementById('login-error').textContent=error.message;
      submit.disabled=false;
      f.reset();
      document.getElementById('login-password').focus();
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
    'register-form':()=>api('/local-account','PUT',{password:val('new-password'),name:val('profile-name'),avatar:f.elements.namedItem('avatar').value}),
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
  return `<form id="${id}" data-owner="${esc(owner)}" data-dirty="${!!draft}">
    <div id="profile-preview">${avatar({...current,avatar:selected,name})}<strong>${esc(name.trim()||'你的昵称')}</strong><small>室友看到的样子</small></div>
    <fieldset class="frog-avatars"><legend>我的头像</legend>
    ${[['initial','昵称缩写'],['big','大奶蛙'],['little','小奶蛙']].map(([key,title])=>
      `<label><input type="radio" name="avatar" value="${key}" ${key===selected?'checked':''}>${avatar({...current,name,avatar:key})}${title}</label>`).join('')}
    </fieldset><div class="field"><label for="profile-name">我的昵称</label><input id="profile-name" value="${esc(name)}" placeholder="室友怎么称呼你？" maxlength="20" required></div>
    ${first?localPasswordFields():`<button type="button" class="text-button" id="profile-revert" ${draft?'':'hidden'}>撤销修改</button>`}
    <button class="btn ${first?'':'secondary'}">${first?'创建本机账户':'保存个人资料'}</button></form>`;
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
  patchApplication(`${avatar({...me(),name,avatar:choice})}<strong>${esc(name||'你的昵称')}</strong><small>室友看到的样子</small>`,preview);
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

function participationForm(){
  return `<form id="participation-form"><div class="check-row">${me().devices.map(d=>`<label><input type="checkbox" name="participant-device" value="${d.id}" ${d.participating===false?'':'checked'}> ${esc(d.label)}</label>`).join('')}</div><button class="btn secondary mt-3">保存参与设备</button></form>`;
}

function memberForm(){
  const s=ui.state;
  return `<form id="member-add-form"><div class="field"><label for="new-member-name">${window.milkTheme?'新成员昵称':`添加成员昵称（当前 ${s.members.length} 人，最多 ${s.room_limits.max} 人；无生效公约时可添加）`}</label><input id="new-member-name" required maxlength="20"></div><button class="btn secondary">添加寝室成员</button></form>`;
}
