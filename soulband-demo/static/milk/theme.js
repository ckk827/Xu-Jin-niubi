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
      return `<div class="home-person">${avatar(m)}<div><b>${esc(m.name)}${titleBadge(m)}</b></div></div>`;
    }).join('');
    const agreement=`<div class="home-line">${art(quiet?'quiet':'agreement')}<div><b>${quiet?'安静时间 · '+esc(quiet.start)+' — '+esc(quiet.end):esc(proposal?.title||'一起定下寝室公约')}</b><small>${proposal?proposal.approvals.length+' / '+members.length+' 已确认':'从大家的诉求开始'}</small></div>${button(review?'去确认':proposal?'查看':'去共建','to-agreement','small')}</div>`;
    const ledger=bill?`<div class="home-line">${art('expenses')}<div><b>${esc(bill.title)}　¥${(bill.total_cents/100).toFixed(2)}</b><small>${bill.shares.length} 人分摊${share?' · 我的份额 ¥'+(share.cents/100).toFixed(2):''}</small></div>${link('明细','home-bill')}</div>`:'<p class="fineprint">暂无待结清账单</p>';
    const roomName=ui.state.room_name||'我们的寝室';
    const inCloudRoom=String(ui.state.room_id||'').startsWith('rm_');
    const selfMember=(ui.state.members||[]).find(m=>m.id===ui.member);
    const canRenameRoom=ui.state.identity?.local_demo&&(inCloudRoom?!!selfMember?.is_owner:true);
    return `<div class="home-head"><div class="room-heading"><h1>${esc(roomName)}</h1>${canRenameRoom?`<button type="button" class="room-rename-btn" data-action="room-rename" aria-label="修改寝室名称" title="修改寝室名称">${icon('edit',13)}<span>改名</span></button>`:''}</div><small>周${'日一二三四五六'[date.getDay()]}　·　${date.getMonth()+1} 月 ${date.getDate()} 日</small></div>
      <section class="room-banner"><svg viewBox="0 0 620 220" aria-hidden="true"><circle cx="408" cy="134" r="108" fill="#427b60"/><circle cx="408" cy="134" r="91" fill="#649875"/><path fill="#37745d" d="M0 220Q120 112 278 161T620 91V220"/><path fill="#609175" d="M141 220Q234 151 364 188T620 145V220"/><path fill="#83aa77" d="M213 220Q362 174 620 212V220"/><g fill="#ffe590"><path id="star" d="M0 -10Q1 0 9 0Q1 1 0 10Q-1 1 -9 0Q-1 -1 0 -10" transform="translate(277 65)"/><use href="#star" x="261" y="18"/><use href="#star" x="-45" y="56"/><circle cx="566" cy="36" r="3"/><circle cx="309" cy="107" r="3"/></g><g fill="#bdd3ab"><path d="M557 220q-44-45-22-45t22 45q3-69 28-62t-28 62"/><path d="M244 220q-49-31-31-36t31 36q3-54 18-43t-18 43"/></g></svg><img class="frog" alt="奶蛙" src="/static/milk/frog.png">
        <h2>${greeting}，${esc(me().name)}。</h2>
        <p>${hint}${review?'有一份草案等你看。':''}</p>
        <form id="home-talk"><input id="home-draft" autocomplete="off" aria-label="和奶蛙聊聊" maxlength="1000" placeholder="问问奶蛙，或者说说今天的事…" value="${esc(ui.homeDraft||'')}"><button>和${esc(activeManualPet(ui.state.identity?.growth)?.name||'奶蛙')}聊聊 ↗</button></form>
      </section>
      <div class="milk-grid home-grid">
        <div class="milk-stack">
          ${card('今日待办 <small>'+done+' / '+tasks.length+' 完成</small>',tasks.length?taskLines(false,tasks):'<p class="fineprint">今天没有待办</p>',link('共同生活 →','to-affairs'))}
          ${card('寝室动态',events(2),'<button class="text-button" data-action="settings-section" data-section="activity">全部动态</button>')}
        </div>
        <div class="milk-stack">
          ${card(review?'等你确认':pending?'等待室友确认':proposal?'已生效的公约':'寝室公约',agreement)}
          ${card('寝室成员','<div class="home-people">'+people+'</div>')}
          ${card('公共账本',ledger,link('全部账单','home-ledger'))}
        </div>
      </div>`;
  }
  return {starter,overview,agreementBody,task,account,settings,welcome,reviewPanel,clauseSource,alarmPanel};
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
    <h1>欢迎来到宿伴</h1><p>${id.guided?esc(me().name)+'，我们来安个家吧！可以创建自己的寝室，或直接加入室友的寝室。':'和室友一起定公约、排值日、记账，桌面上还有奶蛙陪你。'}</p></section>
    <div class="welcome-options">
    <section class="panel"><h2>创建寝室</h2><p>在这台电脑建立你的个人与寝室空间（支持离线本地使用，后续随时可开启云端房间号或局域网联机）。</p>
      ${button('创建我的寝室','connection-create')}</section>
    <section class="panel"><h2>加入已有寝室</h2><p>支持跨网使用 6 位云端房间号加入（推荐），或在同一宿舍 Wi-Fi 下通过局域网配对加入。</p>
      <div class="inline-actions" style="margin-top:8px;flex-wrap:wrap">
        <button type="button" class="btn" data-action="welcome-join-cloud">☁️ 云端房间号加入（推荐）</button>
        <button type="button" class="btn secondary" data-action="welcome-join-lan">📡 局域网加入（同 Wi-Fi）</button>
      </div>
    </section>
    </div>${ui.error?`<p role="alert">${esc(ui.error)}</p>`:''}
  </main>`;
}

function alarmRepeatText(a){
  const map={once:'仅一次',daily:'每天',weekdays:'工作日（周一至五）',weekends:'周末（周六日）',custom:'自定义'};
  if(a.repeat==='once')return `仅一次 · ${a.date||'今天'}`;
  if(a.repeat==='custom'){
    const names=['周一','周二','周三','周四','周五','周六','周日'];
    return '每周'+((a.weekdays||[]).map(d=>names[d]).filter(Boolean).join('、')||'未选');
  }
  return map[a.repeat]||a.repeat;
}
function alarmPanel(){
  const items=ui.state.covenant_alarms||[];
  const rows=items.length?items.map(a=>`<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border-radius:14px;background:${a.enabled?'#fffdf6':'#f5f6f3'};border:1px solid #ece7d5;margin-top:8px">
    <div style="min-width:0">
      <div style="display:flex;align-items:baseline;gap:8px;flex-wrap:wrap">
        <strong style="font-size:20px;color:${a.enabled?'#164638':'#7b8a85'}">${esc(a.time)}</strong>
        <span class="tag" style="background:${a.enabled?'#dff0d8':'#eceee9'};color:${a.enabled?'#205a49':'#667672'}">${esc(alarmRepeatText(a))}</span>
      </div>
      <p class="fineprint" style="margin:4px 0 0;color:${a.enabled?'#2d423c':'#8a9893'}">${esc(a.message||'寝室公约定时提醒')}</p>
    </div>
    <div class="inline-actions" style="flex:none">
      <button type="button" class="btn small ${a.enabled?'':'secondary'}" data-action="alarm-toggle" data-id="${esc(a.id)}" data-enabled="${a.enabled?'0':'1'}">${a.enabled?'已开启':'已关闭'}</button>
      <button type="button" class="btn small secondary" data-action="alarm-delete" data-id="${esc(a.id)}">删除</button>
    </div>
  </div>`).join(''):'<p class="fineprint">可选功能：按设定时间向全寝室设备发送一次公约广播提醒（类似手机闹钟）。</p>';
  return `<section class="card panel"><div class="panel-title">${icon('bell',17)} 公约定时广播提醒（可选） ${button('+ 新增定时提醒','alarm-new','small')}</div>${rows}</section>`;
}
function openAlarmModal(){
  const today=new Date();
  const yyyy=today.getFullYear(),mm=String(today.getMonth()+1).padStart(2,'0'),dd=String(today.getDate()).padStart(2,'0');
  const defDate=`${yyyy}-${mm}-${dd}`;
  const activeProp=ui.state.proposals?.find(p=>p.id===ui.state.active_id);
  const defMsg=activeProp?.title?`${activeProp.title}，请大家遵守约定哦～`:'晚上安静时间到啦，请记得戴耳机哦～';
  const dayBtns=[['日',6],['一',0],['二',1],['三',2],['四',3],['五',4],['六',5]].map(([label,val])=>
    `<label style="display:inline-flex;align-items:center;gap:4px;padding:6px 10px;border-radius:999px;border:1px solid #d7e3dc;cursor:pointer;font-size:13px"><input type="checkbox" class="alarm-wd" value="${val}" ${val<5?'checked':''}>${label}</label>`
  ).join('');
  openModal(`<div class="modal-header"><h2>新增公约定时广播提醒</h2><button class="close" type="button" data-action="close-modal">×</button></div>
    <form id="covenant-alarm-form">
      <div class="field"><label for="alarm-time">提醒时间（24 小时制）</label><input id="alarm-time" type="time" value="23:00" required></div>
      <div class="field"><label for="alarm-repeat">重复周期</label>
        <select id="alarm-repeat">
          <option value="daily">每天</option>
          <option value="weekdays">工作日（周一至周五）</option>
          <option value="weekends">周末（周六、周日）</option>
          <option value="once">仅一次（指定某一天）</option>
          <option value="custom">自定义周几</option>
        </select>
      </div>
      <div class="field" id="alarm-date-wrap" style="display:none"><label for="alarm-date">提醒日期</label><input id="alarm-date" type="date" value="${defDate}"></div>
      <div class="field" id="alarm-days-wrap" style="display:none"><label>自定义提醒周期</label><div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px">${dayBtns}</div></div>
      <div class="field"><label for="alarm-msg">广播提醒内容</label><input id="alarm-msg" maxlength="200" value="${esc(defMsg)}" required placeholder="到点后推送给全寝室成员的一句话"></div>
      <div class="modal-footer"><button class="btn secondary" type="button" data-action="close-modal">取消</button><button class="btn" type="submit">保存定时提醒</button></div>
    </form>`);
  const repSel=document.getElementById('alarm-repeat');
  const syncVisibility=()=>{
    const v=repSel.value;
    document.getElementById('alarm-date-wrap').style.display=v==='once'?'':'none';
    document.getElementById('alarm-days-wrap').style.display=v==='custom'?'':'none';
  };
  repSel.addEventListener('change',syncVisibility);
  syncVisibility();
  document.getElementById('covenant-alarm-form').addEventListener('submit',async e=>{
    e.preventDefault();
    const repeat=repSel.value;
    const weekdays=[...document.querySelectorAll('.alarm-wd:checked')].map(el=>Number(el.value));
    if(repeat==='custom'&&!weekdays.length){toast('请至少选择一天');return;}
    const payload={
      enabled:true,
      time:document.getElementById('alarm-time').value,
      repeat,
      date:repeat==='once'?document.getElementById('alarm-date').value:'',
      weekdays:repeat==='custom'?weekdays:[],
      message:document.getElementById('alarm-msg').value.trim(),
    };
    closeModal();
    await act(()=>api('/covenant-alarms','POST',payload),'公约定时广播提醒已保存');
  });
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
  const reason=s.members.length>=limit?'寝室人数已达上限。':s.active_id?'添加成员前，请先在「寝室公约」中由全员同意撤销当前公约。':'';
  const cards=s.members.map(m=>`<article class="resident-card">
    <div class="resident-person">${avatar(m)}<div class="resident-meta">
      <div class="resident-name"><strong>${esc(m.name)}</strong>${m.id===ui.member?'<span class="resident-me">我</span>':''}</div>
    </div></div>
  </article>`).join('');
  return `<section class="panel wide member-panel"><div class="panel-title">局域网寝室成员<span class="tag">${s.members.length} / ${limit} 人</span></div>
    <div class="resident-list">${cards}</div>
    ${reason?`<p class="resident-reason fineprint">${reason}</p>`:`<div class="resident-add">${s.proposals.some(p=>p.status==='draft')?'<p class="fineprint">添加成员会归档当前草案，之后需重新生成。</p>':''}${memberForm()}</div>`}</section>`;
}

function achievementIcon(key,size=32){
  const known=['warm_home','not_alone','milk_frog','milk_egg','milk_dog','milk_capy','milk_mouse','soy_milk','master_of_milk','strongest_vs_strongest'];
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
  checkInvasion(identity);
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
  const items=Array.isArray(identity?.achievement_items)?identity.achievement_items.filter(item=>!item.hidden||item.unlocked):null;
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

function callDesktopHost(method,...args){
  if(!window.qt?.webChannelTransport||typeof QWebChannel==='undefined')return Promise.resolve(false);
  return new Promise(resolve=>{
    try{
      new QWebChannel(qt.webChannelTransport,channel=>{
        const fn=channel?.objects?.memberMode?.[method];
        if(typeof fn!=='function')return resolve(false);
        fn(...args,res=>resolve(Boolean(res)));
      });
    }catch{resolve(false);}
  });
}

function partnerCard(c,activeKey,desktop,desktopHidden=false){
  const key=String(c?.key||'');
  const name=c.unlocked?String(c.name||key):'???';
  const tag=c.unlocked?(c.persona_tag||'奶家伙伴'):(c.prereq_name?`需先将 ${c.prereq_name} 练至满级`:'待解锁伙伴');
  const unlocked=Boolean(c?.unlocked);
  const active=unlocked&&(Boolean(c?.active)||key===activeKey);
  const level=Number(c?.level)||0;
  const progress=partnerProgress(c);
  const classes=['partner-card',unlocked?'unlocked':'locked',active?'active':''].filter(Boolean).join(' ');
  let action='';
  if(unlocked){
    const attrs=`data-key="${esc(key)}"`;
    if(desktop){
      const placed=!desktopHidden&&desktop.has(key);
      const canHideLast=Boolean(window.soulbandCompanion);
      const lock=placed&&desktop.size===1&&!canHideLast?'disabled data-fixed-disabled="true"':'';
      action=active?'<span class="partner-state is-active">当前主伙伴</span>':
        button('设为主伙伴','character-select','small','',attrs);
      action+=button(placed?'已在桌面':'放上桌面','desktop-toggle','small partner-toggle','',
        `${attrs} aria-pressed="${placed}" ${lock}`);
    }else if(active&&desktopHidden&&window.soulbandCompanion){
      action=button('放上桌面','desktop-toggle','small partner-toggle','',`${attrs} aria-pressed="false"`);
    }else{
      action=active?'':button('切换出战','character-select','small','',attrs);
    }
  }else if(c.can_unlock){
    action=button('解锁伙伴','character-unlock','small','',`data-key="${esc(key)}"`);
  }else{
    action=`<span class="partner-lock">需 ${esc(c.prereq_name||'前序伙伴')} 满级</span>`;
  }
  return `<article class="${classes}" data-character-key="${esc(key)}">
    <div class="partner-top">
      <div class="partner-medal" aria-hidden="true">${unlocked?achievementIcon(key,36):`<img class="partner-silhouette-img" src="/static/milk/silhouettes/${esc(key)}.png" width="44" height="44" alt="未解锁伙伴">`}</div>
      <div class="partner-info">
        <div class="partner-name-row"><strong>${esc(name)}</strong>${active?'<span class="partner-active-badge">✦ 出战中</span>':''}</div>
        <small class="partner-tag">${esc(tag)}</small>
      </div>
    </div>
    <div class="partner-growth">
      <div class="partner-growth-head"><span class="partner-level">Lv.${level}</span><small>${progress.detail}</small></div>
      <progress class="partner-xp" aria-label="${esc(name)}经验进度" value="${progress.value}" max="${progress.max}"></progress>
      <small class="partner-xp-note">${progress.label}</small>
    </div>
    <div class="partner-foot">
      ${desktop&&unlocked?'':`<span class="partner-state ${active?'is-active':unlocked?'is-unlocked':'is-locked'}">${active?(desktopHidden?'已隐藏':'出战中'):unlocked?'已解锁':'未解锁'}</span>`}
      ${action}
    </div>
  </article>`;
}

document.addEventListener('click',event=>{
  const toggle=event.target.closest('.partner-panel [data-action="desktop-toggle"]');
  if(!toggle||toggle.disabled||ui.busy)return;
  const key=toggle.dataset.key;
  const growth=ui.state?.identity?.growth;
  const backendDesktop=Array.isArray(growth?.desktop_characters)?growth.desktop_characters:[];
  const hidden=Boolean(window.soulbandCompanion&&window.soulbandDesktopHidden);
  if(hidden){
    return act(async()=>{
      if(growth?.multi_pet_unlocked){
        if(!backendDesktop.includes(key))await api('/growth/desktop/toggle','POST',{key});
        for(const prev of backendDesktop){
          if(prev!==key)await api('/growth/desktop/toggle','POST',{key:prev});
        }
      }else if(growth?.active_character!==key){
        await api('/growth/character/select','POST',{key});
      }
      window.soulbandDesktopHidden=false;
      await callDesktopHost('show_desktop_pet',key);
    });
  }
  if(window.soulbandCompanion&&backendDesktop.length<=1&&backendDesktop.includes(key)){
    return act(async()=>{
      window.soulbandDesktopHidden=true;
      await callDesktopHost('hide_all_desktop_pets');
    });
  }
  return act(()=>api('/growth/desktop/toggle','POST',{key}));
});

function characterPanel(identity){
  const growth=identity?.growth;
  const characters=Array.isArray(growth?.characters)?growth.characters.filter(c=>c&&c.key):null;
  if(!characters||!characters.length)return '';
  const activeKey=growth.active_character||characters.find(c=>c.active)?.key||'milk_frog';
  const desktopHidden=Boolean(window.soulbandCompanion&&window.soulbandDesktopHidden);
  const desktop=growth.multi_pet_unlocked?new Set(growth.desktop_characters||[activeKey]):null;
  const desktopCount=desktop?(desktopHidden?0:desktop.size):0;
  const visible=characters.filter(c=>c.unlocked||(!c.hidden&&c.key!=='soy_milk'));
  const unlockedCount=visible.filter(c=>c.unlocked).length;
  const cards=visible.map(c=>partnerCard(c,activeKey,desktop,desktopHidden)).join('');
  return `<section class="partner-panel" aria-label="奶家伙伴">
    <div class="partner-head">
      <div class="partner-head-title"><strong>奶家伙伴</strong><span class="partner-count">已解锁 ${unlockedCount} / ${visible.length}</span>
        ${desktop?`<span class="partner-desktop-count">多宠同屏 · ${desktopCount} 只在桌面</span>`:''}</div>
    </div>
    <div class="partner-list">${cards}</div>
    ${invasionAvailable(growth)?`<aside class="invasion-banner"><strong>${invasionMessage}</strong>
      ${button('立即前往支援！','boss-open','invasion-cta')}</aside>`:''}
  </section>`;
}

const invasionMessage='神秘AI入侵！有人正在孤身抵抗，快去支援！';
const seenInvasions=new Set();

function invasionAvailable(growth){
  return growth?.boss_challenge?.available&&!growth.boss_challenge.cleared
    &&!growth.characters?.some(c=>c.key==='soy_milk'&&c.unlocked)
    &&!growth.unlocked_avatars?.includes('soy_milk');
}

function previewInvasionAlert(){
  openModal(`<section class="invasion-alert">
    <h2>⚠ 紧急警报 · 神秘AI入侵！</h2><strong>${invasionMessage}</strong>
    <div>${button('立即前往支援！','invasion-go','invasion-cta')}${button('稍后再去','invasion-later','secondary')}</div>
  </section>`);
}

function checkInvasion(identity){
  if(!invasionAvailable(identity?.growth)||ui.busy||document.querySelector('dialog[open]'))return;
  const key=`soulband-invasion-alert:${identity.edition||'default'}:${identity.member_id||'m1'}`;
  if(seenInvasions.has(key))return;
  try{if(localStorage.getItem(key))return;}catch{}
  previewInvasionAlert();
  seenInvasions.add(key);
  try{localStorage.setItem(key,'1');}catch{}
}

const BOSS_ROUNDS=[
  {id:'deepseek',name:'DeepSeek 娘',hp:60,attack:6,damage:28,
    lines:['哦鲸鲸','蓝发小鲸鱼？别挡道，本小姐可是豆奶！']},
  {id:'claude',name:'Claude 娘',hp:72,attack:8,damage:30,
    lines:['你也不想账号被封禁吧','少拿封号吓唬人，奶家防线可不吃这一套！']},
  {id:'gpt',name:'GPT 娘',hp:120,
    lines:['豆奶？','哈哈哈，居然是你击败了DS和Claude那两个家伙吗？','不过我可不会犯他们那样的低级错误！']}
];
const bossMoves=['奶泡连环弹','豆香护盾','回甘小憩'];
let bossState=null;

function battleSound(cue){
  try{
    const ctx=achievementAudioCtx??=new (window.AudioContext||window.webkitAudioContext)();
    if(ctx.state==='suspended')ctx.resume().catch(()=>{});
    const tones={
      whoosh:[[220,960,.22]],hit:[[160,42,.18]],heal:[[660,880,.25],[990,1320,.32,.14]],
      boom:[[180,28,1.15],[95,24,.88,.1]],bang:[[400,60,.3],[180,55,.25,.06]]
    };
    for(const [from,to,duration,delay=0] of tones[cue]){
      const osc=ctx.createOscillator(),gain=ctx.createGain(),t=ctx.currentTime+delay;
      osc.type=cue==='heal'?'sine':'triangle';
      osc.frequency.setValueAtTime(from,t);
      osc.frequency.exponentialRampToValueAtTime(to,t+duration);
      gain.gain.setValueAtTime(.001,t);
      gain.gain.exponentialRampToValueAtTime(cue==='boom'?.32:.13,t+.012);
      gain.gain.exponentialRampToValueAtTime(.001,t+duration);
      osc.connect(gain).connect(ctx.destination);
      osc.start(t);osc.stop(t+duration);
    }
  }catch{} // Audio is optional in embedded browsers.
}

// A dismissed or replaced battle must never advance or submit a delayed victory.
function liveBattle(s){
  return s&&s===bossState&&s.stageEl.closest('dialog[open]')&&s.stageEl.isConnected;
}
async function battlePause(s,ms){
  await new Promise(resolve=>setTimeout(resolve,ms));
  return liveBattle(s);
}

function bossHud(side,name,badge,hp,max){
  return `<div class="boss-hud is-${side}">
    <strong>${name}</strong><small>${badge}</small>
    <progress aria-label="${name} HP" max="${max}" value="${hp}"></progress>
    <b>HP ${hp} / ${max}</b></div>`;
}

function openGatherNotice(){
  const lineup=[
    ['little.jpg','奶蛙'],['milk_egg.jpg','奶蛋'],['milk_dog.jpg','奶狗'],
    ['milk_capy.jpg','奶豚'],['milk_mouse.jpg','奶鼠'],['soy_milk.jpg','豆奶']
  ];
  openModal(`<section class="gather-alert" role="alertdialog" aria-label="奶家全集结">
    <div class="gather-avatars">${lineup.map(([file,name])=>
      `<figure><img src="/static/milk/avatars/${file}" alt="${name}"><figcaption>${name}</figcaption></figure>`
    ).join('')}</div>
    <h2>奶家全集结！</h2>
    <p class="gather-lead">可以使用多宠物同屏了！</p>
    <p class="gather-sub">前往「设置 → 个人与通知 → 奶家伙伴」，即可将多位奶家伙伴同时放到桌面陪伴。</p>
    <div class="gather-actions">
      <button type="button" class="btn" data-action="gather-go-pets">去放上桌面</button>
      <button type="button" class="btn secondary" data-action="close-modal">太棒了</button>
    </div>
  </section>`);
  battleSound('heal');
}

function stopBossBgm(s){
  s?.cleanupCutscene?.();
  if(!s?.bgm)return;
  try{s.bgm.pause();s.bgm.currentTime=0;}catch{}
  s.bgm=null;
}

function playBossBgm(s,url,volume=0.50){
  stopBossBgm(s);
  if(!s)return;
  try{
    const audio=new Audio(url);
    audio.loop=true;
    audio.volume=volume;
    audio.play().catch(()=>{});
    s.bgm=audio;
  }catch{}
}

function openBossBattle(){
  stopBossBgm(bossState);
  openModal(`<section class="boss-stage-modal">
    <header><strong>奶家守卫战</strong><button type="button" data-action="close-modal" aria-label="关闭">×</button></header>
    <div class="boss-arena-stage"></div>
    <div class="boss-command-deck" aria-live="polite"></div></section>`);
  const modal=document.getElementById('modal');
  const stageEl=document.querySelector('#modal .boss-arena-stage');
  const state={stageEl,deck:stageEl.nextElementSibling,hp:100,showGatherNotice:false,bgm:null};
  bossState=state;
  playBossBgm(state,'/static/milk/boss/boss_battle_bgm.wav?v=epic2',0.50);
  modal?.addEventListener('close',()=>{
    stopBossBgm(state);
    if(state.showGatherNotice){
      state.showGatherNotice=false;
      setTimeout(()=>{
        if(!document.querySelector('dialog[open]'))openGatherNotice();
      },90);
    }
  },{once:true});
  enterRound(bossState,0);
}

function enterRound(s,index){
  const round=BOSS_ROUNDS[index];
  Object.assign(s,{index,round,enemyHp:round.hp,line:0});
  if(s.bgm)try{s.bgm.volume=index===2?0.62:0.50;}catch{}
  s.stageEl.classList.toggle('is-final',index===2);
  s.stageEl.innerHTML=`
    <img class="boss-sprite is-enemy entering" alt="${round.name}" src="/static/milk/boss/enemy_${round.id}.png">
    <img class="boss-sprite is-player" alt="豆奶" src="/static/milk/boss/ally_soy_milk.png">
    ${bossHud('enemy',round.name,`${index+1}/3`,round.hp,round.hp)}
    ${bossHud('player','豆奶','护盾 0',s.hp,100)}
    <div class="boss-vfx-layer" aria-hidden="true"></div>`;
  const enemy=s.stageEl.querySelector('.is-enemy');
  enemy.addEventListener('animationend',()=>enemy.classList.remove('entering'),{once:true});
  bossDialogue(s);
}

function bossDialogue(s){
  s.phase='dialogue';
  const speaker=s.index!==2&&s.line===1?'豆奶':s.round.name;
  s.deck.innerHTML=`<div><strong>${speaker}</strong><p>${s.round.lines[s.line]}</p></div>${button('继续 ▶','boss-next')}`;
}

function battleEffect(s,classes,text=''){
  const el=document.createElement('span');
  el.className=classes;
  el.textContent=text;
  s.stageEl.querySelector('.boss-vfx-layer').append(el);
  el.addEventListener('animationend',()=>el.remove(),{once:true});
}

function changeHp(s,side,hp,label){
  const hud=s.stageEl.querySelector('.boss-hud.is-'+side);
  const bar=hud.querySelector('progress');
  if(side==='player')s.hp=hp;
  else s.enemyHp=hp;
  bar.value=hp;
  hud.querySelector('b').textContent=`HP ${hp} / ${bar.max}`;
  battleEffect(s,`boss-number is-${side}${label.startsWith('+')?' heal':''}`,label);
}

function showMoves(s){
  s.phase='fight';
  const {damage}=s.round;
  const effects=[`伤害 ${damage}–${damage+6}`,`伤害 ${damage} · 抵挡 9`,`伤害 ${damage} · 回复 16`];
  s.deck.innerHTML=`<div class="boss-moves">${bossMoves.map((name,i)=>
    button(`<strong>${name}</strong><small>${effects[i]}</small>`,'boss-move','boss-move','',`data-move="${i}"`)
  ).join('')}</div>`;
}

async function strike(s,side,damage){
  const target=side==='player'?'enemy':'player';
  const sprite=s.stageEl.querySelector('.boss-sprite.is-'+side);
  sprite.classList.add('attacking');
  battleSound('whoosh');
  battleEffect(s,'boss-projectile is-'+side);
  if(!await battlePause(s,350))return false;
  sprite.classList.remove('attacking');
  const victim=s.stageEl.querySelector('.boss-sprite.is-'+target);
  victim.classList.add('hit');
  battleSound('hit');
  changeHp(s,target,Math.max(0,(target==='enemy'?s.enemyHp:s.hp)-damage),'-'+damage);
  if(!await battlePause(s,460))return false;
  victim.classList.remove('hit');
  return true;
}

async function bossMove(index){
  const s=bossState;
  if(!liveBattle(s)||s.phase!=='fight'||!bossMoves[index])return;
  s.phase='playing';
  s.deck.querySelectorAll('button').forEach(b=>b.disabled=true);
  const badge=s.stageEl.querySelector('.boss-hud.is-player small');
  const shield=index===1?9:0;
  badge.textContent='护盾 '+shield;
  if(index===2){
    const heal=Math.min(16,100-s.hp);
    battleSound('heal');
    changeHp(s,'player',s.hp+heal,'+'+heal);
  }
  // The opening volley guarantees two hits suffice against DeepSeek.
  const bonus=index===0?(s.index===0&&s.enemyHp===60?6:Math.floor(Math.random()*7)):0;
  if(!await strike(s,'player',s.round.damage+bonus))return;
  if(!s.enemyHp)return enterRound(s,s.index+1);
  const counter=s.round.attack+Math.floor(Math.random()*4);
  if(!await strike(s,'enemy',Math.max(0,counter-shield)))return;
  badge.textContent='护盾 0';
  showMoves(s);
}

async function bossNext(){
  const s=bossState;
  if(!liveBattle(s))return;
  if(s.phase==='dialogue'){
    if(++s.line<s.round.lines.length)return bossDialogue(s);
    if(s.index<2)return showMoves(s);
    s.phase='playing';
    s.deck.textContent='GPT 娘发动了终极一击！';
    s.stageEl.classList.add('ultimate');
    stopBossBgm(s);
    battleSound('boom');
    if(!await battlePause(s,720))return;
    battleEffect(s,'boss-flash');
    changeHp(s,'player',1,'-999');
    s.stageEl.classList.add('is-critical');
    playBossBgm(s,'/static/milk/boss/boss_tragic_bgm.wav?v=tragic1',0.54);
    if(!await battlePause(s,650))return;
    s.stageEl.classList.remove('ultimate');
    s.phase='critical';
    s.deck.innerHTML=`<div><strong>豆奶</strong><p>可恶……居然一瞬间就……但我绝不会退后半步！</p></div>${button('继续 ▶','boss-next')}`;
  }else if(s.phase==='critical'){
    s.phase='interrupt';
    battleSound('bang');
    s.stageEl.insertAdjacentHTML('beforeend','<div class="boss-comic-interrupt">喂喂喂，别一个人把风头出尽了啊！</div>');
    s.deck.innerHTML=`<strong>？？？</strong>${button('继续 ▶','boss-next')}`;
  }else if(s.phase==='interrupt'){
    s.phase='ready';
    loadP5rAssets();
    s.stageEl.querySelector('.boss-comic-interrupt').remove();
    s.stageEl.classList.replace('is-critical','reinforced');
    battleSound('heal');
    s.stageEl.querySelector('.boss-vfx-layer').innerHTML=['frog','egg','dog','capy','mouse'].map((pet,i)=>
      `<img class="boss-ally ally-${pet}" style="animation-delay:${i*85}ms" src="/static/milk/boss/ally_milk_${pet}.png" alt="">`).join('');
    s.deck.innerHTML=button('奶家全员 · 总攻击！','boss-allout','boss-allout');
  }
}

const P5R_ASSETS={
  crack:{src:'/static/milk/boss/p5r_fx_crack.jpg',cols:4,count:8,w:640,h:360},
  barrage:{src:'/static/milk/boss/p5r_fx_barrage.jpg',cols:7,count:28,w:640,h:360},
  stage:{src:'/static/milk/boss/p5r_fx_stage.jpg',cols:1,count:1,w:1280,h:720},
  finisher:{src:'/static/milk/boss/p5r_fx_finisher.jpg',cols:6,count:18,w:960,h:540},
  soySheet:{src:'/static/milk/boss/soy_3d_finisher_sheet.png',count:48,w:360,h:440}
};
let p5rCache=null;
function loadP5rAssets(){
  if(p5rCache)return p5rCache;
  p5rCache={};
  for(const [k,cfg] of Object.entries(P5R_ASSETS)){
    const img=new Image();
    img.src=cfg.src;
    p5rCache[k]={...cfg,img};
  }
  ['/static/milk/boss/p5r_soy_2d.png','/static/milk/boss/gpt_silhouette.png',
   '/static/milk/boss/p5r_cut_milk_frog.png','/static/milk/boss/p5r_cut_milk_egg.png',
   '/static/milk/boss/p5r_cut_milk_dog.png','/static/milk/boss/p5r_cut_milk_capy.png',
   '/static/milk/boss/p5r_cut_milk_mouse.png','/static/milk/boss/p5r_cut_soy_milk.png'
  ].forEach(src=>{const i=new Image();i.src=src;});
  return p5rCache;
}

// 5-Act P5R All-Out Attack finale synced to original P5R BGM/SFX & Soy Milk voice line.
async function runAllOutAttackCutscene({stageEl,bossState:s,onImpact,onComplete}){
  try{
    await playAllOutAttack({stageEl,bossState:s,onImpact,onComplete});
  }catch{
    s.cleanupCutscene?.();
    if(liveBattle(s)&&['charging','impact'].includes(s.phase)){
      s.phase='ready';
      stageEl.classList.remove('victorious');
      s.deck.innerHTML=button('重试总攻击','boss-allout','boss-allout');
    }
  }
}

async function playAllOutAttack({stageEl,bossState:s,onImpact,onComplete}){
  const cache=loadP5rAssets();
  const root=document.createElement('div');
  root.className='p5r-cutscene';
  root.innerHTML=`
    <div class="p5r-scene-wrap">
      <canvas class="p5r-fx-canvas" width="960" height="540"></canvas>
      <div class="p5r-layer p5r-leap">
        <div class="p5r-swirl"></div><div class="p5r-leap-floor"></div>
        <img class="p5r-lpet p5r-lp-frog" src="/static/milk/boss/ally_milk_frog.png" alt="">
        <img class="p5r-lpet p5r-lp-egg" src="/static/milk/boss/ally_milk_egg.png" alt="">
        <img class="p5r-lpet p5r-lp-dog" src="/static/milk/boss/ally_milk_dog.png" alt="">
        <img class="p5r-lpet p5r-lp-soy" src="/static/milk/boss/ally_soy_milk.png" alt="">
        <img class="p5r-lpet p5r-lp-capy" src="/static/milk/boss/ally_milk_capy.png" alt="">
        <img class="p5r-lpet p5r-lp-mouse" src="/static/milk/boss/ally_milk_mouse.png" alt="">
      </div>
      <div class="p5r-layer p5r-cutin">
        <div class="p5r-cluster">
          <svg class="p5r-glass-bg" viewBox="0 0 960 540" preserveAspectRatio="none">
            <rect width="960" height="540" fill="#0b0a0d"/>
            <polygon points="0,0 290,0 365,245 0,210" fill="#e60012"/>
            <polygon points="315,0 480,0 440,220 355,200" fill="#9c000c"/>
            <polygon points="505,0 740,0 620,255 470,225" fill="#e60012"/>
            <polygon points="755,0 960,0 960,540 650,540 700,260" fill="#b8000f"/>
            <polygon points="0,235 345,265 265,540 0,540" fill="#e60012"/>
            <polygon points="365,275 615,265 660,540 285,540" fill="#a8000d"/>
            <polygon points="385,240 465,195 530,255 440,310" fill="#e60012"/>
            <g stroke="#0b0a0d" stroke-width="11" fill="none">
              <path d="M430,250 L0,185 M430,250 L295,0 M430,250 L500,0 M430,250 L735,0"/>
              <path d="M430,250 L255,540 M430,250 L655,540 M430,250 L960,295"/>
            </g>
          </svg>
          <div class="p5r-shard p5r-s-frog"><img src="/static/milk/boss/p5r_cut_milk_frog.png" alt=""></div>
          <div class="p5r-shard p5r-s-dog"><img src="/static/milk/boss/p5r_cut_milk_dog.png" alt=""></div>
          <div class="p5r-shard p5r-s-mouse"><img src="/static/milk/boss/p5r_cut_milk_mouse.png" alt=""></div>
          <div class="p5r-shard p5r-s-egg"><img src="/static/milk/boss/p5r_cut_milk_egg.png" alt=""></div>
          <div class="p5r-shard p5r-s-capy"><img src="/static/milk/boss/p5r_cut_milk_capy.png" alt=""></div>
          <div class="p5r-shard p5r-s-soy"><img src="/static/milk/boss/p5r_cut_soy_milk.png" alt=""></div>
          <div class="p5r-core"></div>
        </div>
      </div>
      <div class="p5r-layer p5r-barrage">
        <img class="p5r-barrage-gpt" src="/static/milk/boss/gpt_silhouette.png" alt="">
      </div>
      <div class="p5r-layer p5r-action">
        <img class="p5r-gpt" src="/static/milk/boss/gpt_silhouette.png" alt="">
        <div class="p5r-land-ring"></div>
        <div class="p5r-dust p1" style="--px:-32px"></div>
        <div class="p5r-dust p2" style="--px:34px"></div>
        <canvas class="p5r-soy3d" width="360" height="440"></canvas>
        <img class="p5r-soy2d" src="/static/milk/boss/p5r_soy_2d.png" alt="豆奶">
        <div class="p5r-sub">「哼，事先声明，你才是挑战者！」</div>
      </div>
    </div>
    <div class="p5r-flash"></div>
    <div class="p5r-victory">
      <div class="p5r-vcard">
        <span class="p5r-vkicker">ALL-OUT ATTACK COMPLETE</span>
        <div class="p5r-vtitle">VICTORY</div>
        <div class="p5r-vsub">关卡胜利 · 奶家防线守护成功！</div>
        <div class="p5r-vbadge">
          <img src="/static/milk/achievements/strongest_vs_strongest.png?v=medal2" alt="">
          <span>隐藏成就解锁：最强VS最强</span>
        </div>
      </div>
    </div>`;


  const q=sel=>root.querySelector(sel);
  const wrap=q('.p5r-scene-wrap'),fxCanvas=q('.p5r-fx-canvas'),fxCtx=fxCanvas.getContext('2d');
  const leap=q('.p5r-leap'),cutin=q('.p5r-cutin'),barrage=q('.p5r-barrage'),action=q('.p5r-action');
  const gpt=q('.p5r-gpt'),landRing=q('.p5r-land-ring'),dust1=q('.p5r-dust.p1'),dust2=q('.p5r-dust.p2');
  const soy3d=q('.p5r-soy3d'),soy3dCtx=soy3d.getContext('2d'),soy2d=q('.p5r-soy2d');
  const sub=q('.p5r-sub'),flash=q('.p5r-flash'),victory=q('.p5r-victory');

  const bgm=new Audio('/static/milk/boss/p5r_orig_bgm.wav');
  const voice=new Audio('/static/milk/boss/soy_challenger.wav');
  let fxRaf=0,soyRaf=0,finishFrame=null,finishVoice=null;
  const alive=()=>liveBattle(s)&&root.isConnected;
  const cleanup=()=>{
    if(s.cleanupCutscene!==cleanup)return;
    s.cleanupCutscene=null;
    root.remove();
    cancelAnimationFrame(fxRaf);cancelAnimationFrame(soyRaf);
    finishFrame?.(false);
    finishVoice?.();
    voice.onended=voice.onerror=null;
    try{bgm.pause();bgm.currentTime=0;}catch{}
    try{voice.pause();voice.currentTime=0;}catch{}
  };
  s.cleanupCutscene=cleanup;
  stageEl.appendChild(root);
  const shake=()=>{root.classList.remove('p5r-shake');void root.offsetWidth;root.classList.add('p5r-shake');};
  const boom=(big=false)=>{flash.classList.remove('boom','big');void flash.offsetWidth;flash.classList.add(big?'big':'boom');};

  const drawFx=(name,idx)=>{
    const a=cache[name];
    if(!a||!a.img.complete||!a.img.naturalWidth)return;
    const i=Math.max(0,Math.min(a.count-1,Math.round(idx)));
    fxCtx.drawImage(a.img,(i%a.cols)*a.w,Math.floor(i/a.cols)*a.h,a.w,a.h,0,0,fxCanvas.width,fxCanvas.height);
  };
  const playFx=(name,ms,holdLast=true)=>{
    cancelAnimationFrame(fxRaf);
    fxCanvas.classList.add('show');
    const a=cache[name];
    return new Promise((resolve,reject)=>{
      finishFrame=resolve;
      const t0=performance.now();
      const step=now=>{
        try{advance(now);}catch(error){reject(error);}
      };
      const advance=now=>{
        if(!alive()){cleanup();resolve(false);return;}
        const p=Math.min(1,(now-t0)/ms);
        drawFx(name,p*(a.count-1));
        if(p<1)fxRaf=requestAnimationFrame(step);
        else{if(holdLast)drawFx(name,a.count-1);resolve(true);}
      };
      fxRaf=requestAnimationFrame(step);
    });
  };
  const drawSoy3d=idx=>{
    const a=cache.soySheet;
    soy3dCtx.clearRect(0,0,a.w,a.h);
    if(!a.img.complete||!a.img.naturalWidth)return;
    const i=Math.max(0,Math.min(a.count-1,Math.round(idx)));
    soy3dCtx.drawImage(a.img,i*a.w,0,a.w,a.h,0,0,a.w,a.h);
  };
  const anim3d=ms=>new Promise((resolve,reject)=>{
    finishFrame=resolve;
    const t0=performance.now();
    let landed=false,dusted=false;
    soy3d.classList.add('show');
    const tick=now=>{
      try{advance(now);}catch(error){reject(error);}
    };
    const advance=now=>{
      if(!alive()){cleanup();resolve(false);return;}
      const p=Math.min(1,(now-t0)/ms);
      if(p<0.17){
        const u=p/0.17;
        soy3d.style.transform=`translate(-50%,${-68*(1-u*u)}%) scale(${0.86+0.14*u})`;
        drawSoy3d(u*7);
      }else if(p<0.42){
        if(!landed){landed=true;shake();landRing.classList.add('pop');}
        soy3d.style.transform='translate(-50%,0%) scale(1)';
        drawSoy3d(8+((p-0.17)/0.25)*11);
      }else if(p<0.78){
        if(!dusted){dusted=true;dust1.classList.add('pop');dust2.classList.add('pop');}
        soy3d.style.transform='translate(-50%,0%) scale(1)';
        drawSoy3d(20+((p-0.42)/0.36)*17);
      }else if(p<0.94){
        soy3d.style.transform='translate(-50%,0%) scale(1)';
        drawSoy3d(38+((p-0.78)/0.16)*6);
      }else{
        const u=(p-0.94)/0.06;
        soy3d.style.transform=`translate(${-50+14*u}%,${3*u}%) scale(${1+0.22*u})`;
        drawSoy3d(46);
      }
      if(p<1)soyRaf=requestAnimationFrame(tick);
      else resolve(true);
    };
    soyRaf=requestAnimationFrame(tick);
  });

  try{
    bgm.volume=0.85;bgm.play().catch(()=>{});
    // Act 1: Red-white swirl + 6-pet high leap out of frame
    leap.classList.add('show');
    if(!await battlePause(s,840))return cleanup();
    leap.classList.remove('show');

    // Act 2: Pure red glass crack -> unified shattered-glass 6-pet shards
    if(!await playFx('crack',340))return cleanup();
    cutin.classList.add('show');
    root.querySelectorAll('.p5r-shard').forEach(el=>el.classList.add('in'));
    if(!await battlePause(s,970))return cleanup();
    cutin.classList.remove('show');

    // Act 3: Authentic P5R hit barrage + GPT-chan black silhouette
    barrage.classList.add('show');
    setTimeout(()=>{if(alive())shake();},450);
    setTimeout(()=>{if(alive())shake();},1180);
    setTimeout(()=>{if(alive())shake();},1850);
    if(!await playFx('barrage',2600))return cleanup();
    barrage.classList.remove('show');

    // Act 4a: Red/black stage + 3D Soy Milk dive -> crouch land -> dust off -> beat-synced arm start
    drawFx('stage',0);
    fxCanvas.classList.add('show');
    action.classList.add('show');
    gpt.classList.add('tremble');
    const rem=(!bgm.paused&&bgm.currentTime>3.5&&bgm.currentTime<6.5)
      ?Math.max(1500,Math.round((6.85-bgm.currentTime)*1000)):2050;
    if(!await anim3d(rem))return cleanup();

    // Act 4b: Instant 3D -> 2D snap-cut on the beat + THE SHOW'S OVER star + voice line!
    boom(false);shake();
    onImpact();
    soy3d.classList.remove('show');
    gpt.classList.remove('tremble');gpt.classList.add('recoil');
    soy2d.classList.add('active');sub.classList.add('show');
    bgm.volume=0.24;
    const finisher=playFx('finisher',1420,true);

    await Promise.all([finisher,new Promise(resolve=>{
      let done=false;
      const fin=()=>{if(!done){done=true;resolve();}};
      finishVoice=fin;
      voice.onended=fin;voice.onerror=fin;
      const p=voice.play();
      if(p&&p.catch)p.catch(()=>setTimeout(fin,3080));
      setTimeout(fin,3400);
    })]);
    if(!alive())return cleanup();

    // Freeze frame at exact end of voice line
    soy2d.classList.add('frozen');
    if(!await battlePause(s,420))return cleanup();

    // Act 5: Flash -> dimmed lower-opacity background -> full-brightness VICTORY!
    boom(true);
    if(!await battlePause(s,160))return cleanup();
    sub.classList.remove('show');
    wrap.classList.add('dimmed');
    victory.classList.add('show');
    playAchievementFanfare();
    if(!await battlePause(s,2100))return cleanup();
    cleanup();
    onComplete();
  }finally{
    cleanup();
  }
}

function bossAllOut(){
  const s=bossState;
  if(!liveBattle(s)||s.phase!=='ready')return;
  stopBossBgm(s);
  s.phase='charging';
  s.deck.textContent='奶家全员 · 总攻击！';
  window.milkTheme.runAllOutAttackCutscene({
    stageEl:s.stageEl,bossState:s,
    onImpact(){
      if(!liveBattle(s)||s.phase!=='charging')return;
      s.phase='impact';
      changeHp(s,'enemy',0,'-120');
      s.stageEl.classList.add('victorious');
    },
    onComplete(){
      if(!liveBattle(s)||s.phase!=='impact')return;
      s.phase='won';
      return finishBossBattle();
    }
  });
}

async function finishBossBattle(){
  const s=bossState;
  if(!liveBattle(s)||s.phase!=='won')return;
  s.phase='saving';
  s.deck.textContent='正在同步战果…';
  const alreadyCleared=Boolean(ui.state?.identity?.growth?.boss_challenge?.cleared);
  if(alreadyCleared){
    s.phase='done';
    s.showGatherNotice=true;
    s.deck.innerHTML=`<div><strong>挑战胜利！</strong><p>豆奶与奶家全员守护了寝室，关闭窗口即可查看集结提示。</p></div>${button('关闭窗口','close-modal')}`;
    return;
  }
  await act(async()=>{
    const result=await api('/growth/boss/complete','POST',{});
    s.phase='done';
    s.showGatherNotice=true;
    if(liveBattle(s)){
      s.deck.innerHTML=`<div><strong>三关全胜！</strong><p>已解锁豆奶与「最强VS最强」，点击关闭窗口解锁多宠同屏。</p></div>${button('关闭窗口','close-modal')}`;
    }
    return result;
  },'三关全胜！已解锁豆奶与最强VS最强！');
  if(liveBattle(s)&&s.phase==='saving'){
    s.phase='won';
    s.deck.innerHTML=button('重新同步战果','boss-complete');
  }
}

function devCheatPanel(characters){
  function control(action,label,key='',disabled=false){
    return `<button type="button" class="btn small secondary" data-action="dev-cheat"
      data-cheat="${action}" data-key="${esc(key)}"${disabled?' disabled data-fixed-disabled="true"':''}>${label}</button>`;
  }
  const rows=characters.map(c=>{
    const max=c.unlocked&&c.level>=c.max_level;
    const frog=c.key==='milk_frog';
    const status=c.unlocked?`Lv.${c.level} · ${c.xp} XP${max?' · 已满级':''}`:'未解锁';
    return `<div class="dev-pet-row">
      <div><strong>${esc(c.name)}</strong><small>${esc(status)}</small></div>
      <div class="dev-controls">
        ${control('unlock','解锁',c.key,c.unlocked)}
        ${control('add_xp','+20经验',c.key)}
        ${control('max','升满级',c.key,max)}
        ${control('lock',frog?'清零经验':'锁定',c.key,!frog&&!c.unlocked)}
      </div></div>`;
  }).join('');
  return `<section class="panel dev-cheat-panel">
    <div class="panel-title">开发者作弊面板 <span>DEV</span></div>
    <div class="dev-controls">
      ${control('unlock_all_visible_max','五宠全满级（可打隐藏Boss）')}
      ${control('unlock_all_max','全员满级（含豆奶 · 解锁多宠）')}
      ${control('reset_all','重置全部成长进度')}
    </div>
    <h3>伙伴成长</h3>
    ${rows}
    <p class="fineprint">奶蛙清零经验会保留新手任务奖励。五宠满级不会改变豆奶的解锁状态。</p>
    <h3>事件与过场</h3>
    <div class="dev-controls">
      ${control('alert','弹出「神秘AI入侵」')}
      ${control('battle','直接进隐藏Boss战')}
      ${control('clear_alerts','重置成就/入侵弹窗记录')}
      ${control('restart_first_run','从头开始（初次打开体验）')}
    </div></section>`;
}

document.addEventListener('click',event=>{
  const goPets=event.target.closest('[data-action="gather-go-pets"]');
  if(goPets){
    closeModal();
    ui.page='settings';
    ui.settingsSection='personal';
    render();
    return;
  }
  const button=event.target.closest('.dev-cheat-panel [data-action="dev-cheat"]');
  if(!button||button.disabled||ui.busy||ui.state.identity?.edition!=='developer')return;
  const {cheat:action,key}=button.dataset;
  if(action==='alert')return window.milkTheme.previewInvasionAlert();
  if(action==='battle')return window.milkTheme.openBossBattle();
  if(action==='clear_alerts'){
    for(const name of Object.keys(localStorage)){
      if(name.startsWith('soulband-seen-achievements:')||name.startsWith('soulband-invasion-alert:'))
        localStorage.removeItem(name);
    }
    return toast('已重置成就和入侵弹窗记录');
  }
  if(action==='restart_first_run'){
    if(!window.confirm('确认重新开始？系统会先自动备份，再重置本机账号和密码、寝室配置、账单、任务、公约、奶蛙见面礼与全部成长记录。保留大模型连接和时钟设置。'))return;
    return act(async()=>{
      const res=await api('/growth/dev/cheat','POST',{action:'restart_first_run',key:null});
      for(const name of Object.keys(localStorage)){
        if(name==='soulband-saved-local-auth'||name.startsWith('milk-gift:')||name.startsWith('soulband-seen-achievements:')||name.startsWith('soulband-invasion-alert:'))
          localStorage.removeItem(name);
      }
      seenInvasions.clear();
      setTimeout(()=>window.location.reload(),120);
      return res;
    },'已重置为初次打开状态，即将重新进入引导…');
  }
  if(action==='reset_all'&&!window.confirm('确认重置全部成长进度？将清除伙伴、经验、新手任务进度、奖励记录和已装备称号，操作无法撤销。'))return;
  return act(()=>api('/growth/dev/cheat','POST',{action,key:key||null}),
    action==='reset_all'?'已重置全部成长进度':'伙伴成长已更新');
});

function settings(){
  const s=ui.state,host=s.identity?.local_demo;
  const id=ui.page==='settings'?ui.settingsSection||'personal':ui.page;
  if(id==='activity')return heading('寝室动态','',button('返回寝室','to-overview','secondary small'))+
    `<section class="panel">${events(30)}</section>`;
  const groups=[
    ['我的设置',[['personal','个人与通知','bell'],['account','账号与存档','shield']]],
    ['寝室管理',[['connection','寝室联机','users'],['models','模型与存储','spark'],['advanced','高级设置','settings']]]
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
    account:()=>cloudAccountCard(host),
    connection:()=>`${ui.tour==='connection'&&ui.lesson>=0?practicePanel():''}${netConnectPanel(host,s)}`,
    models:()=>'<div class="settings-caption">模型与存储</div>'+modelPanel(),
    advanced:()=>`<div class="settings-grid">
      ${s.identity?.edition==='developer'||s.clock.mode!=='real'?`<section class="panel"><div class="panel-title">寝室时间</div>
        ${s.clock.mode==='real'?'<p>使用北京时间，值日和提醒会按实际时间运行。</p>':
        `<p>正在使用模拟时间，值日和提醒可能与实际时间不符。</p>${host?button('恢复北京时间','use-clock'):'请联系房主切换。'}`}
        ${s.identity.edition==='developer'?`<details id="clock-tools"><summary>模拟日期与时间</summary>${clockPanel()}</details>`:''}
      </section>`:''}
      ${s.identity.edition==='developer'?`<section class="panel"><div class="panel-title">本机身份</div>
        <label for="identity-select">当前成员</label>
        ${memberPicker()}
        <p class="fineprint">本机可切换成员并以该身份操作。切换后会关闭当前聊天。</p>
        <details id="seat-tools"><summary>同机演示</summary><div class="seat-links">${s.members.map(m=>`<a class="btn small secondary" href="/?seat=${encodeURIComponent(m.id)}" target="_blank" rel="noopener">${esc(m.name)}</a>`).join('')}</div>
        </details></section>`:''}
      ${host?`<section class="panel"><div class="panel-title">数据备份与恢复</div>
        <div class="inline-actions">
          <button type="button" class="btn small secondary" data-action="export-backup">导出寝室备份</button>
          <button type="button" class="btn small secondary" data-action="import-backup">从备份恢复</button>
        </div>
        <input id="backup-import-file" type="file" accept=".sqlite3,.db" hidden>
      </section>`:''}
      ${s.identity?.edition==='developer'&&host
        ?devCheatPanel(s.identity.growth?.characters||[]):''}</div>`
  };
  return heading('设置')+`<div class="settings-layout">
    <nav class="settings-menu" aria-label="设置分类">${tabs}</nav>
    <div class="settings-body">${(views[id]||views.personal)()}</div></div>`;
}

document.addEventListener('click',event=>{
  const exp=event.target.closest('[data-action="export-backup"]');
  if(exp){
    event.preventDefault();
    const a=document.createElement('a');
    a.href='/api/admin/backup/export';
    a.download='';
    document.body.appendChild(a);
    a.click();
    a.remove();
    toast('正在导出寝室备份文件…');
    return;
  }
  const imp=event.target.closest('[data-action="import-backup"]');
  if(imp){
    event.preventDefault();
    const input=document.getElementById('backup-import-file');
    if(input){input.value='';input.click();}
    return;
  }
  const replay=event.target.closest('[data-action="replay-hidden-boss"]');
  if(replay){
    event.preventDefault();
    ui.bookOpen=false;
    updateGuide();
    openBossBattle();
    return;
  }
  const alarmNew=event.target.closest('[data-action="alarm-new"]');
  if(alarmNew){event.preventDefault();openAlarmModal();return;}
  const alarmToggle=event.target.closest('[data-action="alarm-toggle"]');
  if(alarmToggle){
    event.preventDefault();
    const id=alarmToggle.dataset.id,enabled=alarmToggle.dataset.enabled==='1';
    act(()=>api('/covenant-alarms/'+encodeURIComponent(id)+'/toggle','PATCH',{enabled}),enabled?'已开启该定时提醒':'已关闭该定时提醒');
    return;
  }
  const alarmDel=event.target.closest('[data-action="alarm-delete"]');
  if(alarmDel){
    event.preventDefault();
    if(!window.confirm('确认删除这条公约定时广播提醒吗？'))return;
    act(()=>api('/covenant-alarms/'+encodeURIComponent(alarmDel.dataset.id),'DELETE'),'已删除该定时提醒');
    return;
  }
  const netTab=event.target.closest('[data-action="net-tab"]');
  if(netTab){
    event.preventDefault();
    cloudUi.netTab=netTab.dataset.tab==='lan'?'lan':'cloud';
    render();
    return;
  }
  const goAcc=event.target.closest('[data-action="go-cloud-account"]');
  if(goAcc){
    event.preventDefault();
    ui.page='settings';ui.settingsSection='account';render();
    return;
  }
  const welcomeJoin=event.target.closest('[data-action="welcome-join-cloud"],[data-action="welcome-join-lan"]');
  if(welcomeJoin){
    event.preventDefault();
    const isCloud=welcomeJoin.dataset.action==='welcome-join-cloud';
    act(async()=>{
      if(ui.state?.room_setup_pending){
        await api('/room/setup','PUT',{member_count:Math.max(2,ui.state?.members?.length||2)});
      }
      ui.skipModelSetup=true;
      cloudUi.netTab=isCloud?'cloud':'lan';
      if(isCloud){
        if(!cloudUi.loaded)await loadCloudStatus();
        if(cloudUi.linked){
          ui.page='connection';
        }else{
          ui.page='settings';
          ui.settingsSection='account';
        }
      }else{
        ui.page='connection';
        loadConnection();
      }
    },isCloud?(cloudUi.linked?'请输入室友发来的 6 位寝室房间号加入。':'请先登录或注册云端账号，再输入 6 位房间号加入寝室。'):'已切换到局域网联机，点击「加入其他局域网寝室」即可粘贴邀请加入。');
    return;
  }
  const skipModel=event.target.closest('[data-action="skip-model-setup"]');
  if(skipModel){
    event.preventDefault();
    ui.skipModelSetup=true;
    ui.page='overview';
    render();
    toast('已进入宿伴，后续可随时在「设置 → 模型与存储」配置大模型。');
    return;
  }
  const onboardConn=event.target.closest('[data-action="onboarding-to-connection"]');
  if(onboardConn){
    event.preventDefault();
    ui.skipModelSetup=true;
    cloudUi.netTab='cloud';
    ui.page='connection';
    render();
    loadConnection();
    return;
  }
  const cloudBtn=event.target.closest('[data-action^="cloud-"]');
  if(cloudBtn){
    event.preventDefault();
    handleCloudAction(cloudBtn.dataset.action);
    return;
  }
});

const cloudUi={loaded:false,linked:false,busy:false,netTab:'cloud',base_url:'https://8.148.77.1:8766',username:'',member_name:'',last_sync_at:0,room:null,roomLoading:false,roomErr:'',roomAuthExpired:false,err:''};
async function loadCloudRoom(){
  if(!cloudUi.linked)return;
  cloudUi.roomLoading=true;
  cloudUi.roomErr='';
  cloudUi.roomAuthExpired=false;
  render();
  try{
    const r=await fetch('/api/cloud-link/room');
    const data=await r.json().catch(()=>({}));
    if(r.ok){
      cloudUi.room=data;
      cloudUi.roomErr='';
      cloudUi.roomAuthExpired=false;
      if(typeof refresh==='function')refresh(true).catch(()=>{});
    }else if(r.status===401){
      cloudUi.room=null;
      cloudUi.roomAuthExpired=true;
      cloudUi.roomErr=data.detail||'云端账号登录已失效，请重新登录云端账号';
    }else{
      cloudUi.room=null;
      cloudUi.roomErr=data.detail||('读取云端寝室失败（HTTP '+r.status+'）');
    }
  }catch(e){
    cloudUi.room=null;
    cloudUi.roomErr='读取云端寝室失败：'+String(e?.message||e||'网络异常');
  }finally{
    cloudUi.roomLoading=false;
    render();
  }
}
async function loadCloudStatus(){
  if(cloudUi.loaded||cloudUi.busy)return;
  cloudUi.loaded=true;
  try{
    const r=await fetch('/api/cloud-link/status');
    if(r.ok){
      const d=await r.json();
      Object.assign(cloudUi,{linked:!!d.linked,base_url:d.base_url||d.default_base||'https://8.148.77.1:8766',username:d.username||'',member_name:d.member_name||'',last_sync_at:d.last_sync_at||0,relay_active:!!d.relay_active,relay_model:d.relay_model||'',relay_error:d.relay_error||'',err:''});
      render();
      if(cloudUi.linked)loadCloudRoom();
    }
  }catch(_){}
}
function cloudAccountCard(host){
  if(!host)return '<section class="panel"><div class="panel-title">账号与云端存档</div><p class="fineprint">请在宿伴本机端管理云端账号与存档同步。</p></section>';
  if(!cloudUi.loaded)setTimeout(loadCloudStatus,0);
  const ts=cloudUi.last_sync_at?new Date(cloudUi.last_sync_at*1000).toLocaleString('zh-CN',{hour12:false}):'尚未同步';
  if(cloudUi.linked){
    return `<section class="panel">
      <div class="panel-title">账号与云端存档 <span class="badge" style="margin-left:8px;background:#dff0d8;color:#205a49">已登录 · ${esc(cloudUi.username)}</span></div>
      <p class="fineprint">个人存档（昵称、头像、宠物等级与成就称号）按账号独立保存，支持本地与云端手动确认互相同步；已加入的云端寝室（待办、记账、公约、定时广播与成员列表）由云端实时自动同步，互不冲突。</p>
      <p class="fineprint">最近同步：${esc(ts)}</p>
      ${cloudUi.relay_active?`<p class="fineprint" style="color:#205a49;margin-top:4px">✦ 本地大模型中继在线：手机端可通过云端直接调用本机 Ollama（<code>${esc(cloudUi.relay_model)}</code>）</p>`:(ui.state?.mode==='ollama'?`<p class="fineprint" style="color:#795013;margin-top:4px">本地模型中继待命：${esc(cloudUi.relay_error||'正在连接云端中继…')}</p>`:`<p class="fineprint" style="margin-top:4px">提示：在「模型与存储」切换为本地 Ollama 后，手机端即可自动通过云端免费调用本机模型。</p>`)}
      <div class="inline-actions" style="margin-top:10px">
        <button type="button" class="btn small" data-action="cloud-push" ${cloudUi.busy?'disabled':''}>${cloudUi.busy?'处理中…':'本地同步到云端'}</button>
        <button type="button" class="btn small secondary" data-action="cloud-pull" ${cloudUi.busy?'disabled':''}>云端覆盖本地存档</button>
        <button type="button" class="btn small secondary" data-action="cloud-logout" ${cloudUi.busy?'disabled':''}>退出账号（切回纯离线）</button>
      </div>
      ${cloudUi.err?`<p class="fineprint" style="color:#b43a3a;margin-top:6px">${esc(cloudUi.err)}</p>`:''}
    </section>`;
  }
  return `<section class="panel">
    <div class="panel-title">账号与云端存档 <span class="badge" style="margin-left:8px;background:#fff4cc;color:#6c5310">当前离线本地模式</span></div>
    <p class="fineprint">登录或注册账号后，可启用本地/云端双存档同步，并可在「寝室管理 → 寝室联机」中通过 6 位房间号加入或创建云端寝室。</p>
    <div style="display:grid;gap:8px;margin-top:10px;max-width:460px">
      <input id="cloud-user" type="text" value="${esc(cloudUi.username)}" placeholder="账号（1-20 个字符）">
      <input id="cloud-pass" type="password" placeholder="密码（6 位以上）">
      <input id="cloud-nick" type="text" placeholder="昵称（注册新账号时选填）">
      <div class="inline-actions">
        <button type="button" class="btn small" data-action="cloud-login" ${cloudUi.busy?'disabled':''}>${cloudUi.busy?'处理中…':'登录云端账号'}</button>
        <button type="button" class="btn small secondary" data-action="cloud-register" ${cloudUi.busy?'disabled':''}>注册新账号</button>
      </div>
    </div>
    ${cloudUi.err?`<p class="fineprint" style="color:#b43a3a;margin-top:6px">${esc(cloudUi.err)}</p>`:''}
  </section>`;
}
function cloudRoomBox(){
  if(!cloudUi.linked){
    return `<div style="margin-top:10px;padding:14px;border-radius:14px;background:#fffbf0;border:1px solid #efe2b8">
      <strong style="color:#164638">请先登录账号再使用云端寝室</strong>
      <p class="fineprint" style="margin:6px 0 10px">账号与联机已分开管理：登录你的云端账号后，即可在这里创建寝室生成 6 位房间号，或直接输入室友房间号加入。</p>
      <button type="button" class="btn small" data-action="go-cloud-account">前往「账号与存档」登录</button>
    </div>`;
  }
  const rm=cloudUi.room;
  if(cloudUi.roomAuthExpired){
    return `<div style="margin-top:10px;padding:14px;border-radius:14px;background:#fffbf0;border:1px solid #efe2b8">
      <strong style="color:#8a4f08">云端登录凭据已失效，请重新登录</strong>
      <p class="fineprint" style="margin:6px 0 10px">${esc(cloudUi.roomErr||'你的云端登录已过期，重新登录后即可正常查看或创建寝室房间号（本地存档不会丢失）。')}</p>
      <div class="inline-actions">
        <button type="button" class="btn small" data-action="cloud-relogin" ${cloudUi.busy?'disabled':''}>前往重新登录</button>
        <button type="button" class="btn small secondary" data-action="cloud-room-retry" ${cloudUi.roomLoading?'disabled':''}>重试读取</button>
      </div>
    </div>`;
  }
  if(cloudUi.roomErr){
    return `<div style="margin-top:10px;padding:14px;border-radius:14px;background:#fff5f5;border:1px solid #f0c9c9">
      <strong style="color:#9e2a2a">暂时无法读取云端寝室信息</strong>
      <p class="fineprint" style="margin:6px 0 10px;color:#9e2a2a">${esc(cloudUi.roomErr)}</p>
      <button type="button" class="btn small secondary" data-action="cloud-room-retry" ${cloudUi.roomLoading?'disabled':''}>重试读取</button>
    </div>`;
  }
  if(!rm){
    return cloudUi.roomLoading
      ? '<p class="fineprint" style="margin-top:10px">正在读取云端寝室信息…</p>'
      : `<div style="margin-top:10px;display:flex;align-items:center;gap:10px"><span class="fineprint">尚未获取到云端寝室状态</span><button type="button" class="btn small secondary" data-action="cloud-room-retry">刷新寝室信息</button></div>`;
  }
  if(rm.in_room){
    const members=(rm.members||[]).map((m,idx)=>`<span class="tag" style="background:#f5f8f2;color:#1d4d3e;border:1px solid #d9e6dc">${idx+1}. ${esc(m.name)}${m.is_owner?'（房主）':''}${m.title?' · ✦'+esc(m.title):''}</span>`).join(' ');
    const codeHtml=rm.is_owner&&rm.room_code
      ? `<div style="margin-top:8px;padding:10px 12px;border-radius:12px;background:#fff8dc;border:1px solid #ecd580;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <div><small style="color:#795013;display:block">寝室房间号（仅房主可见，发给室友即可直接加入）</small><strong style="font-size:20px;letter-spacing:3px;color:#164638">${esc(rm.room_code)}</strong></div>
          <div class="inline-actions">
            <button type="button" class="btn small" data-action="cloud-room-copy" data-code="${esc(rm.room_code)}">复制房间号</button>
            <button type="button" class="btn small secondary" data-action="cloud-room-reset" ${cloudUi.busy?'disabled':''}>重置房间号</button>
          </div>
        </div>`
      : `<p class="fineprint" style="margin-top:6px">你已加入「${esc(rm.room_name)}」（寝室房间号仅房主可见）。</p>`;
    return `<div style="margin-top:12px;padding:12px;border-radius:14px;background:#f8fbf8;border:1px solid #dce8df">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
        <strong style="color:#164638">当前云端寝室：${esc(rm.room_name)}</strong>
        <button type="button" class="btn small secondary" data-action="cloud-room-leave" ${cloudUi.busy?'disabled':''}>退出当前寝室</button>
      </div>
      ${codeHtml}
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${members||'<span class="fineprint">暂无成员</span>'}</div>
      <div style="display:grid;gap:8px;margin-top:10px;grid-template-columns:1fr auto;max-width:460px">
        <input id="cloud-join-code" type="text" maxlength="12" placeholder="输入其他寝室房间号以切换加入">
        <button type="button" class="btn small secondary" data-action="cloud-room-join" ${cloudUi.busy?'disabled':''}>加入其他寝室</button>
      </div>
      <div style="display:grid;gap:8px;margin-top:6px;grid-template-columns:1fr auto;max-width:460px">
        <input id="cloud-create-name" type="text" maxlength="24" placeholder="新寝室名称（创建将先退出当前寝室）">
        <button type="button" class="btn small secondary" data-action="cloud-room-create" ${cloudUi.busy?'disabled':''}>创建新寝室</button>
      </div>
    </div>`;
  }
  return `<div style="margin-top:12px;padding:12px;border-radius:14px;background:#f8fbf8;border:1px solid #dce8df">
    <strong style="color:#164638">云端寝室房间</strong>
    <p class="fineprint" style="margin:4px 0 8px">创建寝室可获得独一无二的「寝室房间号」（仅房主可见）；或直接输入室友发来的 6 位房间号加入，无需填写服务器地址。</p>
    <div style="display:grid;gap:8px;grid-template-columns:1fr auto;max-width:460px">
      <input id="cloud-join-code" type="text" maxlength="12" placeholder="输入 6 位寝室房间号（如 7K9M2A）">
      <button type="button" class="btn small" data-action="cloud-room-join" ${cloudUi.busy?'disabled':''}>加入寝室</button>
    </div>
    <div style="display:grid;gap:8px;margin-top:8px;grid-template-columns:1fr auto;max-width:460px">
      <input id="cloud-create-name" type="text" maxlength="24" value="${esc(ui.state.room_name||'我们的寝室')}" placeholder="输入新寝室名称">
      <button type="button" class="btn small secondary" data-action="cloud-room-create" ${cloudUi.busy?'disabled':''}>创建寝室</button>
    </div>
  </div>`;
}
function netConnectPanel(host,s){
  if(host&&!cloudUi.loaded)setTimeout(loadCloudStatus,0);
  const isCloud=cloudUi.netTab!=='lan';
  const seg=`<div role="tablist" aria-label="联机方式切换" style="display:grid;grid-template-columns:1fr 1fr;gap:0;padding:4px;border-radius:14px;background:#eef3ec;border:1px solid #d5e2d8;margin-bottom:14px">
    <button type="button" role="tab" aria-selected="${isCloud}" data-action="net-tab" data-tab="cloud" style="border:0;border-radius:10px;padding:10px 14px;font-size:14px;font-weight:700;cursor:pointer;background:${isCloud?'#1b5c49':'transparent'};color:${isCloud?'#fff':'#2b5548'}">☁️ 云端服务器（推荐）</button>
    <button type="button" role="tab" aria-selected="${!isCloud}" data-action="net-tab" data-tab="lan" style="border:0;border-radius:10px;padding:10px 14px;font-size:14px;font-weight:700;cursor:pointer;background:${!isCloud?'#1b5c49':'transparent'};color:${!isCloud?'#fff':'#2b5548'}">📡 局域网联机（同 Wi-Fi）</button>
  </div>`;
  if(isCloud){
    return `<section class="panel">${seg}
      <p class="fineprint">跨网络互通，无需同 Wi-Fi，默认连接宿伴云端服务器，输入 6 位房间号即可加入寝室。</p>
      ${cloudRoomBox()}
      <details style="margin-top:12px;font-size:12px;color:#637672"><summary style="cursor:pointer">高级：云端服务器地址（默认已配置）</summary>
        <input id="cloud-base" type="text" value="${esc(cloudUi.base_url)}" style="margin-top:6px;max-width:460px" placeholder="https://8.148.77.1:8766">
      </details>
      ${cloudUi.err?`<p class="fineprint" style="color:#b43a3a;margin-top:6px">${esc(cloudUi.err)}</p>`:''}
    </section>`;
  }
  return `<section class="panel">${seg}
    <p class="fineprint" style="margin-bottom:10px">无需云端服务器，室友连接同一宿舍 Wi-Fi 后，填写房主电脑的局域网地址与 10 位配对码即可直接联机。</p>
  </section>${connectionPage(true,memberSettings(s))}`;
}
async function copyPlainText(text){
  const value=String(text||'');
  if(!value)return false;
  if(window.qt&&window.QWebChannel){
    try{
      const ok=await new Promise(resolve=>{
        const timer=setTimeout(()=>resolve(false),1500);
        try{
          new QWebChannel(qt.webChannelTransport,channel=>{
            const chooser=channel?.objects?.cacheChooser;
            if(!chooser||typeof chooser.copyText!=='function'){clearTimeout(timer);resolve(false);return;}
            chooser.copyText(value,res=>{clearTimeout(timer);resolve(res!==false);});
          });
        }catch(_){clearTimeout(timer);resolve(false);}
      });
      if(ok)return true;
    }catch(_){}
  }
  if(navigator.clipboard&&typeof navigator.clipboard.writeText==='function'){
    try{await navigator.clipboard.writeText(value);return true;}catch(_){}
  }
  try{
    const ta=document.createElement('textarea');
    ta.value=value;
    ta.setAttribute('readonly','');
    ta.style.cssText='position:fixed;left:-9999px;top:0;opacity:0';
    document.body.appendChild(ta);
    ta.focus();ta.select();
    const ok=document.execCommand('copy');
    ta.remove();
    if(ok)return true;
  }catch(_){}
  return false;
}
async function handleCloudAction(action){
  if(cloudUi.busy)return;
  if(action==='cloud-room-copy'){
    const code=cloudUi.room?.room_code||'';
    if(!code)return;
    const ok=await copyPlainText(code);
    if(ok){
      toast('已复制寝室房间号：'+code);
      const btn=document.querySelector('[data-action="cloud-room-copy"]');
      if(btn){
        const old=btn.textContent;
        btn.textContent='已复制 ✓';
        setTimeout(()=>{if(btn.isConnected&&btn.textContent==='已复制 ✓')btn.textContent=old;},1600);
      }
    }else{
      toast('自动复制受限，请手动选中房间号：'+code,true);
    }
    return;
  }
  if(action==='cloud-room-retry'){
    loadCloudRoom();
    return;
  }
  if(action==='cloud-relogin'){
    const prevUser=cloudUi.username;
    cloudUi.busy=true;cloudUi.err='';render();
    try{await fetch('/api/cloud-link/logout',{method:'POST'});}catch(_){}
    cloudUi.linked=false;cloudUi.last_sync_at=0;cloudUi.room=null;cloudUi.roomErr='';cloudUi.roomAuthExpired=false;cloudUi.username=prevUser;cloudUi.busy=false;
    ui.settingsTab='account';ui.page='settings';render();
    toast('请输入密码重新登录云端账号');
    return;
  }
  if(action==='cloud-push'&&!window.confirm('确认将当前电脑本地存档上传为该账号的云端存档吗？云端原有存档将被本机数据覆盖。'))return;
  if(action==='cloud-pull'&&!window.confirm('确认用该账号的云端存档覆盖当前电脑本地存档吗？本机尚未上传的数据将被替换。'))return;
  if(action==='cloud-room-create'&&cloudUi.room?.in_room&&!window.confirm('你当前已在寝室「'+cloudUi.room.room_name+'」中，创建新寝室必须先退出当前寝室。确认继续？'))return;
  if(action==='cloud-room-join'&&cloudUi.room?.in_room&&!window.confirm('加入新寝室将先退出当前寝室「'+cloudUi.room.room_name+'」。确认继续？'))return;
  if(action==='cloud-room-leave'&&!window.confirm('确认退出当前云端寝室吗？（你的个人宠物和成就存档不受影响）'))return;
  if(action==='cloud-room-reset'&&!window.confirm('重置后旧的寝室房间号将立即失效，确认生成新房间号？'))return;
  let body=null;
  if(action==='cloud-login'||action==='cloud-register'){
    const base_url=(document.getElementById('cloud-base')?.value||'').trim()||cloudUi.base_url;
    const username=(document.getElementById('cloud-user')?.value||'').trim();
    const password=document.getElementById('cloud-pass')?.value||'';
    const nickname=(document.getElementById('cloud-nick')?.value||'').trim();
    cloudUi.base_url=base_url;cloudUi.username=username;
    if(!username){cloudUi.err='请输入账号（1-20 个字符）';toast(cloudUi.err);render();return;}
    if(password.length<6){cloudUi.err='密码至少需要 6 位';toast(cloudUi.err);render();return;}
    body={base_url,username,password,nickname};
  }else if(action==='cloud-room-create'){
    const room_name=(document.getElementById('cloud-create-name')?.value||'').trim()||'我们的寝室';
    body={room_name};
  }else if(action==='cloud-room-join'){
    const room_code=(document.getElementById('cloud-join-code')?.value||'').trim();
    if(room_code.length<4){cloudUi.err='请输入有效的寝室房间号';toast(cloudUi.err);render();return;}
    body={room_code};
  }
  cloudUi.busy=true;cloudUi.err='';render();
  try{
    let resp;
    if(action==='cloud-push')resp=await fetch('/api/cloud-link/push',{method:'POST'});
    else if(action==='cloud-pull')resp=await fetch('/api/cloud-link/pull',{method:'POST'});
    else if(action==='cloud-logout')resp=await fetch('/api/cloud-link/logout',{method:'POST'});
    else if(action==='cloud-room-create')resp=await fetch('/api/cloud-link/room/create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    else if(action==='cloud-room-join')resp=await fetch('/api/cloud-link/room/join',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    else if(action==='cloud-room-leave')resp=await fetch('/api/cloud-link/room/leave',{method:'POST'});
    else if(action==='cloud-room-reset')resp=await fetch('/api/cloud-link/room/reset-code',{method:'POST'});
    else{
      const url=action==='cloud-register'?'/api/cloud-link/register':'/api/cloud-link/login';
      resp=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    }
    const data=await resp.json().catch(()=>({}));
    if(!resp.ok)throw new Error(data.detail||('请求失败 HTTP '+resp.status));
    if(action==='cloud-logout'){
      cloudUi.linked=false;cloudUi.last_sync_at=0;cloudUi.room=null;cloudUi.roomErr='';cloudUi.roomAuthExpired=false;toast('已切回纯离线本地模式，个人宠物与成就已保留');
      if(typeof refresh==='function')await refresh(true);
    }else if(action.startsWith('cloud-room-')){
      cloudUi.room=data;cloudUi.roomErr='';cloudUi.roomAuthExpired=false;
      const msg=action==='cloud-room-create'?'已创建云端寝室，专属房间号：'+data.room_code:action==='cloud-room-join'?'已加入寝室「'+data.room_name+'」，待办、公约与账单已自动同步':action==='cloud-room-reset'?'已重置新房间号：'+data.room_code:'已退出当前云端寝室，已保留你的个人宠物与成就';
      toast(msg);
      if(typeof refresh==='function')await refresh(true);
    }else{
      cloudUi.linked=true;
      cloudUi.room=null;cloudUi.roomErr='';cloudUi.roomAuthExpired=false;
      if(data.username)cloudUi.username=data.username;
      if(data.base_url)cloudUi.base_url=data.base_url;
      if(data.synced_at)cloudUi.last_sync_at=data.synced_at;
      const msg=action==='cloud-push'?'已将个人本地存档上传至云端':action==='cloud-pull'?'已用云端个人存档覆盖本地（共享寝室保持实时同步）':'云端账号登录成功，现在可创建或输入房间号加入寝室';
      toast(msg);
      loadCloudRoom();
      if(action==='cloud-pull'&&typeof refresh==='function')await refresh(true);
    }
  }catch(e){
    cloudUi.err=String(e.message||e);
    toast(cloudUi.err);
  }finally{
    cloudUi.busy=false;render();
  }
}
document.addEventListener('change',async event=>{
  if(event.target?.id!=='backup-import-file')return;
  const file=event.target.files?.[0];
  if(!file)return;
  if(!window.confirm(`确认用备份文件「${file.name}」恢复数据？\n恢复前系统会自动备份当前数据，完成后将重新加载页面。`)){
    event.target.value='';
    return;
  }
  try{
    const res=await fetch('/api/admin/backup/import',{
      method:'POST',
      headers:{'Content-Type':'application/octet-stream'},
      body:file
    });
    const data=await res.json().catch(()=>({}));
    if(!res.ok)throw Error(data.detail||'恢复备份失败');
    toast(`已恢复备份（${data.members} 位成员 · ${data.bills} 笔账单），正在刷新…`);
    setTimeout(()=>window.location.reload(),350);
  }catch(err){
    toast(err.message||'恢复备份失败');
  }finally{
    event.target.value='';
  }
});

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

// Preload handbook illustrations while idle so opening the manual never flashes blank.
function warmManual(){
  const growth=ui.state?.identity?.growth;
  const pet=activeManualPet(growth);
  const urls=new Set([pet.art,pet.cover]);
  for(const c of (growth?.characters||[])){
    if(c?.unlocked&&MANUAL_PET_ASSETS[c.key]){
      urls.add(MANUAL_PET_ASSETS[c.key].art);
      urls.add(MANUAL_PET_ASSETS[c.key].cover);
    }
  }
  for(const src of urls){const img=new Image();img.src=src;}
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
  const tasks=[['agreement','制定寝室公约'],['affairs','记账与结清'],['settings','试换头像和昵称'],['connection','体验成员联机（云端/局域网）']];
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
  if(!ui.bookOpen&&invasionAvailable(growth)){
    return `<button class="guide-launch invasion-dock-alert" data-action="invasion-alert" aria-label="紧急警报：神秘AI入侵，点击查看详情" title="${invasionMessage}">
      <span class="invasion-dock-badge" aria-hidden="true">
        <svg viewBox="0 0 64 64" fill="none">
          <path d="M32 7L59 54H5L32 7Z" fill="#ffd84d" stroke="#8b1111" stroke-width="4.5" stroke-linejoin="round"/>
          <path d="M32 23V38" stroke="#8b1111" stroke-width="5.5" stroke-linecap="round"/>
          <circle cx="32" cy="46.5" r="3.4" fill="#8b1111"/>
        </svg>
        <b>紧急支援</b>
      </span></button>`;
  }
  if(!ui.bookOpen)return `<button class="guide-launch ${pending?'new':''}" data-action="starter-open" aria-label="${esc(pet.title)}">${book}</button>`;
  return `<div id="manual-layer" class="manual-layer" role="dialog" aria-modal="true" aria-labelledby="manual-title" tabindex="-1">
    <div id="manual-spread" class="manual-spread">
      <section id="manual-life" class="manual-sheet manual-life">
        <h2 id="manual-title">${esc(pet.title)}</h2>
        <img src="${esc(pet.art)}" alt="${esc(pet.alt)}" decoding="sync">
        ${growthSummary(growth)}
        ${growth?.boss_challenge?.cleared?`<button type="button" class="manual-boss-replay" data-action="replay-hidden-boss">
          <span class="manual-boss-icon" aria-hidden="true">⚔</span>
          <span class="manual-boss-text"><b>隐藏关 · 奶家守卫战</b><small>再次挑战</small></span>
        </button>`:''}
      </section>
      <section id="manual-list" class="manual-sheet manual-list">
        ${manualChecklist(tasks,steps,growth,finished,pet)}
        <button data-action="starter-close" class="manual-close">收起手册</button>
      </section>
    </div>
  </div>`;
}

function manualChecklist(tasks,steps,growth,finished,pet){
  const petName=pet?.name||'奶蛙';
  const sections=[['starter','新手'],['daily','每日'],['weekly','每周']];
  const active=ui.manualSection||'starter';
  const starter=active==='starter';
  const items=starter?tasks.map(([key,title])=>({key,title,done:steps.includes(key),xp:growth?.available?.[key]})):
    (growth?.[active]||[]).map(item=>({...item,title:String(item.title||'').replace(/奶蛙/g,petName)}));
  const next=tasks.find(([key])=>!steps.includes(key));
  const hint=starter?(finished?'全都打勾啦，辛苦了！':`点「${next[1]}」，我陪你一步步试。`):
    (active==='daily'?'每天 00:00 刷新 · 试行期只记进度':'每周一 04:00 刷新');
  return `<div class="manual-index" role="group" aria-label="任务分类">
      ${sections.map(([id,label])=>`<button data-action="manual-section" data-section="${id}" aria-pressed="${active===id}">${label}<span class="manual-read">任务</span></button>`).join('')}
      ${items.length?`<small aria-label="完成进度">${items.filter(item=>item.done).length} / ${items.length}</small>`:''}
    </div>
    <div id="manual-entries" class="manual-entries">${items.length?items.map(item=>manualRow(item,starter)).join(''):`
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
    settings:'<path fill="#f5c0a4" d="M3 10Q2 7 7 7L30 6Q33 6 33 10L32 28 4 29Z"/><path fill="#fffbea" d="M13 9l1-6 9-1 1 7z"/><circle cx="13" cy="16" r="3" fill="#fffbea"/><path d="M8 24q5-10 10 0M22 15h7M22 20h5"/>',
    connection:'<circle cx="11" cy="13" r="4" fill="#a3cfb2"/><circle cx="25" cy="13" r="4" fill="#ffda83"/><path d="M5 27q6-8 12 0M19 27q6-8 12 0M15 13h6"/>'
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
  ],
  connection:[
    ['.practice-mode','宿伴支持两种联机方式：☁️ 云端服务器联机（跨网互通，输入 6 位房间号即可加入）与 📡 局域网联机（同 Wi-Fi 下填地址和配对码直连）。先试着选一种！'],
    ['.field','输入一个示例 6 位房间号（如 7K9M2A）或寝室名称，看看加入寝室需要什么信息。'],
    ['.practice-submit','点「预览联机流程」，模拟一次加入/创建寝室。','预览联机流程'],
    ['.practice-result','确认联机方式与需求项：云端模式只需房间号，局域网模式需房主 IP 与 10 位配对码。','模拟加入寝室']
  ]
};

function practiceNote(){
  const steps=exercises[ui.tour],n=ui.lesson;
  const preview=n===steps.length;
  const navTip=ui.tour==='connection'
    ?((ui.page==='settings'||ui.page==='connection')?'再点左侧菜单里的「寝室联机」。':'先点顶部导航里的「设置」，我们去认识云端和局域网两种联机方式。')
    :`先点导航里的「${pages[ui.tour][0]}」。`;
  const tip=n<0?navTip:preview?ui.preview:steps[n][1];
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
    settings:`<fieldset class="frog-avatars"><legend>我的头像</legend>${avatarChoices(me().avatar).map(([id,label])=>`<label><input type="radio" name="trialAvatar" value="${esc(id)}">${avatar({...me(),avatar:id})}${label}</label>`).join('')}</fieldset>
      <div class="field"><label for="trial-text">我的昵称</label><input id="trial-text" maxlength="20" required></div>`,
    connection:`<fieldset class="practice-mode"><legend>选择联机方式</legend>
      <label><input type="radio" name="trialNet" value="cloud" checked> ☁️ 云端服务器联机（推荐 · 仅需 6 位房间号，支持双存档同步）</label><br>
      <label><input type="radio" name="trialNet" value="lan"> 📡 局域网联机（同 Wi-Fi · 需房主局域网 IP + 10 位配对码）</label></fieldset>
      <div class="field"><label for="trial-text">示例房间号或寝室名称</label><input id="trial-text" maxlength="20" value="7K9M2A" required></div>`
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
  }else if(ui.tour==='connection'){
    const isLan=panel.querySelector('input[name="trialNet"]:checked')?.value==='lan';
    const mode=isLan?'📡 局域网联机（同 Wi-Fi）':'☁️ 云端服务器联机（推荐 · 房间号）';
    const status=final?'已成功加入寝室 · 联机就绪':'联机信息核对';
    body=`<b>${status} · ${mode}</b><p>${isLan?'需要：房主局域网地址 + 10 位配对码':'只需要：6 位寝室房间号（无需填服务器地址）'}</p><p>示例标识：${title}</p>`;
    ui.preview='学会啦！云端账号和存档在「账号与存档」管理，云端/局域网两种联机方式随时可在「寝室联机」顶部左右切换。';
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
window.milkTheme.openGatherNotice=openGatherNotice;
window.milkTheme.bossMove=bossMove;
window.milkTheme.previewInvasionAlert=previewInvasionAlert;
window.milkTheme.bossNext=bossNext;
window.milkTheme.bossAllOut=bossAllOut;
window.milkTheme.runAllOutAttackCutscene=runAllOutAttackCutscene;
window.milkTheme.bossComplete=finishBossBattle;
window.milkTheme.previewAchievement=function(key){
  const items=ui.state?.identity?.achievement_items||[];
  const item=items.find(i=>i.key===key)||{key:key||'warm_home',title:'温暖的家',desc:'已注册账户并创建寝室'};
  achievementQueue.push(item);
  showNextAchievementBanner();
};
