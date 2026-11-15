const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../static/index.html'),'utf8');
const begin=html.indexOf('if (withVoice) mic.port.onmessage = (e) => {');
const end=html.indexOf('if (withVoice) player.port.onmessage',begin);
const sent=[],clear=[];let now=0;
const socket={readyState:1,send:m=>sent.push(m)};
const env={withVoice:true,mic:{port:{}},running:true,ws:socket,socket,WebSocket:{OPEN:1},
 inLevel:0,micActive:false,lastMicSound:0,micNoiseFloor:.001,speechFrames:0,bargeNotified:false,
 playing:false,micPreroll:[],playbackPhase:null,player:{port:{postMessage:m=>clear.push(m)}},performance:{now:()=>now},refreshOrb(){}};
vm.createContext(env);vm.runInContext(html.slice(begin,end),env);
function frame(level){now+=80;env.mic.port.onmessage({data:{level,pcm:new ArrayBuffer(4)}});}
frame(.005);assert.equal(env.micActive,true,'voix normale de faible niveau détectée');
for(let i=0;i<5;i++)frame(.0005);
assert.equal(env.micActive,false,'silence = repos');
env.playing=true;
for(let i=0;i<4;i++)frame(.001);
assert.equal(clear.length,0,'bruit faible ne coupe pas la lecture');
for(let i=0;i<3;i++)frame(.02);
assert.deepEqual(clear,['clear']);
assert.ok(sent.some(m=>typeof m==='string'&&JSON.parse(m).type==='speech_start'));
assert.equal(env.playing,false,'lecture coupée avant la réponse du serveur');
console.log('OK micro : voix faible, repos silencieux, coupure locale après 240 ms, bruit rejeté');
