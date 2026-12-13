/* Presentation only: real data, permissions and operations remain in the existing app. */
const codexArtwork={
  'mh-overview':'camp-map.svg','mh-inbox':'watch-lantern.svg',
  'mh-agreement':'wirebug-scroll.svg','mh-affairs':'buddy-board.svg',
  'mh-workflows':'dango-talk.svg','mh-private':'cohoot-letter.svg',
  'mh-connection':'silk-bridge.svg','mh-models':'forge-core.svg','mh-settings':'tool-roll.svg',
  'mh-requests':'buddy-board.svg','mh-temporary':'hourglass-permit.svg',
  'mh-records':'trail-record.svg','mh-bills':'coin-ledger.svg','mh-quiet':'quiet-chime.svg',
  'mh-task':'errand-knot.svg','mh-cleaning':'cleaning-cart.svg','mh-cycle':'cycle-wirebugs.svg',
  'mh-delivery':'letter-seal.svg',
};
function codexIcon(name,size,original){
  if(codexArtwork[name])return `<img class="codex-icon" src="/static/codex-art/${codexArtwork[name]}" width="${size}" height="${size}" alt="" aria-hidden="true">`;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="square" stroke-linejoin="miter" aria-hidden="true">${original[name]||original.info}</svg>`;
}
function codexClauseArt(clause){
  let file='errand-knot.svg';const subject=clause.title+' '+clause.text;
  if(clause.kind==='quiet')file='palamute-rest.png';
  else if(/卫生|值日|清洁|轮值/.test(subject))file='palico-chores.svg';
  else if(/账单|费用|分摊|开支/.test(subject))file='coin-ledger.svg';
  else if(/访客|来访/.test(subject))file='cohoot-letter.svg';
  else if(/反复|重复提醒/.test(subject))file='watch-lantern.svg';
  else if(/耳机|外放/.test(subject))file='headset-helm.svg';
  else if(/安静|静音/.test(subject))file='quiet-chime.svg';
  return `<img class="codex-clause-art" src="/static/codex-art/${file}" alt="">`;
}
