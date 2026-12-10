'use strict';

function peerMessageForm(){
  const people=ui.state.members.filter(m=>m.id!==ui.member), selected=ui.messageRecipients??people.map(m=>m.id);
  return `<section class="panel-tip"><h3>把确认后的话发给舍友</h3><p></p>
  <form id="peer-message-form"><div class="field"><label for="message-text">确认要发送的内容（可修改）</label><textarea id="message-text" required maxlength="2500">${esc(ui.messageDraft??ui.privateReply)}</textarea></div>
  <div class="field"><label for="message-anonymous">发送身份</label><select id="message-anonymous"><option value="named" ${!ui.messageAnonymous?'selected':''}>署名发送 · ${esc(me().name)}</option><option value="anonymous" ${ui.messageAnonymous?'selected':''}>匿名发送 · 显示为匿名舍友</option></select></div>
  <fieldset class="message-recipients"><legend>接收成员</legend>${people.map(m=>`<label><input type="checkbox" name="message-recipient" value="${m.id}" ${selected.includes(m.id)?'checked':''}> ${esc(m.name)}</label>`).join('')}</fieldset>
  <p class="fineprint">匿名仅向接收者隐藏姓名，管理员仍可查到记录，内容也可能暴露身份。</p>
  <button type="submit" class="btn small" ${ui.messageSent?'disabled':''}>${ui.messageSent?'本条留言已发送':'预览并选择发送'}</button></form></section>`;
}

function messageChanged(){
  ui.messageSent=false;ui.messageKey=null;
  const button=document.querySelector('#peer-message-form button[type="submit"]');
  if(button){button.disabled=false;button.textContent='预览并选择发送';}
}
document.addEventListener('input',event=>{
  if(event.target.id==='message-text'){ui.messageDraft=event.target.value;messageChanged();}
});
document.addEventListener('change',event=>{
  if(event.target.id==='message-anonymous'){ui.messageAnonymous=event.target.value==='anonymous';messageChanged();}
  if(event.target.name==='message-recipient'){ui.messageRecipients=[...document.querySelectorAll('[name="message-recipient"]:checked')].map(v=>v.value);messageChanged();}
});
document.addEventListener('submit',event=>{
  if(event.target.id!=='peer-message-form')return;
  event.preventDefault();if(ui.busy||ui.messageSent)return;
  const text=document.getElementById('message-text').value.trim();
  const recipients=[...document.querySelectorAll('[name="message-recipient"]:checked')].map(v=>v.value);
  if(!text||!recipients.length){toast('请填写内容，并至少选择一位接收成员');return;}
  ui.messageKey??=crypto.randomUUID?.()||('send-'+Date.now()+'-'+Math.random().toString(36).slice(2));
  ui.pendingMessage={text,recipients,anonymous:document.getElementById('message-anonymous').value==='anonymous',request_key:ui.messageKey};
  openModal(`<div class="modal-header"><h2>确认发送留言</h2><button class="close" data-action="close-modal" aria-label="关闭">×</button></div><p>发送身份：<strong>${ui.pendingMessage.anonymous?'匿名舍友':esc(me().name)}</strong></p><p>接收人：${recipients.map(id=>esc(person(id).name)).join('、')}</p><div class="reply message-preview">${esc(text)}</div><p class="fineprint mt-3">仅发送以上内容，不附带你输入的处境和顾虑。发送后留言将保存至接收者收件箱。</p><div class="modal-footer"><button class="btn secondary" data-action="close-modal">返回修改</button><button class="btn" data-action="confirm-peer-message">确认发送</button></div>`);
});
document.addEventListener('click',event=>{
  if(!event.target.closest('[data-action="confirm-peer-message"]')||ui.busy||!ui.pendingMessage)return;
  const payload={...ui.pendingMessage};
  act(async()=>{const r=await api('/messages','POST',payload);ui.messageSent=true;ui.pendingMessage=null;closeModal();return r;},r=>`已投递给 ${r.count} 位舍友，终端接收及已读以实际回执为准。`);
});
