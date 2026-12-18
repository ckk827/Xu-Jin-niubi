/* Loaded only by the milk edition. Keep application actions and identity checks shared. */
window.milkTheme = (() => {
  document.title = '宿伴 Soulband';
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
    const {members,tasks}=ui.state;
    const current=active(), draft=latest(), proposal=draft?.status==='draft'?draft:current;
    const quiet=current?.clauses.find(c=>c.kind==='quiet'&&c.start&&c.end);
    const done=tasks.filter(t=>t.done).length;
    const approvalText=(p,people)=>`已有 ${p.approvals.length} / ${people.length} 人确认，全部确认后生效。`;
    const pending=draft?.status==='draft' && draft.id!==current?.id;
    const title=pending?'一起确认公约吧':quiet ? `${esc(quiet.start)} 起，轻声一点` :
      current?'看看大家的约定':'一起定下寝室公约';
    const note=pending?approvalText(draft,members):quiet ? `安静时段至${quiet.end<quiet.start?'次日':''} ${esc(quiet.end)} · 适用范围见公约` :
      current?`已有 ${current.clauses.length} 条共同约定`:'从每个人的生活习惯说起。';
    const approval=proposal ? `${proposal.approvals.length}/${members.length} 人已确认 · ${proposal.id===current?.id?'已生效':'待审核'}`:'待共建';
    return heading('寝室概览')+`
      <div class="milk-grid">
        <section class="milk-hero">${art('quiet')}<b>${pending?'公约草案':quiet?'公约 · 安静时间':'我们的寝室'}</b>
          <h2>${title}</h2><p>${note}</p>
          <div class="hero-actions">${button(pending?'审核公约':current?'查看公约':'开始共建公约','to-agreement')}
          ${ui.state.identity?.local_demo?button('邀请室友','to-connection','secondary'):''}</div>
        </section>
        <div class="milk-links">${shortcut('agreement','共同公约',approval,'to-agreement')}
          ${shortcut('message','私密沟通','把想说的话先写下来','to-private')}</div>
      </div>
      <div class="milk-grid">
        <div class="milk-stack"><section class="panel milk-tasks"><div class="panel-title">公共待办
          ${tasks.length?`<button class="text-button" data-action="to-affairs">${done}/${tasks.length} 已完成 ${icon('chevron',13)}</button>`:''}</div>
          ${tasks.length?`<progress value="${done}" max="${tasks.length}" aria-label="待办完成进度"></progress>${taskLines()}`:empty('还没有公共待办','tasks')}
          ${button('管理公共事务','to-affairs','secondary small','arrow')}
        </section>
      <section class="panel"><div class="panel-title">寝室动态<button class="text-button" data-action="settings-section" data-section="activity">全部动态 ${icon('chevron',13)}</button></div>${events(3)}</section>
        </div><section class="panel milk-people"><div class="panel-title">伙伴此刻${button('纠正我的状态','manual','small ghost','edit')}</div>
          ${members.map(memberCard).join('')}
          <div class="member-footer">${hostSensingButton()}</div>
        </section>
      </div>
      <div class="milk-bottom">${shortcut('reminder','我的提醒','查看收件箱','inbox')}
        ${shortcut('expenses','费用分摊','公共记账','to-affairs')}
        ${shortcut('connect','设备联机','管理寝室设备','to-connection')}</div>

      `;
  }
  return {overview,task,account,settings,welcome,reviewPanel,clauseSource};
})();

function account(current,unread){
  const state=ui.state;
  const simulated=state.clock.mode!=='real';
  return `<div class="top-actions">
    ${state.mode==='demo'?modeTag():''}
    ${simulated?`<button class="clock-alert" data-action="settings-section" data-section="advanced">模拟时间 · ${esc(state.clock.date)} ${esc(state.clock.time)}</button>`:''}
    <button class="inbox-button" data-action="inbox" aria-label="我的提醒" title="我的提醒">${icon('bell',20)}${unread?`<span class="count">${unread}</span>`:''}</button>
    <button class="identity" data-action="settings-section" data-section="personal" title="个人设置">${avatar(current)}<b>${esc(current.name)}</b>${state.identity?.seat?' · 演示座位':''}</button>
  </div>`;
}

function welcome(){
  return `<main class="model-onboarding welcome">
    <section class="milk-hero"><img class="milk-art" src="/static/milk/icons/connect.png" alt="">
    <h1>欢迎来到宿伴</h1><p>和室友一起定公约、排值日、记账，桌面上还有奶蛙陪你。</p></section>
    <div class="welcome-options">
    <section class="panel"><h2>创建寝室</h2><p>用这台电脑管理寝室，选择人数后开启局域网联机。</p>
      ${button('创建寝室','connection-create')}</section>
    <section class="panel"><h2>加入已有寝室</h2><p>${window.qt?'从室友那里复制邀请，在这里粘贴并加入。':'在宿伴桌面端粘贴邀请，或在浏览器打开室友的联机地址。'}</p>
      ${window.qt?button('粘贴邀请并加入','connection-join','secondary'):button('设备联机','to-connection','secondary')}</section>
    </div>${ui.error?`<p role="alert">${esc(ui.error)}</p>`:''}
  </main>`;
}

function reviewPanel(p, canSwitch){
  const members=ui.state.members;
  const rows=members.map(m=>{
    const done=p.approvals.includes(m.id);
    return `<div class="review-member ${done?'confirmed':''}">${avatar(m)}<span>${esc(m.name)}${ui.member===m.id?'（我）':''}</span><small>${icon(done?'check':'clock',14)}${done?'已确认':'待确认'}</small></div>`;
  }).join('');
  return `<section class="milk-review"><div class="review-heading"><b>成员确认</b><strong>${p.approvals.length} / ${members.length}</strong></div>
    <div class="approval-list">${rows}</div>
    ${canSwitch&&ui.state.identity?.local_demo?`<div class="review-switch"><label for="identity-select">切换本机成员</label>${memberPicker()}</div>`:''}</section>`;
}

function memberPicker(){
  return `<select id="identity-select">${ui.state.members.map(m=>`<option value="${esc(m.id)}" ${m.id===ui.member?'selected':''}>${esc(m.name)}</option>`).join('')}</select>`;
}

function clauseSource(clause){
  const sources=clause.sources.map(id=>ui.state.demands.find(d=>d.id===id));
  const names=sources.map(d=>d?ui.state.members.find(m=>m.id===d.member_id)?.name:null).filter(Boolean);
  return names.length?'来自 '+[...new Set(names)].map(esc).join('、')+' 的诉求':sources.length?'来自历史诉求':'人工补充';
}

function settings(){
  const s=ui.state,host=s.identity?.local_demo;
  const sections={personal:'个人与通知',sensors:'设备采集',models:'模型与存储',activity:'寝室动态',advanced:'高级设置'};
  const id=ui.settingsSection||'personal';
  const tabs=Object.entries(sections).map(([key,name])=>key==='models'?
    button(name,'to-models','secondary small'):
    `<button data-action="settings-section" data-section="${key}" aria-pressed="${id===key}">${name}</button>`).join('');
  const views={
    personal:()=>`<div class="settings-grid">${profilePanel()}<div class="stack">${notificationPanel()}
      <section class="panel"><div class="panel-title">${icon('users',17)}我的状态</div>
      <p class="panel-sub">手动设置保留 30 分钟，随时可以清除。</p>${button('更新我的状态','manual','secondary','edit')}</section></div></div>`,
    sensors:()=>sensingPanel(),
    activity:()=>`<section class="panel"><div class="panel-title">最近动态</div>${events(30)}</section>`,
    advanced:()=>`<div class="settings-grid">
      <section class="panel"><div class="panel-title">寝室时间</div>
        ${s.clock.mode==='real'?'<p>使用北京时间，值日和提醒会按实际时间运行。</p>':
        `<p>正在使用模拟时间，值日和提醒可能与实际时间不符。</p>${host?button('恢复北京时间','use-clock'):'请联系房主切换。'}`}
        ${host?`<details id="clock-tools"><summary>模拟日期与时间</summary>${clockPanel()}</details>`:''}
      </section>
      ${host?`<section class="panel"><div class="panel-title">本机身份</div>
        <label for="identity-select">当前成员</label>
        ${memberPicker()}
        <p class="fineprint">本机可切换成员并以该身份操作。切换后会关闭当前聊天，并暂停原成员的电脑采集。</p>
        <details id="seat-tools"><summary>同机演示</summary><div class="seat-links">${s.members.map(m=>`<a class="btn small secondary" href="/?seat=${encodeURIComponent(m.id)}" target="_blank" rel="noopener">${esc(m.name)}</a>`).join('')}</div>
        ${s.simulate_devices?button('电脑切回模拟','simulate-pc','secondary small'):''}</details></section>`:''}
      <section class="panel"><div class="panel-title">提醒与判断</div>
        ${button('按公约检查提醒','analyze','secondary','bell')}
        <p class="fineprint">符合已生效公约的提醒条件时，相关成员可能收到通知。</p>
        ${s.analysis?`<p>${esc(s.analysis.source)} · ${esc(s.analysis.elapsed)} 秒</p><p>${esc(s.analysis.summary)}</p><p>${esc(s.analysis.blocked.join('；'))}</p>`:''}
      </section></div>`
  };
  return heading('设置')+`<nav class="preferences" aria-label="设置分类">${tabs}</nav>`+(views[id]||views.personal)();
}
