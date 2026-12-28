/* Public tasks and their schedules share the same authenticated host API. */
function canManageTask(t){return ui.state.identity?.local_demo||t.created_by===ui.member||t.owner===ui.member;}
function canManageSetting(s){return ui.state.identity?.local_demo||s.created_by===ui.member;}
function tasksDeleteModal(){
  taskDialog('删除任务',`<form id="batch-delete-form"><label class="check-inline"><input id="task-delete-all" type="checkbox">全选可删除任务</label><div class="batch-task-list">${ui.state.tasks.map(t=>`<label class="batch-task-choice"><input name="delete-task" type="checkbox" value="${esc(t.id)}" ${canManageTask(t)?'':'disabled'}><span><strong>${esc(t.title)}</strong><small>${esc(t.due)} · ${esc(person(t.owner).name)}</small></span></label>`).join('')}</div><div class="modal-footer"><button class="btn secondary" type="button" data-action="close-modal">取消</button><button class="btn task-delete" type="submit">删除所选任务</button></div></form>`);
}
function taskLines(editable=false,tasks=ui.state.tasks){
  return tasks.map(t=>{
    const m=person(t.owner),manage=editable&&canManageTask(t);
    const sub=window.milkTheme?(editable?(t.due?esc(t.due):`${esc(m.name)}负责`):`${esc(m.name)}负责`):`${esc(t.due)} · ${esc(m.name)}负责`;
    return `<div class="task-line" data-task-id="${esc(t.id)}"><button class="check ${t.done?'done':''}" data-action="toggle-task" data-id="${esc(t.id)}" aria-label="${t.done?'取消完成':'完成'}${esc(t.title)}" ${t.owner!==ui.member?'disabled data-fixed-disabled="true"':''}>${t.done?icon('check',12):''}</button>${window.milkTheme?.task(t.title) || ''}<div class="task-info ${t.done?'completed':''}"><strong>${esc(t.title)}</strong><small>${sub}</small>${!window.milkTheme&&editable&&t.standard?`<small>${esc(t.standard)}</small>`:''}</div><span class="task-owner" title="${esc(m.name)}负责">${avatar(m,'task-avatar')}<span class="task-owner-name">${esc(m.name)}</span></span>${manage?`<div class="task-controls"><button class="text-button" data-action="task-edit" data-id="${esc(t.id)}" aria-label="编辑任务：${esc(t.title)}">编辑</button></div>`:''}</div>`;
  }).join('');
}
function taskSettingsSummary(){
  const settings=ui.state.task_settings||[];
  if(!settings.length)return '';
  const rows=`<div class="task-schedule-list">${settings.map(s=>`<div class="task-schedule-row"><div><strong>${esc(s.title)}</strong><small>${s.mode==='daily'?(s.enabled?'每日 08:00 自动添加当天任务':'每日循环已暂停'):`按天数排班 · ${s.days} 天`} · ${s.members.map(id=>esc(person(id).name)).join(' → ')}</small></div>${canManageSetting(s)?button('设置','task-settings','small secondary','',`data-id="${esc(s.id)}" aria-label="设置任务：${esc(s.title)}"`):''}</div>`).join('')}</div>`;
  return window.milkTheme?`<details id="task-rules" class="more-info"><summary>轮值安排（${settings.length}）</summary>${rows}</details>`:rows;
}
function taskDialog(title,html){openModal(`<div class="modal-header"><h2>${title}</h2><button class="close" data-action="close-modal" aria-label="关闭">×</button></div>${html}`);}
function openTaskSettings(id=''){
  const settings=(ui.state.task_settings||[]).filter(canManageSetting);
  taskDialog('任务设置',`<div class="field"><label for="task-setting-select">选择要调整的任务设置</label><select id="task-setting-select"><option value="">新建任务设置</option>${settings.map(s=>`<option value="${esc(s.id)}" ${id===s.id?'selected':''}>${esc(s.title)}</option>`).join('')}</select></div><div id="task-setting-fields"></div>`);
  fillTaskSetting(id);
}
function fillTaskSetting(id){
  const setting=(ui.state.task_settings||[]).find(s=>s.id===id);
  const s=setting||{title:'',standard:'由相关成员检查完成情况',start:ui.state.clock.date,days:7,mode:'batch',members:ui.state.members.map(m=>m.id),enabled:true};
  const members=[...s.members,...ui.state.members.map(m=>m.id).filter(id=>!s.members.includes(id))];
  const sources=[...new Map(ui.state.tasks.map(t=>[t.title,t])).values()];
  document.getElementById('task-setting-fields').innerHTML=`<form id="task-setting-form" data-id="${esc(id)}" data-revision="${s.revision||1}">
    ${!setting?`<div class="field"><label for="setting-source">指定任务</label><select id="setting-source"><option value="">填写新任务</option>${sources.map(t=>`<option value="${esc(t.id)}">${esc(t.title)}</option>`).join('')}</select></div>`:''}
    <div class="field"><label for="setting-title">任务名称</label><input id="setting-title" value="${esc(s.title)}" maxlength="120" required></div>
    <div class="field"><label for="setting-standard">完成标准</label><textarea id="setting-standard" maxlength="500">${esc(s.standard)}</textarea></div>
    <div class="field"><label for="setting-mode">排班方式</label><select id="setting-mode"><option value="batch" ${s.mode==='batch'?'selected':''}>按天数一次排班</option><option value="daily" ${s.mode==='daily'?'selected':''}>每日自动循环</option></select></div>
    <div class="inline-fields"><div class="field"><label for="setting-start">开始日期</label><input id="setting-start" type="date" value="${esc(s.start)}" required></div><div class="field" id="setting-days-field"><label for="setting-days">排班天数（1—365）</label><input id="setting-days" type="number" min="1" max="365" value="${s.days}" required></div></div>
    <div id="setting-daily-options"><label class="check-inline"><input id="setting-enabled" type="checkbox" ${s.enabled?'checked':''}> 启用每日循环</label><p class="fineprint">宿主运行时每天北京时间 08:00 生成当天任务；当天晚启动会补上当天，停机错过的历史日期不补排。暂停后不再生成新任务。${ui.state.clock.mode==='real'?'':'当前为演示业务时钟，测试时按该时钟运行。'}</p></div>
    <fieldset class="task-member-list"><legend>值班人员范围及顺序</legend>${members.map(id=>{const m=person(id);return `<div class="task-member-row"><label><input type="checkbox" name="setting-member" value="${esc(id)}" ${s.members.includes(id)?'checked':''}> ${esc(m.name)}</label><span class="task-member-position"></span><button class="btn small secondary" type="button" data-action="task-member-up" aria-label="上移${esc(m.name)}">↑</button><button class="btn small secondary" type="button" data-action="task-member-down" aria-label="下移${esc(m.name)}">↓</button></div>`;}).join('')}</fieldset>
    <p id="setting-preview" class="task-setting-preview"></p>
    ${setting?'<p class="fineprint">修改仅影响后续生成；已有任务、完成状态和互换结果保留。同一天已生成或已删除的任务不会重复添加，可在清单中逐项编辑。</p>':''}
    <div class="modal-footer">${setting?button('删除此设置','task-setting-delete','secondary task-delete','',`data-id="${esc(id)}" type="button"`):''}<button class="btn" type="submit">${setting?'保存任务设置':'保存并启用任务设置'}</button></div>
  </form>`;
  updateTaskSettingPreview();
}
function updateTaskSettingPreview(){
  const form=document.getElementById('task-setting-form');if(!form)return;
  const daily=document.getElementById('setting-mode').value==='daily';
  document.getElementById('setting-days-field').hidden=daily;
  document.getElementById('setting-days').disabled=daily;
  document.getElementById('setting-daily-options').hidden=!daily;
  const rows=[...form.querySelectorAll('.task-member-row')],selected=rows.filter(row=>row.querySelector('input').checked);
  rows.forEach(row=>{
    const index=selected.indexOf(row);
    row.querySelector('.task-member-position').textContent=index<0?'未参与':`第 ${index+1} 位`;
    const up=row.querySelector('[data-action="task-member-up"]'),down=row.querySelector('[data-action="task-member-down"]');
    up.disabled=index<=0;down.disabled=index<0||index===selected.length-1;
    up.dataset.fixedDisabled=String(up.disabled);down.dataset.fixedDisabled=String(down.disabled);
  });
  const names=selected.map(row=>person(row.querySelector('input').value).name),preview=document.getElementById('setting-preview');
  preview.textContent=!names.length?'请至少选择一位值班人员。':daily?`每天仅添加当天一项任务，按 ${names.join(' → ')} 循环。`:`从开始日期起生成 ${document.getElementById('setting-days').value||'0'} 天任务，按 ${names.join(' → ')} 循环。`;
}
function taskEditDialog(id){
  const t=ui.state.tasks.find(t=>t.id===id);if(!t)return;
  taskDialog('编辑任务',`<form id="task-edit-form" data-id="${esc(id)}"><div class="field"><label for="edit-task-title">任务名称</label><input id="edit-task-title" maxlength="120" value="${esc(t.title)}" required></div><div class="field"><label for="edit-task-owner">负责人</label><select id="edit-task-owner">${ui.state.members.map(m=>`<option value="${m.id}" ${m.id===t.owner?'selected':''}>${esc(m.name)}</option>`).join('')}</select></div><div class="modal-footer"><button class="btn">保存任务</button></div></form>`);
}
function confirmTaskRemoval(id,setting=false){
  const record=(setting?ui.state.task_settings:ui.state.tasks).find(t=>t.id===id);if(!record)return;
  taskDialog(setting?'删除任务设置':'删除公共任务',`<p>确认删除“${esc(record.title)}”${setting?'':`（${esc(record.due)}）`}？</p><p class="fineprint">${setting?'后续不再自动生成，已经进入清单的任务保留。':'只删除这一项；关联的待审批互换会取消。后续循环排班仍会按设置继续。'}</p><div class="modal-footer">${button('取消','close-modal','secondary')}${button('确认删除',setting?'task-setting-remove-confirmed':'task-remove-confirmed','task-delete','',`data-id="${esc(id)}"`)}</div>`);
}
document.addEventListener('change',event=>{
  const t=event.target;
  if(t.id==='task-setting-select')return fillTaskSetting(t.value);
  if(t.id==='setting-source'){
    const task=ui.state.tasks.find(task=>task.id===t.value);
    if(task){document.getElementById('setting-title').value=task.title;document.getElementById('setting-standard').value=task.standard||'由相关成员检查完成情况';}
  }
  if(t.closest('#task-setting-form'))updateTaskSettingPreview();
});
document.addEventListener('input',event=>{if(event.target.id==='setting-days')updateTaskSettingPreview();});
document.addEventListener('click',event=>{
  const b=event.target.closest('[data-action]');if(!b||b.disabled||ui.busy)return;
  const action=b.dataset.action,id=b.dataset.id;
  if(action==='tasks-delete-confirmed')return act(async()=>{const r=await api('/tasks/delete','POST',{ids:ui.deleteTaskIds});ui.deleteTaskIds=null;closeModal();return r;},r=>`已删除 ${r.deleted.length} 项任务。`);
  if(action==='task-settings')return openTaskSettings(id||'');
  if(action==='task-edit')return taskEditDialog(id);
  if(action==='tasks-delete')return tasksDeleteModal();
  if(action==='task-delete'||action==='task-setting-delete')return confirmTaskRemoval(id,action==='task-setting-delete');
  if(action==='task-member-up'||action==='task-member-down'){
    const row=b.closest('.task-member-row'),list=row.parentElement,selected=[...list.querySelectorAll('.task-member-row')].filter(r=>r.querySelector('input').checked),index=selected.indexOf(row);
    if(action==='task-member-up'&&index>0)list.insertBefore(row,selected[index-1]);
    if(action==='task-member-down'&&index>=0&&index<selected.length-1)list.insertBefore(selected[index+1],row);
    return updateTaskSettingPreview();
  }
  if(action==='task-remove-confirmed'||action==='task-setting-remove-confirmed')return act(async()=>{await api((action==='task-remove-confirmed'?'/tasks/':'/task-settings/')+id,'DELETE');closeModal();},'已删除。');
});
document.addEventListener('submit',event=>{
  const form=event.target;
  if(form.id==='batch-delete-form'){
    event.preventDefault();if(ui.busy)return;
    const ids=[...form.querySelectorAll('[name="delete-task"]:checked')].map(el=>el.value);
    if(!ids.length)return toast('请先选择要删除的任务。');
    if(ids.length>365)return toast('每次最多删除 365 项任务。');
    ui.deleteTaskIds=ids;
    return taskDialog('确认删除任务',`<p>确认删除所选的 ${ids.length} 项任务？</p><p class="fineprint">关联的待审批互换会取消，后续循环排班不变。</p><div class="modal-footer">${button('取消','close-modal','secondary')}${button('确认删除','tasks-delete-confirmed','task-delete')}</div>`);
  }
  if(!['task-setting-form','task-edit-form'].includes(form.id))return;
  event.preventDefault();if(ui.busy)return;
  const val=id=>document.getElementById(id).value;
  if(form.id==='task-edit-form'){
    const existing=ui.state.tasks.find(t=>t.id===form.dataset.id);
    const due=document.getElementById('edit-task-due')?.value||existing?.due||ui.state.clock.date;
    const standard=document.getElementById('edit-task-standard')?.value??existing?.standard??'';
    return act(async()=>{await api('/tasks/'+form.dataset.id,'PUT',{title:val('edit-task-title'),owner:val('edit-task-owner'),due,standard});closeModal();},'任务已更新。');
  }
  const members=[...form.querySelectorAll('[name="setting-member"]:checked')].map(input=>input.value);
  if(!members.length)return toast('请至少选择一位值班人员。');
  const data={title:val('setting-title'),standard:val('setting-standard'),start:val('setting-start'),mode:val('setting-mode'),days:Number(val('setting-days')),members,enabled:val('setting-mode')==='batch'||document.getElementById('setting-enabled').checked,revision:Number(form.dataset.revision)};
  return act(async()=>{const r=await api('/task-settings'+(form.dataset.id?'/'+form.dataset.id:''),form.dataset.id?'PUT':'POST',data);closeModal();return r;},r=>`任务设置已保存，新增 ${r.items.length} 项任务。`);
});

document.addEventListener('change',event=>{
 if(event.target.id==='task-delete-all')document.querySelectorAll('[name="delete-task"]:not(:disabled)').forEach(el=>el.checked=event.target.checked);
 if(event.target.name==='delete-task'){const all=[...document.querySelectorAll('[name="delete-task"]:not(:disabled)')],n=all.filter(el=>el.checked).length;const box=document.getElementById('task-delete-all');box.checked=n===all.length&&n>0;box.indeterminate=n>0&&n<all.length;}
});
