/* Loaded only by the milk edition. Keep application actions and identity checks shared. */
window.milkTheme = (() => {
  document.title = '宿伴 Soulband · 奶家风格UI';
  document.querySelector('link[rel=icon]').href='/static/milk/brand.svg';
  document.querySelector('meta[name=theme-color]').content='#f8f7ef';
  const art = key => `<img class="milk-art" src="/static/milk/icons/${key}.png" alt="">`;
  function task(title) {
    if (/采购|购买|补充|买|用品清单/.test(title)) return art('supplies');
    if (/扫|拖地|地面|打扫|保洁|清洁/.test(title)) return art('sweep');
    if (/垃圾|废品/.test(title)) return art('trash');
    return '';
  }
  function shortcut(key,label,note,action) {
    return `<button class="milk-short" data-action="${action}">${art(key)}<span><b>${label}</b><small>${esc(note)}</small></span>${icon('chevron',15)}</button>`;
  }
  function overview() {
    const {members,tasks,analysis}=ui.state;
    const current=active(), draft=latest(), proposal=draft||current;
    const quiet=current?.clauses.find(c=>c.kind==='quiet'&&c.start&&c.end);
    const done=tasks.filter(t=>t.done).length;
    const title=quiet ? `${esc(quiet.start)} 起，轻声一点` :
      current?'看看大家的约定':draft?'一起确认公约吧':'一起定下寝室公约';
    const note=quiet ? `安静时段至${quiet.end<quiet.start?'次日':''} ${esc(quiet.end)} · 适用范围见公约` :
      current?`已有 ${current.clauses.length} 条共同约定`:'从每个人的生活习惯说起。';
    const approval=proposal ? `${proposal.approvals.length}/${members.length} 人已确认 · ${proposal.id===current?.id?'已生效':'待审核'}`:'待共建';
    return heading('寝室概览')+`
      <div class="milk-grid">
        <section class="milk-hero">${art('quiet')}<b>${quiet?'公约 · 安静时间':'我们的寝室'}</b>
          <h2>${title}</h2><p>${note}</p>
          <div class="hero-actions">${current?'':button(draft?'审核公约':'开始共建公约','to-agreement')}
          ${button('体验主动提醒','analyze',current?'':'secondary')}</div>
        </section>
        <div class="milk-links">${shortcut('agreement','共同公约',approval,'to-agreement')}
          ${shortcut('message','私密沟通','把想说的话先写下来','to-private')}</div>
      </div>
      <div class="milk-grid">
        <div class="milk-stack"><section class="panel milk-tasks"><div class="panel-title">公共待办
          <button class="text-button" data-action="to-affairs">${done}/${tasks.length} 已完成 ${icon('chevron',13)}</button></div>
          <progress value="${done}" max="${tasks.length||1}" aria-label="待办完成进度"></progress>
          ${tasks.length?taskLines():empty('还没有公共待办','tasks')}
          ${button('管理公共事务','to-affairs','secondary small','arrow')}
        </section>
      <section class="panel"><div class="panel-title">寝室动态${button('查看记录','to-settings','small ghost','chevron')}</div>${events(3)}</section>
        </div><section class="panel milk-people"><div class="panel-title">伙伴此刻${button('纠正我的状态','manual','small ghost','edit')}</div>
          ${members.map(memberCard).join('')}
          <div class="member-footer">${hostSensingButton()}</div>
        </section>
      </div>
      ${analysis?`<div class="panel milk-summary"><strong>${esc(analysis.source)} · ${analysis.elapsed}s</strong>
        <p>${esc(analysis.summary)}</p>${analysis.blocked.length?'程序拦截：'+esc(analysis.blocked.join('；')):''}</div>`:''}
      <div class="milk-bottom">${shortcut('reminder','我的提醒','查看收件箱','inbox')}
        ${shortcut('expenses','费用分摊','公共记账','to-affairs')}
        ${shortcut('connect','设备联机','管理寝室设备','to-connection')}</div>
      ${sensorBanner()}
      `;
  }
  return {overview,task};
})();
