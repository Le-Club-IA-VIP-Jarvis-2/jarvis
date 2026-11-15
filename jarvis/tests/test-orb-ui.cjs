// Vérifie les décisions de l'interface réelle, sans microphone, réseau ni LLM.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname, '../static/index.html'), 'utf8');
const classification = html.slice(html.indexOf('const LECTURES'), html.indexOf('function setStatus'));
const refresh = html.slice(html.indexOf('function refreshOrb'), html.indexOf('function placeOrb'));
const env = {
  running: true, busy: false, playing: false, playbackPhase: null,
  micActive: false, userSpeechActive: false, userSpeechTimer: null, activeTurn: null, thinkingAfterSearch: false,
  recentToolPhase: null, orbDocked: false, voiceMode: true,
  statusEl: { classList: { contains: () => false } },
  orb: { update: value => { env.actual = value.state; } },
  $: () => ({ dataset: {}, setAttribute() {} }), setStatus() {},
};
vm.createContext(env);
vm.runInContext(classification + refresh, env);
function check(name, props, expected) {
  Object.assign(env, {running:true,busy:false,playing:false,playbackPhase:null,micActive:false,
    activeTurn:null,thinkingAfterSearch:false,recentToolPhase:null,orbDocked:false,userSpeechActive:false}, props);
  vm.runInContext('refreshOrb()', env);
  assert.equal(env.actual, expected, name);
  console.log('OK', name);
}
check('écoute silencieuse = repos', {}, 'idle');
check('voix entrante', {micActive:true}, 'voice');
check('parole reconnue même avec un micro faible', {userSpeechActive:true,busy:true}, 'voice');
check('parole reconnue avec petit orbe', {userSpeechActive:true,orbDocked:true}, 'voice');
check('réponse vocale', {playing:true,playbackPhase:'voice'}, 'voice');
check('réflexion sans outil', {busy:true}, 'thinking');
for (const tool of ['web_search','file_search','Read','Glob','Grep']) {
  check('recherche '+tool, {busy:true,activeTurn:{steps:[{tool,status:'running'}]}}, 'searching');
}
check('recherche de biens', {busy:true,activeTurn:{steps:[{tool:'Bash',label:'python rapprocher.py',status:'running'}]}}, 'searching');
check('création de PDF', {busy:true,activeTurn:{steps:[{tool:'metier',status:'running'}]}}, 'working');
check('après recherche', {busy:true,thinkingAfterSearch:true}, 'thinking');
check('la vraie recherche prime sur une phrase vocale', {busy:true,playing:true,playbackPhase:'voice',activeTurn:{steps:[{tool:'file_search',status:'running'}]}}, 'searching');
check('petit orbe dans la saisie = repos', {busy:true,orbDocked:true}, 'idle');
env.statusEl.classList.contains = name => name === 'error';
check('erreur prioritaire', {busy:true,orbDocked:true}, 'error');
env.statusEl.classList.contains = () => false;
check('session arrêtée = repos', {running:false}, 'idle');

// Rejouer les notifications réelles : une lecture rapide doit être visible,
// puis rendre la main à la réflexion/voix sans délai côté agent.
let now = 0, timerId = 0;
const timers = new Map();
Object.assign(env, {
  searchStartedAt:null, toolPhaseTimer:null, stopPending:false,
  performance:{now:()=>now},
  setTimeout:(fn,ms)=>{const id=++timerId;timers.set(id,{fn,at:now+ms});return id;},
  clearTimeout:id=>timers.delete(id),
  cartes:{onMessage(){}}, renderTurn(){}, jarvisText(){},
});
vm.runInContext(html.slice(html.indexOf('function onServerMessage'), html.indexOf('function send(obj)')), env);
function advance(ms) {
  now += ms;
  for (const [id,timer] of [...timers]) if (timer.at <= now) {timers.delete(id);timer.fn();}
}
function event(kind, tool, stepStatus='running', turnStatus='running') {
  env.message={type:'agent',event:kind,busy:turnStatus==='running',tool_id:'read-db',tool_name:tool,
    turn:{status:turnStatus,steps:tool?[{id:'read-db',tool,status:stepStatus}]:[]}};
  vm.runInContext('onServerMessage(message)',env);
}
for (const tool of ['Read','Glob','Grep','file_search','web_search']) {
  Object.assign(env,{running:true,orbDocked:false,playing:false,micActive:false});
  event('turn_start');
  event('tool_start',tool);
  advance(10);
  event('tool_end',tool,'done');
  assert.equal(env.actual,'searching',tool+' : lecture courte visible');
  advance(1190);
  assert.equal(env.actual,'thinking',tool+' : réflexion après lecture');
}
event('turn_start');event('tool_start','Glob');advance(5);event('tool_end','Glob','done');
Object.assign(env,{playing:true,playbackPhase:'voice'});
event('text_delta');event('turn_done',null,'done','done');
assert.equal(env.actual,'searching','lecture récente visible pendant le début de réponse');
advance(1195);
assert.equal(env.actual,'voice','la voix reprend sans retarder la réponse');
event('turn_start');event('tool_start','Glob');event('tool_end','Glob','done');
event('tool_start','Write');
assert.equal(env.actual,'working','une écriture réelle prime sur une lecture récente');
event('turn_start');event('tool_start','Glob');advance(1500);event('tool_end','Glob','done');
assert.equal(env.actual,'thinking','une recherche déjà visible ne reste pas artificiellement affichée');
event('turn_start');event('tool_start','Glob');event('tool_end','Glob','done');
Object.assign(env,{running:false});vm.runInContext('refreshOrb()',env);
assert.equal(env.actual,'idle','Stop prime sur le signal de recherche');
console.log('OK recherches rapides : visibilité, réflexion, voix et priorité travail/Stop');
Object.assign(env,{running:true,busy:false,playing:false,micActive:false,activeTurn:null,thinkingAfterSearch:false,recentToolPhase:null,orbDocked:false});
vm.runInContext('onServerMessage({type:"speech_activity",active:true})',env);
assert.equal(env.actual,'voice','transcription entrante = voix');
advance(901);
assert.equal(env.actual,'idle','silence après transcription = repos');
vm.runInContext('onServerMessage({type:"speech_activity",active:true})',env);
vm.runInContext('onServerMessage({type:"speech_activity",active:false})',env);
assert.equal(env.actual,'idle','fin de parole = repos');

(async () => {
  global.matchMedia = () => ({matches:false}); global.window = {devicePixelRatio:1};
  const {LivingOrb,ORB_PHASES} = await import('../static/vendor/ai-orb/living-orb.mjs');
  const gradient = {addColorStop(){}};
  const ctx = new Proxy({getTransform:()=>({a:1,d:1,e:0,f:0,b:0,c:0})}, {get: (obj,key) => key in obj ? obj[key] : key.startsWith('create') ? () => gradient : () => {},set:(obj,key,value)=>(obj[key]=value,true)});
  const motions = [];
  const canvas = {getContext:()=>ctx,getBoundingClientRect:()=>({width:240,height:240}),animate:(frames,options)=>{motions.push(options);return {cancel(){}}}};
  const orb = new LivingOrb(canvas,()=>.6,{revision:16});
  assert.equal(orb.supported,true);
  for (const state of Object.keys(ORB_PHASES)) {orb.update({state});orb.draw(.016);assert.equal(orb.phase,state);console.log('OK dessin',state);}
  assert.equal(motions[0].duration,680);
  orb.update({state:'idle'});orb.draw(.016);
  console.log('OK rebond erreur et retour au repos');
})().catch(e=>{console.error(e);process.exitCode=1;});
