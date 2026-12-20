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
      ${s.identity.achievements?.includes('warm_home')?`<div class="home-award">${icon('home',18)}<strong>温暖的家</strong><small>已注册账户并创建寝室</small></div>`:''}
      ${ui.tour==='settings'&&ui.lesson>=0?practicePanel():nicknameForm()}
      ${host?'':button('退出当前设备登录','logout','secondary small')}${localAccountControls()}</section>${notificationPanel()}`,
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

function growthSummary(growth){
  if(!growth)return '';
  const {level,xp,level_start:start,next_level:next}=growth;
  const remaining=next===null?'已满级':`再得 ${next-xp} 经验升级`;
  return `<section class="frog-growth" aria-label="奶蛙成长">
    <div><strong>奶蛙 Lv.${level}</strong><small>累计 ${xp} 经验</small></div>
    <progress aria-label="本级经验" value="${next===null?1:xp-start}" max="${next===null?1:next-start}"></progress>
    <small role="status">${remaining}</small>
  </section>`;
}

// Rasterize the SVG noise once while idle, outside the click-to-open path.
function warmManual(){
  const art=new Image();
  art.src='/static/milk/reading.svg';
  const paper=new Image();
  paper.onload=()=>{
    const tile=document.createElement('canvas');
    tile.width=paper.width;tile.height=paper.height;
    tile.getContext('2d').drawImage(paper,0,0);
    document.documentElement.style.setProperty('--manual-grain',`url(${tile.toDataURL()})`);
  };
  paper.src='/static/milk/paper.svg';
}

function giftScene(book){
  const hello=ui.gift==='hello', dock=ui.gift==='dock';
  const message=hello?esc(me().name)+'，欢迎回家！我是奶蛙，给你准备了一份见面礼。':
    dock?'收好啦！点右下角的手册，我陪你做第一项练习。':'送你一本《奶蛙修炼手册》！我们一起用它熟悉寝室吧。';
  return `<div class="gift-scene gift-${ui.gift}" role="dialog" aria-modal="true" aria-label="奶蛙的见面礼">
    <div class="gift-friend"><span class="gift-actor">
      <img src="/static/milk/frog.png" alt="奶蛙">
      <svg viewBox="0 0 464 608" aria-hidden="true">
        <defs>
          <linearGradient id="paw" gradientUnits="userSpaceOnUse" x1="0" y1="266" x2="0" y2="482">
            <stop stop-color="#ffed91"/><stop offset=".7" stop-color="#ffdb75"/><stop offset="1" stop-color="#e6a345"/>
          </linearGradient>
        </defs>
        <path class="gift-pocket" d="M117 392 Q218 422 328 392 Q323 490 225 490 Q123 490 117 392Z" fill="url(#paw)" stroke="#eab34b" stroke-width="5"/>
        <g stroke="url(#paw)" stroke-width="65" stroke-linecap="round" fill="none"><path/><path/></g>
      </svg>
    </span>
      <div aria-live="polite">${message}
      ${hello?'<button class="btn" data-action="gift-show">看看礼物</button>':''}</div>
    </div>
    ${hello?'':`<button class="guide-launch ${dock?'new':''}" data-action="${dock?'starter-open':'gift-take'}"
      aria-label="${dock?'奶蛙修炼手册':'收下奶蛙修炼手册'}"><span class="gift-arrow" aria-hidden="true"></span>${book}</button>`}
    <button class="gift-skip" data-action="gift-skip">稍后再看</button>
  </div>`;
}

function starter(){
  const steps=ui.state.identity?.starter;
  const growth=ui.state.identity?.growth;
  if(!steps||ui.state.mode==='unconfigured'||ui.state.room_setup_pending||ui.inbox||ui.page==='room')return '';
  const tasks=[['agreement','制定寝室公约'],['affairs','记账与结清'],['settings','试换头像和昵称']];
  const finished=tasks.every(([key])=>steps.includes(key));
  const pending=!finished||['daily','weekly'].some(period=>growth?.[period]?.some(item=>!item.done));
  const book='<span class="guide-book"><img src="/static/milk/brand.svg" alt=""></span>';
  const key='milk-gift:'+(ui.state.identity.companion?.room||ui.state.room_id)+':'+ui.member;
  if(ui.giftKey!==key){
    if(!ui.giftKey)(window.requestIdleCallback||window.setTimeout)(warmManual);
    ui.giftKey=key;
    ui.gift=ui.state.identity.guided&&!steps.length&&!localStorage.getItem(key)?'hello':null;
  }
  if(ui.gift)return giftScene(book);
  if(ui.tour)return practiceNote();
  if(!ui.bookOpen)return `<button class="guide-launch ${pending?'new':''}" data-action="starter-open" aria-label="奶蛙修炼手册">${book}</button>`;
  return `<div class="manual-layer" role="dialog" aria-modal="true" aria-labelledby="manual-title">
    <div class="manual-spread">
      <section class="manual-sheet manual-life">
        <h2 id="manual-title">奶蛙修炼手册</h2>
        <img src="/static/milk/reading.svg" alt="奶蛙在荷叶上看书">
        ${growthSummary(growth)}
      </section>
      <section class="manual-sheet manual-list">
        ${manualChecklist(tasks,steps,growth,finished)}
        <button data-action="starter-close" class="manual-close">收起手册</button>
      </section>
    </div>
  </div>`;
}

function manualChecklist(tasks,steps,growth,finished){
  const sections=[['starter','新手'],['daily','每日'],['weekly','每周']];
  const active=ui.manualSection||'starter';
  const starter=active==='starter';
  const items=starter?tasks.map(([key,title])=>({key,title,done:steps.includes(key),xp:growth?.available?.[key]})):growth?.[active]||[];
  const next=tasks.find(([key])=>!steps.includes(key));
  const hint=starter?(finished?'全都打勾啦，辛苦了！':`点「${next[1]}」，我陪你一步步试。`):
    (active==='daily'?'每天 00:00 刷新 · 试行期只记进度':'每周一 04:00 刷新');
  return `<div class="manual-index" role="group" aria-label="任务分类">
      ${sections.map(([id,label])=>`<button data-action="manual-section" data-section="${id}" aria-pressed="${active===id}">${label}<span class="manual-read">任务</span></button>`).join('')}
      ${items.length?`<small aria-label="完成进度">${items.filter(item=>item.done).length} / ${items.length}</small>`:''}
    </div>
    <div class="manual-entries">${items.length?items.map(item=>manualRow(item,starter)).join(''):`
      <div class="manual-empty">
        <svg aria-hidden="true" viewBox="0 0 120 64" fill="none" stroke="#436655" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path fill="#c3d9a3" d="M12 45C9 25 103 24 107 42L72 46 101 51C75 65 15 58 12 45Z"/>
          <path fill="#ffdc78" d="M32 43C36 33 31 10 57 10S80 32 87 43Q63 53 32 43Z"/>
          <path d="M43 29q4-5 8 0m14 0q4-5 8 0m-21 7q6 3 12 0M5 58h17m74-1h15"/>
          <path stroke="#b77729" d="M87 18q9 0 9-10 0 10 9 10-9 0-9 10 0-10-9-10Z"/>
        </svg>
        ${active==='daily'?'今天':'本周'}还没有任务
      </div>`}</div>
    <p class="manual-voice">${hint}</p>`;
}

function manualRow({key,title,done,xp,count,target},starter){
  const sketches={
    chat:'<path fill="#a3cfb2" d="M3 15C3 1 32 0 32 15Q32 28 16 26L7 31L9 24Q3 22 3 15Z"/><path d="M10 15h1m6 0h1m6 0h1"/>',
    play:'<circle fill="#ffca80" cx="18" cy="18" r="14"/><path d="M4 18h28M18 4v28M8 8q11 10 0 20M28 8q-11 10 0 20"/>',
    duty:'<path d="M26 3L17 18"/><path fill="#ffda83" d="M14 14L23 19L19 32Q9 29 4 23Z"/><path d="M11 27l4-5m0 7 3-5"/>',
    agreement:'<path fill="#ffda83" d="M7 6l21-2 1 26-23 1z"/><path fill="#fffbea" d="M11 3l-1 5 13-1-1-5z"/><path d="M11 14l12-1M11 19l7-1M17 24l3 2 6-6"/>',
    affairs:'<path fill="#a3cfb2" d="M7 5l21-2 1 26-21 2z"/><path d="M12 5l1 25M5 11h4M5 17h4M5 24h4"/><circle fill="#ffda74" cx="24" cy="21" r="9"/><path d="M21 17l3 4 3-4M21 22h6M24 21v5"/>',
    settings:'<path fill="#f5c0a4" d="M3 10Q2 7 7 7L30 6Q33 6 33 10L32 28 4 29Z"/><path fill="#fffbea" d="M13 9l1-6 9-1 1 7z"/><circle cx="13" cy="16" r="3" fill="#fffbea"/><path d="M8 24q5-10 10 0M22 15h7M22 20h5"/>'
  };
  const tag=starter?'button':'div';
  return `<${tag} class="manual-row" ${starter?`data-action="starter-visit" data-step="${key}"`:''}>
    <svg aria-hidden="true" viewBox="0 0 36 36">${sketches[key]||sketches.agreement}</svg>
    <span>${esc(title)}${starter?'':` <small>${count}/${target}</small>`}</span><small>${!done&&xp?'+'+xp+' 经验':''}</small>
    <svg aria-hidden="true" viewBox="0 0 36 36"><path d="M5 7Q15 5 29 6L30 30Q17 29 6 31Z"/>
      ${done?'<path class="manual-tick" d="M9 16L16 24Q22 13 33 3"/>':''}</svg>
    ${done?'<span class="manual-read">✓ 已完成</span>':''}
  </${tag}>`;
}

// Exercises live in the same panels as the real forms, with separate field IDs.
// No practice form uses a business submit handler.
const exercises={
  agreement:[
    ['.field','写一条希望大家遵守的约定，比如“晚上十一点后戴耳机”。'],
    ['.practice-submit','点「提交诉求」。正式提交的诉求在寝室里公开，记得保护隐私。','提交诉求'],
    ['.practice-result','把大家的诉求汇总起来，点「生成公约草案」。这次我们用你的诉求做示范。','生成公约草案'],
    ['.practice-result','逐条核对草案，有分歧先协商。认可这版，再点下方按钮确认。','确认此版本'],
    ['.practice-result','你已确认。实际公约需要全员确认才生效，修改后要重新确认。','模拟全员确认']
  ],
  affairs:[
    ['.field','先给账单起个名字，比如“洗衣液”。'],
    ['.practice-money','填入这笔开销的总金额，比如 12.50。'],
    ['.practice-members','勾选自己和一起分摊的室友。这次选上自己，才能练习结清。'],
    ['.practice-submit','点「预览分摊」，核对每个人的金额。','预览分摊'],
    ['.practice-result','核对分摊明细，确认无误后记一笔。','记一笔公共账单'],
    ['.practice-result','实际付清自己的份额后，再点「确认本人已结清」。这个按钮不会转账。','确认本人已结清'],
    ['.practice-result','每人只能确认自己的份额。所有人结清后，账单会自动移入「已归档账单」。','查看归档示例']
  ],
  settings:[
    ['.frog-avatars','选一个喜欢的头像试试。'],
    ['.field','试着输入一个昵称，看看室友会怎样称呼你。'],
    ['.practice-submit','点「预览资料」，看看头像和昵称的搭配。','预览资料']
  ]
};

function practiceNote(){
  const steps=exercises[ui.tour],n=ui.lesson;
  const preview=n===steps.length;
  const tip=n<0?`先点导航里的「${pages[ui.tour][0]}」。`:preview?ui.preview:steps[n][1];
  return `<svg id="practice-shade" class="guide-shade" aria-hidden="true"><path fill="#0b251f" fill-opacity=".79" fill-rule="evenodd"/></svg><aside class="guide-note" aria-label="奶蛙指引">
    <b><img src="/static/milk/frog.png" width="40" alt="奶蛙"> 练习模式 · ${n+2} / ${steps.length+2}</b>
    <p aria-live="polite">${esc(tip)}</p>
    <small>练习内容仅供预览，不会发布或保存。</small>
    <div>${preview?button('完成练习','starter-read','small'):n>=0&&!steps[n][2]?button('下一步','practice-next','small'):''}
    ${n>0?button('上一步','practice-back','secondary small'):''}
    ${button('退出练习','starter-close','ghost small')}</div></aside>`;
}

function practicePanel(){
  const key=ui.tour;
  const forms={
    agreement:'<div class="field"><label for="trial-text">我的诉求</label><textarea id="trial-text" required maxlength="1500" placeholder="写下你的建议"></textarea></div>',
    affairs:`<div class="field"><label for="trial-text">账单名称</label><input id="trial-text" maxlength="80" required></div>
      <div class="field practice-money"><label for="trial-amount">总金额（元）</label><input id="trial-amount" type="number" min="0.01" max="999999.99" step="0.01" required></div>
      <fieldset class="practice-members"><legend>参与分账成员</legend>${ui.state.members.map(m=>`<label><input type="checkbox" name="participant" value="${esc(m.id)}"> ${esc(m.name)}</label>`).join('')}</fieldset>`,
    settings:`<fieldset class="frog-avatars"><legend>我的头像</legend>${[['initial','昵称缩写'],['big','大奶蛙'],['little','小奶蛙']].map(([id,label])=>`<label><input type="radio" name="trialAvatar" value="${id}">${avatar({...me(),avatar:id})}${label}</label>`).join('')}</fieldset>
      <div class="field"><label for="trial-text">我的昵称</label><input id="trial-text" maxlength="20" required></div>`
  };
  return `<div id="practice-panel"><strong>奶蛙陪练 · 仅预览</strong>${forms[key]}
    <div class="practice-submit">${button(exercises[key].find(step=>step[0]==='.practice-submit')[2],'practice-next','small')}</div><section class="practice-result" hidden></section></div>`;
}


function practiceResult(panel,step,final){
  const result=panel.querySelector('.practice-result');
  const text=panel.querySelector('#trial-text').value.trim();
  const title=esc(text);
  let body;
  if(ui.tour==='agreement'){
    const status=['我的公开诉求','公约草案 · 待确认','我已确认 · 等待室友','全员已确认 · 已生效'][step-2];
    body=`<b>${status}</b><p>${step===2?'':'第一条　'}${title}</p>`;
    ui.preview='大家都确认后，这份公约就生效啦！';
  }else if(ui.tour==='affairs'){
    const cents=Math.round(panel.querySelector('#trial-amount').valueAsNumber*100);
    const ids=[...panel.querySelectorAll(':checked')].map(el=>el.value);
    const rows=ids.map((id,i)=>{
      const share=Math.floor(cents/ids.length)+Number(i<cents%ids.length);
      const paid=final||(step===6&&id===ui.member);
      return `<div>${esc(person(id).name)}　¥${(share/100).toFixed(2)}　${paid?'已结清':step===4?'':'待结清'}</div>`;
    });
    body=`<b>${final?'已归档账单':step===4?'分摊预览':'公共账单'} · ${title}</b><p>合计 ¥${(cents/100).toFixed(2)}</p>${rows.join('')}`;
    ui.preview='全部结清啦！以后可以在公共记账下方的「已归档账单」查到它。';
  }else{
    const label=panel.querySelector(':checked').closest('label').lastChild.textContent.trim();
    body=`<b>资料预览</b><p>${esc(label)} · ${title}</p>`;
    ui.preview='这就是你的资料预览。正式更改时记得保存哦。';
  }
  patchApplication(body+(final?'':button(exercises[ui.tour][step][2],'practice-next','small')),result);
}


// Keep the same actor across layouts. Measure the two poses before painting either.
function presentManual(){
  const actor=document.querySelector('.gift-actor');
  const speech=actor.nextElementSibling;
  const start=actor.getBoundingClientRect();
  const offer=ui.gift==='hello';
  ui.gift=offer?'offer':'dock';
  updateGuide();
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const end=actor.getBoundingClientRect();
  const center=(r,axis)=>axis==='x'?r.left+r.width/2:r.top+r.height/2;
  const dx=center(start,'x')-center(end,'x'),dy=center(start,'y')-center(end,'y');
  const duration=offer?1220:760,delay=offer?1430:0;
  const timing={duration,delay,fill:'backwards',easing:'cubic-bezier(.42,0,.2,1)'};
  actor.animate([{transform:`translate(${dx}px,${dy}px) scale(${start.width/end.width})`},{transform:'none'}],timing);
  speech.animate([{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'none'}],
    {delay:delay+duration-310,duration:390,fill:'backwards'});
  if(!offer)return;
  const scene=actor.closest('.gift-scene');
  const book=scene.querySelector('.guide-launch');
  const dest=book.getBoundingClientRect();
  const arms=actor.querySelectorAll('g path');
  const pocket=actor.querySelector('.gift-pocket');
  const body=actor.querySelector('img');
  scene.classList.add('presenting');
  book.disabled=true;
  // Joint positions in the 464 x 608 character canvas. The book follows both hands.
  const poses=[
    [0,55,391,409,391,225,438,0],
    [520,167,424,305,411,236,440,0],
    [810,171,386,297,386,234,364,1],
    [1250,158,286,306,286,232,258,1],
    [1470,158,286,306,286,232,258,1],
    [1830,111,277,353,277,232,258,1],
    [2210,55,391,409,391,232,258,1]
  ];
  const release=1430,scale=start.width/464;
  const clock=document.timeline.currentTime??performance.now();
  function frame(now){
    if(!scene.isConnected||ui.gift!=='offer')return;
    const t=Math.max(0,now-clock);
    const i=poses.findIndex(row=>row[0]>t);
    const a=poses[i<0?poses.length-1:i-1],b=i<0?a:poses[i];
    const u=i<0?1:(t-a[0])/(b[0]-a[0]);
    const [,lx,ly,rx,ry,x,y,opacity]=a.map((v,k)=>v+(b[k]-v)*u*u*(3-2*u));
    arms[0].setAttribute('d',`M94 312 Q36 386 ${lx} ${ly}`);
    arms[1].setAttribute('d',`M370 312 Q428 386 ${rx} ${ry}`);
    const fade=Math.min(1,t/170,Math.max(0,(2210-t)/170));
    actor.querySelector('svg').style.opacity=fade;
    body.style.clipPath=fade>.48?'polygon(0 0,100% 0,100% 46%,84% 54%,85.5% 65%,85% 71%,100% 71%,100% 100%,0 100%,0 71%,15% 71%,14.5% 65%,16% 54%,0 46%)':'';
    pocket.style.opacity=Math.min(1,Math.max(0,(1440-t)/420));
    const f=Math.min(1,Math.max(0,(t-release)/duration));
    const ease=f*f*(3-2*f);
    const tx=(start.left+x*scale-center(dest,'x'))*(1-ease);
    const ty=(start.top+y*scale-center(dest,'y'))*(1-ease)-Math.sin(f*Math.PI)*44;
    const size=140*scale/book.offsetWidth;
    book.style.transform=`translate(${tx}px,${ty}px) scale(${size+(dest.width/book.offsetWidth-size)*ease})`;
    book.style.opacity=opacity;
    if(f<1){requestAnimationFrame(frame);return;}
    book.style.transform=book.style.opacity='';
    scene.classList.remove('presenting');
    book.disabled=false;
    book.focus({preventScroll:true});
  }
  frame(clock);
}
