function canManageDemand(d){return ui.state.identity?.local_demo||d.member_id===ui.member;}
function feedbackPanel(){
 const options=ui.state.feedback_options||[];
 if(!options.length)return '';
 return `<section class="card panel"><div class="panel-title">${hunterTitleIcon('mh-truce')}提醒后的反馈</div><p class="panel-sub">以下成员已收到当前静音时段的公约提醒。仍有影响时可再提醒一次，之后转入协商。</p><div class="feedback-controls"><select id="feedback-target" aria-label="反馈相关成员">${options.map(m=>`<option value="${esc(m.id)}">${esc(m.name)}</option>`).join('')}</select>${button('已改善','feedback-improved','small secondary')}${button('仍希望安静','feedback-still','small secondary')}</div></section>`;
}
document.addEventListener('click',event=>{
 const b=event.target.closest('[data-action]');if(!b||b.disabled||ui.busy)return;
 const action=b.dataset.action;
 if(action==='demand-edit'){
  const d=ui.state.demands.find(d=>d.id===b.dataset.id);if(!d)return;
  const question=ui.state.proposal_questions?.[b.dataset.questionIndex];
  return taskDialog(question?'补充诉求':'编辑诉求',`<form id="demand-edit-form" data-id="${esc(d.id)}">${question?`<p class="fineprint">${esc(question.question)}</p>`:''}<div class="field"><label for="edit-demand-text">诉求内容</label><textarea id="edit-demand-text" minlength="2" maxlength="1500" required>${esc(d.text)}</textarea></div><p class="fineprint">已有公约保留；重新生成并审核后才改变约定。</p><div class="modal-footer"><button class="btn">保存诉求</button></div></form>`);
 }
 if(action==='demands-delete')return taskDialog('删除诉求',`<form id="demands-delete-form"><label class="check-inline"><input id="demand-delete-all" type="checkbox">全选可删除诉求</label><div class="batch-task-list">${ui.state.demands.map(d=>`<label class="batch-task-choice"><input name="delete-demand" type="checkbox" value="${esc(d.id)}" ${canManageDemand(d)?'':'disabled'}><span><strong>${esc(person(d.member_id).name)}</strong><small>${esc(d.text)}</small></span></label>`).join('')}</div><div class="modal-footer"><button class="btn task-delete">删除所选诉求</button></div></form>`);
 if(action==='demands-delete-confirmed')return act(async()=>{const r=await api('/demands/delete','POST',{ids:ui.deleteDemandIds});closeModal();return r;},r=>`已删除 ${r.deleted.length} 条诉求，已有公约保留。`);
});
document.addEventListener('change',event=>{
 if(event.target.id==='demand-delete-all')document.querySelectorAll('[name=delete-demand]:not(:disabled)').forEach(el=>el.checked=event.target.checked);
});
document.addEventListener('submit',event=>{
 const f=event.target;
 if(f.id==='demand-edit-form'){
  event.preventDefault();if(ui.busy)return;
  return act(async()=>{await api('/demands/'+f.dataset.id,'PUT',{text:document.getElementById('edit-demand-text').value});closeModal();},'诉求已更新，已有公约保留。');
 }
 if(f.id==='demands-delete-form'){
  event.preventDefault();if(ui.busy)return;
  const ids=[...f.querySelectorAll('[name=delete-demand]:checked')].map(el=>el.value);
  if(!ids.length)return toast('请选择要删除的诉求。');
  ui.deleteDemandIds=ids;
  return taskDialog('确认删除诉求',`<p>删除所选 ${ids.length} 条诉求？已有公约不会自动改变。</p><div class="modal-footer">${button('取消','close-modal','secondary')}${button('确认删除','demands-delete-confirmed','task-delete')}</div>`);
 }
});
