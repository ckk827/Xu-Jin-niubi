/* Presentation only: real data, permissions and operations remain in the existing app. */
const hunterArtwork={
  'mh-overview':'camp-map.svg','mh-inbox':'watch-lantern.svg',
  'mh-agreement':'wirebug-scroll.svg','mh-affairs':'buddy-board.svg',
  'mh-workflows':'dango-talk.svg','mh-private':'cohoot-letter.svg',
  'mh-connection':'silk-bridge.svg','mh-models':'forge-core.svg','mh-settings':'tool-roll.svg',
  'mh-requests':'buddy-board.svg','mh-temporary':'hourglass-permit.svg',
  'mh-records':'trail-record.svg','mh-bills':'coin-ledger.svg','mh-quiet':'quiet-chime.svg',
  'mh-task':'errand-knot.svg','mh-cleaning':'cleaning-cart.svg','mh-cycle':'cycle-wirebugs.svg',
  'mh-delivery':'letter-seal.svg','mh-schedule':'schedule-tags.svg','mh-sensing':'camp-terminal.svg','mh-members':'buddy-roster.svg',
  'mh-seats':'camp-benches.svg','mh-clock':'camp-sundial.svg','mh-controls':'field-controls.svg',
  'mh-phone':'hunter-handset.svg','mh-reed':'reed-pen.svg','mh-truce':'truce-banner.svg',
};
// Titles have one explicit presentation entry. Unknown artwork must never fall back to a line icon.
function hunterTitleIcon(name,size=34){
  const titles={phone:'mh-phone',pc:'mh-sensing',shield:'mh-agreement',chat:'mh-requests',tasks:'mh-affairs',
    wallet:'mh-bills',lock:'mh-private',settings:'mh-settings',seats:'mh-seats',clock:'mh-clock',
    'bell-badge':'mh-inbox',bell:'mh-inbox',sliders:'mh-controls',log:'mh-records',spark:'mh-workflows',
    edit:'mh-reed',calendar:'mh-temporary',flag:'mh-truce',swap:'mh-cycle',errand:'mh-task',timeline:'mh-records'};
  const key=titles[name]||name;
  if(!hunterArtwork[key])throw new Error('标题必须使用已登记的怪猎风格图标：'+name);
  return hunterIcon(key,size,{});
}
function hunterIcon(name,size,original){
  const aliases={grid:'mh-overview',plug:'mh-models',chat:'mh-agreement',tasks:'mh-affairs',table:'mh-workflows',heart:'mh-private',shield:'mh-agreement',errand:'mh-task',timeline:'mh-records',wallet:'mh-bills',calendar:'mh-schedule',log:'mh-records'};
  name=aliases[name]||name;
  if(hunterArtwork[name])return `<img class="hunter-icon" src="/static/hunter-art/${hunterArtwork[name]}" width="${size}" height="${size}" alt="" aria-hidden="true">`;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="square" stroke-linejoin="miter" aria-hidden="true">${original[name]||original.info}</svg>`;
}
function hunterClauseArt(clause){
  let file='errand-knot.svg';const subject=clause.title+' '+clause.text;
  if(clause.kind==='quiet')file='palamute-rest.png';
  else if(/卫生|值日|清洁|轮值/.test(subject))file='palico-chores.svg';
  else if(/账单|费用|分摊|开支/.test(subject))file='coin-ledger.svg';
  else if(/访客|来访/.test(subject))file='cohoot-letter.svg';
  else if(/反复|重复提醒/.test(subject))file='watch-lantern.svg';
  else if(/耳机|外放/.test(subject))file='headset-helm.svg';
  else if(/安静|静音/.test(subject))file='quiet-chime.svg';
  return `<img class="hunter-clause-art" src="/static/hunter-art/${file}" alt="">`;
}
