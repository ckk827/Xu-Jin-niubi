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
  function overview() {
    const {members,clock,bills}=ui.state;
    const date=new Date(clock.date+'T12:00:00');
    const hour=Number(clock.time.split(':')[0]);
    const greeting=hour<6?'夜深了':hour<12?'早上好':hour<14?'中午好':hour<18?'下午好':'晚上好';
    const tasks=ui.state.tasks.filter(t=>['今天',clock.date].includes(t.due));
    const mine=tasks.find(t=>!t.done&&t.owner===ui.member);
    const done=tasks.filter(t=>t.done).length;
    const proposal=latest()?.status==='draft'?latest():active();
    const pending=proposal?.status==='draft';
    const review=pending&&!proposal.approvals.includes(ui.member);
    const quiet=proposal?.clauses.find(c=>c.kind==='quiet'&&c.start&&c.end);
    const bill=bills.filter(b=>!b.archived).at(-1),share=bill?.shares.find(s=>s.member_id===ui.member);
    const hint=mine?'今天别忘了'+esc(mine.title)+'。':'今天没有需要你完成的任务。';
    const native=window.qt&&window.QWebChannel&&window.soulbandCompanion&&ui.state.identity?.local_demo;
    const card=(title,body,link='')=>`<section class="panel"><div class="home-title"><h2>${title}</h2>${link}</div>${body}</section>`;
    const link=(title,action)=>button(title,action,'small ghost');
    const people=members.map(m=>{
      const state=ui.state.analysis?.states.find(s=>s.member_id===m.id);
      const manual=m.manual?.expires>Date.now()/1000?m.manual:null;
      const labels={active:'有活动',resting:'可能休息',unknown:'状态未知'};
      return `<div class="home-person">${avatar(m)}<div><b>${esc(m.name)}</b><small>${esc(manual?.activity||labels[manual?.status||state?.status]||'等待判断')}</small></div></div>`;
    }).join('');
    const agreement=`<div class="home-line">${art(quiet?'quiet':'agreement')}<div><b>${quiet?'安静时间 · '+esc(quiet.start)+' — '+esc(quiet.end):esc(proposal?.title||'一起定下寝室公约')}</b><small>${proposal?proposal.approvals.length+' / '+members.length+' 已确认':'从大家的诉求开始'}</small></div>${button(review?'去确认':proposal?'查看':'去共建','to-agreement','small')}</div>`;
    const ledger=bill?`<div class="home-line">${art('expenses')}<div><b>${esc(bill.title)}　¥${(bill.total_cents/100).toFixed(2)}</b><small>${bill.shares.length} 人分摊${share?' · 我的份额 ¥'+(share.cents/100).toFixed(2):''}</small></div>${link('明细','home-bill')}</div>`:'<p class="fineprint">暂无待结清账单</p>';
    return `<div class="home-head"><h1>我们的寝室</h1><small>周${'日一二三四五六'[date.getDay()]}　·　${date.getMonth()+1} 月 ${date.getDate()} 日</small></div>
      <section class="room-banner"><svg viewBox="0 0 620 220" aria-hidden="true"><circle cx="408" cy="134" r="108" fill="#427b60"/><circle cx="408" cy="134" r="91" fill="#649875"/><path fill="#37745d" d="M0 220Q120 112 278 161T620 91V220"/><path fill="#609175" d="M141 220Q234 151 364 188T620 145V220"/><path fill="#83aa77" d="M213 220Q362 174 620 212V220"/><g fill="#ffe590"><path id="star" d="M0 -10Q1 0 9 0Q1 1 0 10Q-1 1 -9 0Q-1 -1 0 -10" transform="translate(277 65)"/><use href="#star" x="261" y="18"/><use href="#star" x="-45" y="56"/><circle cx="566" cy="36" r="3"/><circle cx="309" cy="107" r="3"/></g><g fill="#bdd3ab"><path d="M557 220q-44-45-22-45t22 45q3-69 28-62t-28 62"/><path d="M244 220q-49-31-31-36t31 36q3-54 18-43t-18 43"/></g></svg><img class="frog" alt="奶蛙" src="/static/milk/frog.png">
        <h2>${greeting}，${esc(me().name)}。</h2>
        <p>${hint}${review?'有一份草案等你看。':''}</p>
        <form id="home-talk"><input id="home-draft" autocomplete="off" aria-label="和奶蛙聊聊" maxlength="1000" placeholder="问问奶蛙，或者说说今天的事…" value="${esc(ui.homeDraft||'')}"><button>${native?'和奶蛙聊聊':'整理表达'} ↗</button></form>
      </section>
      ${ui.state.identity.starter?.length===0&&!ui.bookOpen?button('翻开奶蛙送我的修炼手册','starter-open','secondary small'):''}
      <div class="milk-grid home-grid">
        <div class="milk-stack">
          ${card('今日待办 <small>'+done+' / '+tasks.length+' 完成</small>',tasks.length?taskLines(false,tasks):'<p class="fineprint">今天没有待办</p>',link('共同生活 →','to-affairs'))}
          ${card('寝室动态',events(2),'<button class="text-button" data-action="settings-section" data-section="activity">全部动态</button>')}
        </div>
        <div class="milk-stack">
          ${card(review?'等你确认':pending?'等待室友确认':proposal?'已生效的公约':'寝室公约',agreement)}
          ${card('室友此刻','<div class="home-people">'+people+'</div>',link('我的状态','manual'))}
          ${card('公共账本',ledger,link('全部账单','home-ledger'))}
        </div>
      </div>`;
  }
  return {starter,overview,agreementBody,task,account,settings,welcome,reviewPanel,clauseSource};
})();

function account(current,unread){
  const state=ui.state;
  const simulated=state.clock.mode!=='real';
  return `<div class="top-actions">
    ${state.identity?.edition==='developer'?'<small>开发者版</small>':''}
    ${state.mode==='demo'?modeTag():!simulated?'<small>我们的寝室</small>':''}
    ${simulated?`<button class="clock-alert" data-action="settings-section" data-section="advanced">模拟时间<span> · ${esc(state.clock.date)}</span> ${esc(state.clock.time)}</button>`:''}
    <button class="inbox-button" data-action="inbox" aria-label="我的提醒" title="我的提醒">${icon('bell',20)}${unread?`<span class="count">${unread}</span>`:''}</button>
    <button class="identity" data-action="settings-section" data-section="personal" title="个人设置">${avatar(current)}<b>${esc(current.name)}</b>${state.identity?.seat?' · 演示座位':''}</button>
  </div>`;
}

function welcome(){
  const id=ui.state.identity;
  if(id.guided&&!id.profile_ready){
    const register=ui.firstMeet;
    if(window.soulbandCompanion)document.documentElement.classList.add('desktop-greeting');
    return `<main class="first-meet">
      <section class="first-card">
        <div class="frog-hello"><img src="/static/milk/frog.png" alt="奶蛙"></div>
        <div class="hello-text">
          <small>宿伴　/　Soulband</small>
          <h1>${register?'我该怎么称呼你？':'你好呀，我是奶蛙！'}</h1>
          ${register?`<p>选个头像，告诉我你的昵称。资料保存在这台电脑上，寝室里的伙伴能看到你的昵称和头像。</p>
            ${nicknameForm(true)}`:`<p>很高兴成为你们寝室的第五人。以后谁值日、公共账怎么分，都可以来问我。</p>
            ${button('认识一下吧','meet-frog')}`}
          ${ui.error?`<p role="alert">${esc(ui.error)}</p>`:''}
        </div>
      </section>
    </main>`;
  }
  return `<main class="model-onboarding welcome">
    <section class="milk-hero"><img class="milk-art" src="/static/milk/icons/connect.png" alt="">
    <h1>欢迎来到宿伴</h1><p>${id.guided?esc(me().name)+'，我们来安个家吧！有室友发来的邀请，就直接加入。':'和室友一起定公约、排值日、记账，桌面上还有奶蛙陪你。'}</p></section>
    <div class="welcome-options">
    <section class="panel"><h2>创建寝室</h2><p>用这台电脑管理寝室，选择人数后开启局域网联机。</p>
      ${button('创建寝室','connection-create')}</section>
    <section class="panel"><h2>加入已有寝室</h2><p>${window.qt?'从室友那里复制邀请，在这里粘贴并加入。':'在宿伴桌面端粘贴邀请，或在浏览器打开室友的联机地址。'}</p>
      ${window.qt?button('粘贴邀请并加入','connection-join','secondary'):button('设备联机','to-connection','secondary')}</section>
    </div>${ui.error?`<p role="alert">${esc(ui.error)}</p>`:''}
  </main>`;
}

function agreementBody(p){
  const versions=ui.state.proposals;
  const tabs=versions.length>1?`<details class="more-info" id="agreement-history"><summary>切换版本（共 ${versions.length} 版）</summary>
    <div class="version-tabs">${versions.slice().reverse().map(v=>`<button type="button" data-action="select-proposal" data-id="${esc(v.id)}" class="${p.id===v.id?'selected':''}">v${v.version}${v.id===ui.state.active_id?' · 生效':v.status==='draft'?' · 草案':''}</button>`).join('')}</div></details>`:'';
  const issues=p.conflicts.length?`<div class="conflict">请先协商以下分歧，再确认公约<br>${p.conflicts.map(esc).join('<br>')}</div>`:'';
  const clauses=p.clauses.map((c,i)=>{
    const titled=c.title&&c.title!==c.text&&!['成员诉求','成员诉求 · 待审核','共同约定','文字约定'].includes(c.title);
    const quiet=c.kind==='quiet';
    const reminder=quiet&&!c.execution_scope?.issue&&c.automation!=='manual';
    const body=ui.state.mode==='demo'&&quiet?c.text.replace('以下原始时间诉求及范围需一并审核：','原始诉求：'):c.text;
    return `<li><div>${titled?`<strong>${esc(c.title)}</strong>`:''}<p>${esc(body)}</p>
      ${quiet?`<small>${reminder?'提醒时段':'约定时段'} ${esc(c.start)} — ${esc(c.end)} · ${esc(scopeLabel(c))}</small>`:''}</div></li>`;
  }).join('');
  const title=p.title&&!['我们的宿舍共同公约','我们的寝室共同公约','共同公约','寝室公约'].includes(p.title)?`<h3>${esc(p.title)}</h3>`:'';
  return `${tabs}${issues}${title}<ol class="compact-clauses">${clauses}</ol>
    <details class="more-info" id="sources-${esc(p.id)}"><summary>条款来源与提醒方式</summary>
    ${p.clauses.map((c,i)=>`<p>${i+1}. ${clauseSource(c)} · ${c.kind==='quiet'&&!c.execution_scope?.issue&&c.automation!=='manual'?'公约生效后按条件提醒':'文字约定，不自动提醒'}</p>`).join('')}</details>`;
}

function reviewPanel(p, canSwitch){
  const members=ui.state.members;
  const rows=members.map(m=>{
    const done=p.approvals.includes(m.id);
    return `<div class="review-member ${done?'confirmed':''}">${avatar(m)}<span>${esc(m.name)}${ui.member===m.id?'（我）':''}</span><small>${icon(done?'check':'clock',14)}${done?'已确认':'待确认'}</small></div>`;
  }).join('');
  return `<section class="milk-review"><div class="review-heading"><b>成员确认</b><strong>${p.approvals.length} / ${members.length}</strong></div>
    <div class="approval-list">${rows}</div>
    ${canSwitch&&ui.state.identity?.edition!=='user'&&ui.state.identity?.local_demo?`<div class="review-switch"><label for="identity-select">切换本机成员</label>${memberPicker()}</div>`:''}</section>`;
}

function memberPicker(){
  return `<select id="identity-select">${ui.state.members.map(m=>`<option value="${esc(m.id)}" ${m.id===ui.member?'selected':''}>${esc(m.name)}</option>`).join('')}</select>`;
}

function clauseSource(clause){
  const sources=clause.sources.map(id=>ui.state.demands.find(d=>d.id===id));
  const names=sources.map(d=>d?ui.state.members.find(m=>m.id===d.member_id)?.name:null).filter(Boolean);
  return names.length?'来自 '+[...new Set(names)].map(esc).join('、')+' 的诉求':sources.length?'来自历史诉求':'人工补充';
}

function memberSettings(s){
  if(!s.identity?.local_demo)return '';
  const limit=s.room_limits.max;
  const reason=s.members.length>=limit?'寝室人数已达上限。':s.active_id?'添加成员前，请先在「寝室公约 → 调整与协商」中由全员同意撤销公约。':'';
  return `<section class="panel"><div class="panel-title">寝室成员<span class="tag">${s.members.length} / ${limit} 人</span></div>
    <div class="resident-list">${s.members.map(m=>`<span>${avatar(m)}${esc(m.name)}${m.id===ui.member?'（我）':''}${button('管理设备','member-devices','small secondary','',`data-member="${m.id}"`)}</span>`).join('')}</div>
    ${reason?`<p class="fineprint">${reason}</p>`:`${s.proposals.some(p=>p.status==='draft')?'<p class="fineprint">添加成员会归档当前草案，之后需重新生成。</p>':''}${memberForm()}`}</section>`;
}

function settings(){
  const s=ui.state,host=s.identity?.local_demo;
  const id=ui.page==='settings'?ui.settingsSection||'personal':ui.page;
  if(id==='activity')return heading('寝室动态','',button('返回寝室','to-overview','secondary small'))+
    `<section class="panel">${events(30)}</section>`;
  const groups=[
    ['我的设置',[['personal','个人与通知','bell'],['sensors','设备采集','pc']]],
    ['寝室管理',[['connection','成员与联机','users'],['models','模型与存储','spark'],['advanced','高级设置','settings']]]
  ];
  const tabs=groups.map(([group,items])=>`<div><span>${group}</span>${items.map(([key,label,glyph])=>{
    const target=['connection','models'].includes(key)?`data-action="to-${key}"`:`data-action="settings-section" data-section="${key}"`;
    return `<button type="button" ${target} ${key===id?'aria-current="page"':''}>${icon(glyph,18)}${label}</button>`;
  }).join('')}</div>`).join('');
  const views={
    personal:()=>`<section class="panel personal-card">
      <div class="profile-heading">${avatar(me())}<h2>个人资料</h2></div>
      ${nicknameForm()}
      ${host?'':button('退出当前设备登录','logout','secondary small')}</section>${notificationPanel()}`,
    sensors:()=>`<section class="panel"><div class="panel-title">参与状态判断的设备</div>
      <p class="panel-sub">只使用勾选设备的状态。没有数据时显示未知。</p>${participationForm()}</section>`+
      sensingPanel()+`<section class="panel milk-people"><div class="panel-title">成员设备 ${hostSensingButton()}</div>${s.members.map(memberCard).join('')}</section>`,
    connection:()=>connectionPage(true,memberSettings(s)),
    models:()=>'<div class="settings-caption">模型与存储</div>'+modelPanel(),
    advanced:()=>`<div class="settings-grid">
      <section class="panel"><div class="panel-title">寝室时间</div>
        ${s.clock.mode==='real'?'<p>使用北京时间，值日和提醒会按实际时间运行。</p>':
        `<p>正在使用模拟时间，值日和提醒可能与实际时间不符。</p>${host?button('恢复北京时间','use-clock'):'请联系房主切换。'}`}
        ${host&&s.identity.edition!=='user'?`<details id="clock-tools"><summary>模拟日期与时间</summary>${clockPanel()}</details>`:''}
      </section>
      ${host&&s.identity.edition!=='user'?`<section class="panel"><div class="panel-title">本机身份</div>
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
  return heading('设置')+`<div class="settings-layout">
    <nav class="settings-menu" aria-label="设置分类">${tabs}</nav>
    <div class="settings-body">${(views[id]||views.personal)()}</div></div>`;
}

function starter(){
  const steps=ui.state.identity?.starter;
  if(!steps||ui.state.mode==='unconfigured'||ui.state.room_setup_pending||ui.inbox||ui.page==='room')return '';
  const tasks=[
    ['agreement','看看寝室公约','在这里说说你的生活习惯。提交后室友都能看到，先看看就好。'],
    ['affairs','找到公共账本','买了公共用品，可以在这里记账、选分摊人。练习时不用真的记一笔。'],
    ['settings','看看个人资料','这里可以换头像、修改昵称，也能调整通知。']
  ];
  const current=tasks.find(([key])=>key===ui.tour&&key===ui.page);
  const finished=tasks.every(([key])=>steps.includes(key));
  const book='<span class="guide-book"><img src="/static/milk/brand.svg" alt=""></span>';
  if(current)return `<aside class="guide-note" role="region" aria-label="奶蛙指引">
    <b><img src="/static/milk/brand.svg" alt="奶蛙" width="32" height="32">　${current[1]}</b><p>${current[2]}</p>${button('我知道了','starter-read','small')}
    ${button('稍后再看','starter-close','secondary small')}</aside>`;
  if(!ui.bookOpen)return `<button class="guide-launch ${finished?'':'new'}" data-action="starter-open" aria-label="奶蛙修炼手册">${book}</button>`;
  return `<aside class="guide-note"><b>奶蛙修炼手册</b>
    <p>${finished?'都看过啦！随时可以再来翻翻。':'这是我送你的手册。基础配置已经完成，挑一项，我带你去看看。'}</p>
    <small>✓ 本机资料　✓ 创建寝室　✓ 选择模型</small>
    ${tasks.map(([key,title])=>button((steps.includes(key)?'✓　':'→　')+title,'starter-visit','secondary small','',`data-step="${key}"`)).join('')}
    ${button('收起手册','starter-close','small')}</aside>`;
}
