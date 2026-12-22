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
      return `<div class="home-person">${avatar(m)}<div><b>${esc(m.name)}${titleBadge(m)}</b><small>${esc(manual?.activity||labels[manual?.status||state?.status]||'等待判断')}</small></div></div>`;
    }).join('');
    const agreement=`<div class="home-line">${art(quiet?'quiet':'agreement')}<div><b>${quiet?'安静时间 · '+esc(quiet.start)+' — '+esc(quiet.end):esc(proposal?.title||'一起定下寝室公约')}</b><small>${proposal?proposal.approvals.length+' / '+members.length+' 已确认':'从大家的诉求开始'}</small></div>${button(review?'去确认':proposal?'查看':'去共建','to-agreement','small')}</div>`;
    const ledger=bill?`<div class="home-line">${art('expenses')}<div><b>${esc(bill.title)}　¥${(bill.total_cents/100).toFixed(2)}</b><small>${bill.shares.length} 人分摊${share?' · 我的份额 ¥'+(share.cents/100).toFixed(2):''}</small></div>${link('明细','home-bill')}</div>`:'<p class="fineprint">暂无待结清账单</p>';
    const roomName=ui.state.room_name||'我们的寝室';
    const canRenameRoom=ui.state.identity?.local_demo&&ui.member==='m1';
    return `<div class="home-head"><div class="room-heading"><h1>${esc(roomName)}</h1>${canRenameRoom?`<button type="button" class="room-rename-btn" data-action="room-rename" aria-label="修改寝室名称" title="修改寝室名称">${icon('edit',13)}<span>改名</span></button>`:''}</div><small>周${'日一二三四五六'[date.getDay()]}　·　${date.getMonth()+1} 月 ${date.getDate()} 日</small></div>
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
    ${state.mode==='demo'?modeTag():!simulated?'<small>'+esc(state.room_name||'我们的寝室')+'</small>':''}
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
          ${register?nicknameForm(true):`<p>很高兴成为你们寝室的第五人。以后谁值日、公共账怎么分，都可以来问我。</p>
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
    return `<div class="review-member ${done?'confirmed':''}">${avatar(m)}<span>${esc(m.name)}${ui.member===m.id?'（我）':''}${titleBadge(m)}</span><small>${icon(done?'check':'clock',14)}${done?'已确认':'待确认'}</small></div>`;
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
  const cards=s.members.map(m=>`<article class="resident-card">
    <div class="resident-person">${avatar(m)}<div class="resident-meta">
      <div class="resident-name"><strong>${esc(m.name)}</strong>${titleBadge(m)}${m.id===ui.member?'<span class="resident-me">我</span>':''}</div>
    </div></div>
    ${button('管理设备','member-devices','small secondary resident-devices','',`data-member="${esc(m.id)}"`)}
  </article>`).join('');
  return `<section class="panel member-panel"><div class="panel-title">寝室成员<span class="tag">${s.members.length} / ${limit} 人</span></div>
    <div class="resident-list">${cards}</div>
    ${reason?`<p class="resident-reason fineprint">${reason}</p>`:`<div class="resident-add">${s.proposals.some(p=>p.status==='draft')?'<p class="fineprint">添加成员会归档当前草案，之后需重新生成。</p>':''}${memberForm()}</div>`}</section>`;
}

function achievementIcon(key,size=32){
  const known=['warm_home','not_alone','milk_frog','milk_egg','milk_dog','milk_capy','milk_mouse','soy_milk','master_of_milk'];
  const value=String(key??'');
  const file=known.includes(value)?value:'warm_home';
  return `<img class="achievement-icon-img" src="/static/milk/achievements/${esc(file)}.png?v=medal2" width="${size}" height="${size}" alt="">`;
}

let achievementAudioCtx=null;
function playAchievementFanfare(){
  try{
    if(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    const Ctx=window.AudioContext||window.webkitAudioContext;
    if(!Ctx)return;
    if(!achievementAudioCtx)achievementAudioCtx=new Ctx();
    if(achievementAudioCtx.state==='suspended')achievementAudioCtx.resume().catch(()=>{});
    const ctx=achievementAudioCtx,now=ctx.currentTime+0.03;
    // Zelda-inspired ascending chromatic buildup + bright major resolution chime.
    const lead=[
      {f:392.00,t:0.00,d:0.14,v:0.16}, // G4
      {f:415.30,t:0.13,d:0.14,v:0.17}, // G#4
      {f:440.00,t:0.26,d:0.14,v:0.18}, // A4
      {f:466.16,t:0.39,d:0.15,v:0.19}, // A#4
      {f:523.25,t:0.54,d:0.78,v:0.22}, // C5 (resolve)
      {f:659.25,t:0.56,d:0.74,v:0.16}, // E5
      {f:783.99,t:0.58,d:0.72,v:0.14}, // G5
      {f:1046.5,t:0.61,d:0.82,v:0.10}  // C6 shimmer
    ];
    for(const n of lead){
      const osc=ctx.createOscillator(),over=ctx.createOscillator(),gain=ctx.createGain();
      osc.type='triangle';over.type='sine';
      osc.frequency.setValueAtTime(n.f,now+n.t);
      over.frequency.setValueAtTime(n.f*2,now+n.t);
      const overGain=ctx.createGain();
      overGain.gain.setValueAtTime(0.22,now+n.t);
      gain.gain.setValueAtTime(0.0001,now+n.t);
      gain.gain.exponentialRampToValueAtTime(n.v,now+n.t+0.025);
      gain.gain.exponentialRampToValueAtTime(0.0001,now+n.t+n.d);
      osc.connect(gain);over.connect(overGain);overGain.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now+n.t);over.start(now+n.t);
      osc.stop(now+n.t+n.d+0.04);over.stop(now+n.t+n.d+0.04);
    }
  }catch{}
}

const achievementQueue=[];
let achievementShowing=false;
let knownUnlockedKeys=null;
function showNextAchievementBanner(){
  if(achievementShowing||!achievementQueue.length)return;
  achievementShowing=true;
  const item=achievementQueue.shift();
  let banner=document.getElementById('achievement-unlock-banner');
  if(!banner){
    banner=document.createElement('div');
    banner.id='achievement-unlock-banner';
    banner.className='achievement-banner';
    banner.setAttribute('role','status');
    banner.setAttribute('aria-live','polite');
    document.body.appendChild(banner);
  }
  banner.innerHTML=`<div class="achievement-banner-frame">
    <div class="achievement-banner-medal">${achievementIcon(item.key,38)}</div>
    <div class="achievement-banner-text">
      <span class="achievement-banner-kicker">ACHIEVEMENT UNLOCKED · 获得成就</span>
      <strong class="achievement-banner-title">${esc(item.title)}</strong>
      ${item.desc?`<small class="achievement-banner-desc">${esc(item.desc)}</small>`:''}
    </div>
  </div>`;
  banner.classList.remove('show');
  void banner.offsetWidth;
  banner.classList.add('show');
  playAchievementFanfare();
  setTimeout(()=>{
    banner.classList.remove('show');
    setTimeout(()=>{
      achievementShowing=false;
      showNextAchievementBanner();
    },420);
  },4600);
}

function checkAchievements(identity,allowNotify){
  const items=Array.isArray(identity?.achievement_items)?identity.achievement_items:null;
  if(!items)return;
  const unlocked=items.filter(item=>item.unlocked);
  const currentKeys=new Set(unlocked.map(item=>item.key));
  const storageKey=`soulband-seen-achievements:${identity?.edition||'default'}:${identity?.member_id||'m1'}`;
  if(knownUnlockedKeys===null){
    let saved=[];
    try{saved=JSON.parse(localStorage.getItem(storageKey)||'[]');}catch{saved=[];}
    knownUnlockedKeys=new Set([...saved,...currentKeys]);
    try{localStorage.setItem(storageKey,JSON.stringify([...knownUnlockedKeys]));}catch{}
    return;
  }
  const fresh=unlocked.filter(item=>!knownUnlockedKeys.has(item.key));
  for(const item of fresh)knownUnlockedKeys.add(item.key);
  if(fresh.length){
    try{localStorage.setItem(storageKey,JSON.stringify([...knownUnlockedKeys]));}catch{}
    if(allowNotify){
      achievementQueue.push(...fresh);
      showNextAchievementBanner();
    }
  }
}

function achievementPanel(identity){
  const items=Array.isArray(identity?.achievement_items)?identity.achievement_items:null;
  if(!items){
    return identity?.achievements?.includes('warm_home')?`<div class="home-award">${icon('home',18)}<strong>温暖的家</strong><small>已注册账户并创建寝室</small></div>`:'';
  }
  if(!items.length)return '';
  const equippedKey=identity?.equipped_title?.key||null;
  const unlockedCount=items.filter(item=>item.unlocked).length;
  return `<div class="achievement-panel" aria-label="成就与称号">
    <div class="achievement-head">
      <div class="achievement-head-title"><strong>成就与称号</strong><span class="achievement-count">${unlockedCount} / ${items.length}</span></div>
    </div>
    <div class="achievement-list">${items.map(item=>{
      const unlocked=Boolean(item.unlocked);
      const equipped=unlocked&&Boolean(item.equipped||equippedKey===item.key);
      const classes=['achievement-card',unlocked?'unlocked':'locked',equipped?'equipped':'',item.key==='warm_home'?'home-award':''].filter(Boolean).join(' ');
      return `<div class="${classes}" data-achievement-key="${esc(item.key)}">
        <div class="achievement-card-top">
          <div class="achievement-medal" aria-hidden="true">${achievementIcon(item.key,32)}</div>
          <div class="achievement-info">
            <strong>${esc(item.title)}</strong>
            <small>${esc(item.desc)}</small>
          </div>
        </div>
        <div class="achievement-card-foot">
          <span class="achievement-state ${equipped?'is-equipped':unlocked?'is-unlocked':'is-locked'}">${equipped?'✦ 佩戴中':unlocked?'已解锁':'未解锁'}</span>
          ${unlocked?button(equipped?'已装备 / 卸下':'装备称号','equip-title',equipped?'small secondary':'small','',`data-key="${esc(item.key)}"`):'<span class="achievement-lock">待解锁</span>'}
        </div>
      </div>`;
    }).join('')}</div>
  </div>`;
}

function partnerProgress(character){
  const xp=Number(character?.xp)||0;
  const level=Number(character?.level)||0;
  const maxLevel=Number(character?.max_level)||0;
  const next=character?.next_level;
  const maxed=(maxLevel>0&&level>=maxLevel)||next===null||next===undefined;
  if(maxed)return {maxed:true,value:1,max:1,label:'已满级',detail:`累计 ${xp} 经验`};
  const nextValue=Math.max(1,Number(next)||1);
  const start=Number.isFinite(Number(character?.level_start))?Number(character.level_start):0;
  const max=Math.max(1,nextValue-start);
  const value=Math.max(0,Math.min(max,xp-start));
  return {maxed:false,value,max,label:`再得 ${Math.max(0,nextValue-xp)} 经验升级`,detail:`累计 ${xp} 经验`};
}

function partnerCard(c,frogMaxed,activeKey,desktop){
  const key=String(c?.key||'');
  const name=String(c?.name||key||'伙伴');
  const unlocked=Boolean(c?.unlocked);
  const active=unlocked&&(Boolean(c?.active)||key===activeKey);
  const level=Number(c?.level)||0;
  const progress=partnerProgress(c);
  const classes=['partner-card',unlocked?'unlocked':'locked',active?'active':''].filter(Boolean).join(' ');
  let action='';
  if(unlocked){
    const attrs=`data-key="${esc(key)}"`;
    if(desktop){
      const placed=desktop.has(key);
      const lock=placed&&desktop.size===1?'disabled data-fixed-disabled="true"':'';
      action=active?'<span class="partner-state is-active">当前主伙伴</span>':
        button('设为主伙伴','character-select','small','',attrs);
      action+=button(placed?'已在桌面':'放上桌面','desktop-toggle','small partner-toggle','',
        `${attrs} aria-pressed="${placed}" ${lock}`);
    }else{
      action=active?'':button('切换出战','character-select','small','',attrs);
    }
  }else if(frogMaxed){
    action=button('解锁伙伴','character-unlock','small','',`data-key="${esc(key)}"`);
  }else{
    action='<span class="partner-lock">奶蛙满级后开放</span>';
  }
  return `<article class="${classes}" data-character-key="${esc(key)}">
    <div class="partner-top">
      <div class="partner-medal" aria-hidden="true">${achievementIcon(key,36)}</div>
      <div class="partner-info">
        <div class="partner-name-row"><strong>${esc(name)}</strong>${active?'<span class="partner-active-badge">✦ 出战中</span>':''}</div>
        <small class="partner-tag">${esc(c?.persona_tag||'奶家伙伴')}</small>
      </div>
    </div>
    <div class="partner-growth">
      <div class="partner-growth-head"><span class="partner-level">Lv.${level}</span><small>${progress.detail}</small></div>
      <progress class="partner-xp" aria-label="${esc(name)}经验进度" value="${progress.value}" max="${progress.max}"></progress>
      <small class="partner-xp-note">${progress.label}</small>
    </div>
    <div class="partner-foot">
      ${desktop&&unlocked?'':`<span class="partner-state ${active?'is-active':unlocked?'is-unlocked':'is-locked'}">${active?'出战中':unlocked?'已解锁':'未解锁'}</span>`}
      ${action}
    </div>
  </article>`;
}

function partnerChallengeCard(c,challenge){
  const key=String(c?.key||'soy_milk');
  const name=String(c?.name||'豆奶');
  const cleared=Boolean(challenge?.cleared);
  const opponents=Array.isArray(challenge?.opponents)&&challenge.opponents.length
    ?challenge.opponents.slice(0,3):['GPT 龙娘','Claude','DeepSeek'];
  return `<article class="partner-challenge" data-character-key="${esc(key)}">
    <div class="partner-challenge-medal" aria-hidden="true">${achievementIcon(key,40)}<span class="partner-challenge-lock">${icon('lock',11)}</span></div>
    <div class="partner-challenge-text">
      <span class="partner-challenge-kicker">隐藏伙伴${cleared?' · 已通关':''}</span>
      <strong>${esc(name)}</strong>
      <p>${esc(c?.persona_tag||'酷酷的小豆奶，等你赢回来。')}</p>
      <small>${cleared?'三回合全胜的记录已经到手。':`依次迎战 ${opponents.map(esc).join(' · ')}，三关全胜即可解锁。`}</small>
    </div>
    <div class="partner-challenge-action">
      ${button(`${cleared?'再战隐藏挑战':'挑战隐藏伙伴'} · ${name}`,'boss-challenge','boss-challenge-btn','spark',`data-key="${esc(key)}"`)}
    </div>
  </article>`;
}

document.addEventListener('click',event=>{
  const toggle=event.target.closest('.partner-panel [data-action="desktop-toggle"]');
  if(!toggle||toggle.disabled||ui.busy)return;
  const key=toggle.dataset.key;
  return act(()=>api('/growth/desktop/toggle','POST',{key}));
});

function characterPanel(identity){
  const growth=identity?.growth;
  const characters=Array.isArray(growth?.characters)?growth.characters.filter(c=>c&&c.key):null;
  if(!characters||!characters.length)return '';
  const challenge=growth?.boss_challenge||null;
  const activeKey=growth?.active_character||characters.find(c=>c?.active)?.key||'milk_frog';
  const frog=characters.find(c=>c.key==='milk_frog');
  const frogMaxed=frog
    ?Number(frog.max_level)>0&&Number(frog.level)>=Number(frog.max_level)
    :Number(growth?.max_level)>0&&Number(growth?.level)>=Number(growth?.max_level);
  const unlockedCount=characters.filter(c=>c.unlocked).length;
  const desktop=growth.multi_pet_unlocked?new Set(growth.desktop_characters||[activeKey]):null;
  const hidden=c=>c.key==='soy_milk'||c.hidden;
  const cards=characters.filter(c=>!hidden(c)).map(c=>partnerCard(c,frogMaxed,activeKey,desktop)).join('');
  const hiddenCards=characters.filter(hidden).map(c=>{
    if(c.unlocked)return partnerCard(c,frogMaxed,activeKey,desktop);
    if(challenge?.available)return partnerChallengeCard(c,challenge);
    return '';
  }).join('');
  if(!cards&&!hiddenCards)return '';
  return `<section class="partner-panel" aria-label="奶家伙伴">
    <div class="partner-head">
      <div class="partner-head-title"><strong>奶家伙伴</strong><span class="partner-count">已解锁 ${unlockedCount} / ${characters.length}</span>
        ${desktop?`<span class="partner-desktop-count">多宠同屏 · ${desktop.size} 只在桌面</span>`:''}</div>
    </div>
    <div class="partner-list">${cards}${hiddenCards}</div>
  </section>`;
}

const BOSS_ROUNDS=[
  {opponent:'GPT 龙娘',hp:72,attacks:[16,20],attackNames:['龙息喷吐','尾翼横扫'],moves:[
    {name:'奶泡连环弹',desc:'正面硬刚，打乱龙娘的节奏。',damage:24},
    {name:'豆香护盾',desc:'稳住防守，边挡边说理。',damage:16,shield:12},
    {name:'回甘小憩',desc:'偷偷喝口豆奶，再回一句。',damage:12,heal:10}
  ]},
  {opponent:'Claude',hp:84,attacks:[18,22],attackNames:['长文说教','礼貌反问'],moves:[
    {name:'逻辑拆解',desc:'抓住重点，一句顶三段。',damage:28},
    {name:'温柔护犊',desc:'先护住自己，再慢慢讲道理。',damage:18,shield:14},
    {name:'冷静复盘',desc:'整理思路，顺手补一口元气。',damage:14,heal:12}
  ]},
  {opponent:'DeepSeek',hp:96,attacks:[20,24],attackNames:['深度追问','连环推演'],moves:[
    {name:'机灵毒舌',desc:'精准吐槽，打出漂亮反击。',damage:32},
    {name:'护短屏障',desc:'把在意的人护在身后，稳住阵线。',damage:20,shield:16},
    {name:'奶茶补给',desc:'补一口甜，继续机灵应战。',damage:14,heal:12}
  ]}
];
let bossState=null;

function bossRounds(){
  const challenge=ui.state?.identity?.growth?.boss_challenge;
  const names=Array.isArray(challenge?.opponents)
    ?challenge.opponents.filter(name=>typeof name==='string'&&name.trim()):[];
  return BOSS_ROUNDS.map((round,index)=>({...round,opponent:names[index]?.trim()||round.opponent}));
}

function startBossState(log){
  const rounds=bossRounds();
  return {rounds,round:0,hp:100,maxHp:100,enemyHp:rounds[0].hp,enemyMaxHp:rounds[0].hp,
    turn:0,log:[log||`挑战开始！豆奶要依次迎战 ${rounds.map(r=>r.opponent).join('、')}。`],
    phase:'fight',finishing:false,cleared:[],completed:false};
}

function openBossBattle(){
  bossState=startBossState();
  renderBossModal();
}

function bossRetry(){
  if(!bossState)return;
  const rounds=bossState.rounds||bossRounds();
  bossState=startBossState('重新挑战！调整好护盾和回复的节奏，这次一定行。');
  bossState.rounds=rounds;
  renderBossModal();
}

function bossMove(index){
  if(!bossState||bossState.phase!=='fight'||bossState.finishing)return;
  const round=bossState.rounds[bossState.round];
  const move=round?.moves?.[index];
  if(!move)return;
  const add=line=>bossState.log.push(line);
  const effects=[];
  if(move.heal){
    const before=bossState.hp;
    bossState.hp=Math.min(bossState.maxHp,bossState.hp+move.heal);
    if(bossState.hp>before)effects.push(`回复 ${bossState.hp-before} 点血量`);
  }
  const damage=Number(move.damage)||0;
  bossState.enemyHp=Math.max(0,bossState.enemyHp-damage);
  add(`豆奶使出「${move.name}」，造成 ${damage} 点伤害${effects.length?'，'+effects.join('、'):''}。`);
  if(bossState.enemyHp<=0){
    bossState.cleared[bossState.round]=true;
    add(`${round.opponent} 被说服啦，这一关通过！`);
    if(bossState.round>=bossState.rounds.length-1){
      bossState.phase='won';
      add('三关全胜！豆奶成功守住了奶家。');
      renderBossModal();
      finishBossBattle();
      return;
    }
    bossState.round+=1;
    const nextRound=bossState.rounds[bossState.round];
    const before=bossState.hp;
    bossState.hp=Math.min(bossState.maxHp,bossState.hp+12);
    bossState.enemyHp=nextRound.hp;
    bossState.enemyMaxHp=nextRound.hp;
    bossState.turn=0;
    add(`过关喘息，豆奶回复了 ${bossState.hp-before} 点血量。`);
    add(`下一关：${nextRound.opponent} 登场。`);
    renderBossModal();
    return;
  }
  const shield=Number(move.shield)||0;
  const attackIndex=bossState.turn%round.attacks.length;
  const attack=round.attacks[attackIndex];
  const attackName=round.attackNames?.[attackIndex]||'反击';
  const taken=Math.max(0,attack-shield);
  bossState.hp=Math.max(0,bossState.hp-taken);
  add(`${round.opponent} 使出「${attackName}」${shield?`（护盾挡下 ${attack-taken} 点）`:''}，豆奶受到 ${taken} 点伤害。`);
  bossState.turn+=1;
  if(bossState.hp<=0){
    bossState.phase='lost';
    add('豆奶累瘫了……没关系，重新调整策略再来一次！');
  }
  renderBossModal();
}

async function finishBossBattle(){
  if(!bossState||bossState.phase!=='won'||bossState.finishing||bossState.completed)return;
  bossState.finishing=true;
  renderBossModal();
  let ok=false;
  await act(async()=>{
    const result=await api('/growth/boss/complete','POST',{});
    ok=true;
    bossState.completed=true;
    const modal=document.getElementById('modal');
    if(modal?.open)modal.close();
    return result;
  },'三关全胜！隐藏伙伴豆奶已解锁。');
  if(ok){
    bossState=null;
  }else if(bossState){
    bossState.finishing=false;
    renderBossModal();
  }
}

function bossMarkup(){
  const s=bossState;
  const round=s.rounds[s.round]||s.rounds[s.rounds.length-1];
  const playerPct=Math.round((s.hp/Math.max(1,s.maxHp))*100);
  const enemyPct=Math.round((s.enemyHp/Math.max(1,s.enemyMaxHp))*100);
  const steps=s.rounds.map((r,i)=>{
    const cleared=Boolean(s.cleared[i])||i<s.round||s.phase==='won';
    const current=i===s.round&&!cleared;
    return `<div class="boss-step ${cleared?'cleared':''} ${current?'current':''}">
      <span class="boss-step-dot">${cleared?icon('check',12):i+1}</span>
      <strong>${esc(r.opponent)}</strong>
    </div>`;
  }).join('');
  const attackIndex=s.turn%round.attacks.length;
  const intent=s.phase==='fight'
    ?`下一招：${round.attackNames?.[attackIndex]||'反击'} · ${round.attacks[attackIndex]} 点伤害`
    :s.phase==='lost'?'豆奶暂时落败':'已被说服';
  const log=s.log.slice(-4).map(line=>`<p>${esc(line)}</p>`).join('');
  let body='';
  if(s.phase==='fight'){
    body=`<div class="boss-moves" role="group" aria-label="选择招式">
      ${round.moves.map((m,i)=>`<button type="button" class="boss-move" data-action="boss-move" data-move="${i}" ${s.finishing?'disabled':''}>
        <span class="boss-move-head"><strong>${esc(m.name)}</strong><span class="boss-move-chips">${m.damage?`<i>伤害 ${m.damage}</i>`:''}${m.shield?`<i>护盾 ${m.shield}</i>`:''}${m.heal?`<i>回复 ${m.heal}</i>`:''}</span></span>
        <small>${esc(m.desc)}</small>
      </button>`).join('')}
    </div>`;
  }else if(s.phase==='lost'){
    body=`<div class="boss-result is-lost" role="status">
      <strong>这局输啦，不过豆奶不服气！</strong>
      <p>连输也没关系，重新调整护盾和回复的节奏，再挑战一次就行。</p>
      <button type="button" class="btn" data-action="boss-retry">再来一次</button>
    </div>`;
  }else if(s.phase==='won'){
    body=`<div class="boss-result is-won" role="status">
      <strong>${s.finishing?'正在结算挑战奖励…':'三关全胜！'}</strong>
      <p>${s.finishing?'豆奶正在把胜利带回奶家伙伴名册。':'豆奶守住了奶家，隐藏伙伴即将正式解锁。'}</p>
      ${s.finishing?'<span class="boss-settle"><i class="spinner"></i>同步中</span>':`<button type="button" class="btn" data-action="boss-complete">完成挑战</button>`}
    </div>`;
  }
  return `<div class="boss-modal">
    <div class="modal-header boss-head">
      <div><span class="boss-kicker">隐藏伙伴挑战</span><h2>豆奶的奶家守卫战</h2></div>
      <button class="close" type="button" data-action="close-modal" aria-label="关闭">×</button>
    </div>
    <div class="boss-steps" aria-label="挑战进度">${steps}</div>
    <div class="boss-arena">
      <div class="boss-fighter is-player">
        <div class="boss-fighter-medal" aria-hidden="true">${achievementIcon('soy_milk',42)}</div>
        <div class="boss-fighter-info"><strong>豆奶</strong><small>你的出战搭档</small></div>
        <div class="boss-hp" aria-label="豆奶血量"><span>HP ${s.hp} / ${s.maxHp}</span><b>${playerPct}%</b></div>
        <div class="boss-hp-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${s.maxHp}" aria-valuenow="${s.hp}" aria-label="豆奶血量"><span style="width:${playerPct}%"></span></div>
      </div>
      <div class="boss-vs" aria-hidden="true">VS</div>
      <div class="boss-fighter is-enemy">
        <div class="boss-fighter-medal enemy-medal" aria-hidden="true">${icon('spark',22)}</div>
        <div class="boss-fighter-info"><strong>${esc(round.opponent)}</strong><small>${esc(intent)}</small></div>
        <div class="boss-hp" aria-label="对手血量"><span>HP ${s.enemyHp} / ${s.enemyMaxHp}</span><b>${enemyPct}%</b></div>
        <div class="boss-hp-bar is-enemy" role="progressbar" aria-valuemin="0" aria-valuemax="${s.enemyMaxHp}" aria-valuenow="${s.enemyHp}" aria-label="对手血量"><span style="width:${enemyPct}%"></span></div>
      </div>
    </div>
    <div class="boss-log" role="status" aria-live="polite">${log}</div>
    ${body}
  </div>`;
}

function renderBossModal(){
  if(!bossState)return;
  const modal=document.getElementById('modal');
  if(!modal)return;
  modal.innerHTML=bossMarkup();
  if(!modal.open){try{modal.showModal();}catch{}}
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
      <div class="profile-heading">${avatar(me())}<h2>个人资料</h2>${titleBadge(me())}</div>
      ${ui.tour==='settings'&&ui.lesson>=0?practicePanel():nicknameForm()}
      ${host?'':button('退出当前设备登录','logout','secondary small')}${localAccountControls()}
      ${characterPanel(s.identity)}
      ${achievementPanel(s.identity)}</section>${notificationPanel()}`,
    sensors:()=>`<section class="panel"><div class="panel-title">参与状态判断的设备</div>
      <p class="panel-sub">只使用勾选设备的状态。没有数据时显示未知。</p>${participationForm()}</section>`+
      sensingPanel()+`<section class="panel milk-people"><div class="panel-title">成员设备 ${hostSensingButton()}</div>${s.members.map(memberCard).join('')}</section>`,
    connection:()=>connectionPage(true,memberSettings(s)),
    models:()=>'<div class="settings-caption">模型与存储</div>'+modelPanel(),
    advanced:()=>`<div class="settings-grid">
      <section class="panel"><div class="panel-title">寝室时间</div>
        ${s.clock.mode==='real'?'<p>使用北京时间，值日和提醒会按实际时间运行。</p>':
        `<p>正在使用模拟时间，值日和提醒可能与实际时间不符。</p>${host?button('恢复北京时间','use-clock'):'请联系房主切换。'}`}
        ${s.identity.edition==='developer'?`<details id="clock-tools"><summary>模拟日期与时间</summary>${clockPanel()}</details>`:''}
      </section>
      ${s.identity.edition==='developer'?`<section class="panel"><div class="panel-title">本机身份</div>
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

const MANUAL_PET_ASSETS={
  milk_frog:{name:'奶蛙',art:'/static/milk/reading.svg',cover:'/static/milk/brand.svg',alt:'奶蛙在荷叶上看书'},
  milk_egg:{name:'奶蛋',art:'/static/milk/reading_milk_egg.png',cover:'/static/milk/avatars/milk_egg.jpg',alt:'奶蛋在看修炼手册'},
  milk_dog:{name:'奶狗',art:'/static/milk/reading_milk_dog.png',cover:'/static/milk/avatars/milk_dog.jpg',alt:'奶狗在看修炼手册'},
  milk_capy:{name:'奶豚',art:'/static/milk/reading_milk_capy.png',cover:'/static/milk/avatars/milk_capy.jpg',alt:'奶豚在看修炼手册'},
  milk_mouse:{name:'奶鼠',art:'/static/milk/reading_milk_mouse.png',cover:'/static/milk/avatars/milk_mouse.jpg',alt:'奶鼠在看修炼手册'},
  soy_milk:{name:'豆奶',art:'/static/milk/reading_soy_milk.png',cover:'/static/milk/avatars/soy_milk.jpg',alt:'豆奶在看修炼手册'}
};

function activeManualPet(growth){
  const chars=Array.isArray(growth?.characters)?growth.characters:[];
  const activeKey=growth?.active_character||'milk_frog';
  const cur=chars.find(c=>c.key===activeKey)||chars.find(c=>c.active)||null;
  const key=cur?.key||activeKey;
  const asset=MANUAL_PET_ASSETS[key]||MANUAL_PET_ASSETS.milk_frog;
  const name=cur?.name||asset.name;
  const level=cur?.level??growth?.level??1;
  const xp=cur?.xp??growth?.xp??0;
  const level_start=cur?.level_start??growth?.level_start??0;
  const next_level=cur!==null?cur.next_level:growth?.next_level;
  return {key,name,title:`${name}修炼手册`,art:asset.art,cover:asset.cover,alt:asset.alt,level,xp,level_start,next_level};
}

function growthSummary(growth){
  if(!growth)return '';
  const pet=activeManualPet(growth);
  const {level,xp,level_start:start,next_level:next}=pet;
  const remaining=next===null||next===undefined?'已满级':`再得 ${Math.max(0,next-xp)} 经验升级`;
  return `<section class="frog-growth" aria-label="${esc(pet.name)}成长">
    <div><strong>${esc(pet.name)} Lv.${level}</strong><small>累计 ${xp} 经验</small></div>
    <progress aria-label="本级经验" value="${next===null||next===undefined?1:Math.max(0,xp-start)}" max="${next===null||next===undefined?1:Math.max(1,next-start)}"></progress>
    <small role="status">${remaining}</small>
  </section>`;
}

// Rasterize the SVG noise once while idle, outside the click-to-open path.
function warmManual(){
  const pet=activeManualPet(ui.state?.identity?.growth);
  const art=new Image();
  art.src=pet.art;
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
  const pet=activeManualPet(growth);
  const book=`<span class="guide-book"><img src="${esc(pet.cover)}" alt=""></span>`;
  const key='milk-gift:'+(ui.state.identity.companion?.room||ui.state.room_id)+':'+ui.member;
  if(ui.giftKey!==key){
    if(!ui.giftKey)(window.requestIdleCallback||window.setTimeout)(warmManual);
    ui.giftKey=key;
    ui.gift=ui.state.identity.guided&&!steps.length&&!localStorage.getItem(key)?'hello':null;
  }
  if(ui.gift)return giftScene(book);
  if(ui.tour)return practiceNote();
  if(!ui.bookOpen)return `<button class="guide-launch ${pending?'new':''}" data-action="starter-open" aria-label="${esc(pet.title)}">${book}</button>`;
  return `<div class="manual-layer" role="dialog" aria-modal="true" aria-labelledby="manual-title">
    <div class="manual-spread">
      <section class="manual-sheet manual-life">
        <h2 id="manual-title">${esc(pet.title)}</h2>
        <img src="${esc(pet.art)}" alt="${esc(pet.alt)}">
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
    settings:`<fieldset class="frog-avatars"><legend>我的头像</legend>${[['initial','昵称缩写'],['big','大奶蛙'],['little','小奶蛙'],['milk_egg','奶蛋'],['milk_dog','奶狗'],['milk_capy','奶豚'],['milk_mouse','奶鼠'],['soy_milk','豆奶']].map(([id,label])=>`<label><input type="radio" name="trialAvatar" value="${id}">${avatar({...me(),avatar:id})}${label}</label>`).join('')}</fieldset>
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


function ensureSoundCtx(){
  const Ctx=window.AudioContext||window.webkitAudioContext;
  if(!Ctx)return null;
  if(!achievementAudioCtx)achievementAudioCtx=new Ctx();
  if(achievementAudioCtx.state==='suspended')achievementAudioCtx.resume().catch(()=>{});
  return achievementAudioCtx;
}

function playBookOpenSound(){
  try{
    if(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    const ctx=ensureSoundCtx();
    if(!ctx)return;
    const now=ctx.currentTime+0.01;
    // Crisp paper page-turn rustle (bandpass-filtered noise sweep)
    const dur=0.26,len=Math.floor(ctx.sampleRate*dur);
    const buf=ctx.createBuffer(1,len,ctx.sampleRate);
    const data=buf.getChannelData(0);
    let last=0;
    for(let i=0;i<len;i++){
      const w=Math.random()*2-1;
      last=(last+0.08*w)/1.08;
      data[i]=last*2.6;
    }
    const noise=ctx.createBufferSource();
    noise.buffer=buf;
    const bp=ctx.createBiquadFilter();
    bp.type='bandpass';bp.Q.setValueAtTime(1.4,now);
    bp.frequency.setValueAtTime(950,now);
    bp.frequency.exponentialRampToValueAtTime(2600,now+0.11);
    bp.frequency.exponentialRampToValueAtTime(1150,now+dur);
    const ng=ctx.createGain();
    ng.gain.setValueAtTime(0.0001,now);
    ng.gain.exponentialRampToValueAtTime(0.24,now+0.045);
    ng.gain.exponentialRampToValueAtTime(0.09,now+0.15);
    ng.gain.exponentialRampToValueAtTime(0.0001,now+dur);
    noise.connect(bp);bp.connect(ng);ng.connect(ctx.destination);
    noise.start(now);noise.stop(now+dur+0.02);
    // Soft hardcover spine settle thump
    const thump=ctx.createOscillator(),tg=ctx.createGain();
    thump.type='sine';
    thump.frequency.setValueAtTime(165,now);
    thump.frequency.exponentialRampToValueAtTime(72,now+0.085);
    tg.gain.setValueAtTime(0.0001,now);
    tg.gain.exponentialRampToValueAtTime(0.11,now+0.012);
    tg.gain.exponentialRampToValueAtTime(0.0001,now+0.09);
    thump.connect(tg);tg.connect(ctx.destination);
    thump.start(now);thump.stop(now+0.1);
  }catch{}
}

function playGiftAnimationSound(offer){
  try{
    if(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    const ctx=ensureSoundCtx();
    if(!ctx)return;
    const now=ctx.currentTime+0.02;
    const tone=(freq,start,dur,vol,type='triangle',endFreq=null)=>{
      const osc=ctx.createOscillator(),g=ctx.createGain();
      osc.type=type;
      osc.frequency.setValueAtTime(freq,now+start);
      if(endFreq)osc.frequency.exponentialRampToValueAtTime(endFreq,now+start+dur);
      g.gain.setValueAtTime(0.0001,now+start);
      g.gain.exponentialRampToValueAtTime(vol,now+start+0.02);
      g.gain.exponentialRampToValueAtTime(0.0001,now+start+dur);
      osc.connect(g);g.connect(ctx.destination);
      osc.start(now+start);osc.stop(now+start+dur+0.03);
    };
    if(offer){
      // 1) Paw dips into pocket (soft playful pop)
      tone(290,0.06,0.14,0.12,'sine',440);
      // 2) Pulling glowing manual out (0.78s sparkle arpeggio)
      tone(523.25,0.78,0.22,0.13,'triangle');
      tone(659.25,0.90,0.22,0.14,'triangle');
      tone(783.99,1.02,0.24,0.15,'triangle');
      tone(1046.5,1.15,0.34,0.14,'sine');
      // 3) Book floats to landing spot (1.43s glide + warm landing chime)
      tone(440,1.43,0.35,0.08,'sine',740);
      tone(659.25,2.35,0.48,0.15,'triangle');
      tone(987.77,2.42,0.52,0.12,'sine');
    }else{
      // Dock into bottom-right corner (light upbeat glide + crisp settle ding)
      tone(523.25,0.02,0.24,0.11,'sine',783.99);
      tone(783.99,0.56,0.32,0.15,'triangle');
      tone(1046.5,0.62,0.36,0.12,'sine');
    }
  }catch{}
}

// Keep the same actor across layouts. Measure the two poses before painting either.
function presentManual(){
  const actor=document.querySelector('.gift-actor');
  const speech=actor.nextElementSibling;
  const start=actor.getBoundingClientRect();
  const offer=ui.gift==='hello';
  ui.gift=offer?'offer':'dock';
  updateGuide();
  playGiftAnimationSound(offer);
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
window.milkTheme.checkAchievements=checkAchievements;
window.milkTheme.playBookOpen=playBookOpenSound;
window.milkTheme.openBossBattle=openBossBattle;
window.milkTheme.bossMove=bossMove;
window.milkTheme.bossRetry=bossRetry;
window.milkTheme.bossComplete=finishBossBattle;
window.milkTheme.previewAchievement=function(key){
  const items=ui.state?.identity?.achievement_items||[];
  const item=items.find(i=>i.key===key)||{key:key||'warm_home',title:'温暖的家',desc:'已注册账户并创建寝室'};
  achievementQueue.push(item);
  showNextAchievementBanner();
};
