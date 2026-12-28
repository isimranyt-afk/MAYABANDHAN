(()=>{
'use strict';
const $=s=>document.querySelector(s),uid=()=>localStorage.getItem('maya_uid')||'';
let active=null,matchId='',gameKey='',settled=false,boardState=null,turn='you',selected=-1,interval=null,currentPoints=0;

let soundOn=true,audioCtx=null;
function tone(freq=440,duration=.08,type='sine',gain=.035){if(!soundOn)return;try{audioCtx=audioCtx||new (window.AudioContext||window.webkitAudioContext)();if(audioCtx.state==='suspended')audioCtx.resume();const o=audioCtx.createOscillator(),g=audioCtx.createGain();o.type=type;o.frequency.value=freq;g.gain.setValueAtTime(gain,audioCtx.currentTime);g.gain.exponentialRampToValueAtTime(.001,audioCtx.currentTime+duration);o.connect(g);g.connect(audioCtx.destination);o.start();o.stop(audioCtx.currentTime+duration)}catch(e){}}
function sfx(k){if(!soundOn)return;if(k==='roll'){[180,260,340,230,390].forEach((f,i)=>setTimeout(()=>tone(f,.07,'square',.018),i*65))}else if(k==='move')tone(520,.055,'triangle');else if(k==='capture'){tone(190,.14,'sawtooth');setTimeout(()=>tone(110,.16,'sawtooth'),90)}else if(k==='win'){[523,659,784,1046].forEach((f,i)=>setTimeout(()=>tone(f,.18,'triangle'),i*130))}else if(k==='lose'){[392,330,262].forEach((f,i)=>setTimeout(()=>tone(f,.2,'triangle'),i*150))}else tone(420,.07)}
function diceMarkup(id='gameDice'){return '<div class="maya-dice-row"><div id="'+id+'" class="maya-dice">⚀</div><button type="button" id="mayaSoundToggle" class="maya-sound-toggle" aria-label="Toggle sound">🔊</button></div>'}
function soundMarkup(){return '<div class="maya-dice-row"><button type="button" id="mayaSoundToggle" class="maya-sound-toggle" aria-label="Toggle sound">🔊 Sound</button></div>'}
function bindSound(){const b=$('#mayaSoundToggle');if(b)b.onclick=()=>{soundOn=!soundOn;b.textContent=soundOn?'🔊':'🔇';if(soundOn)sfx('tap')}}
function rollAnimated(el,n){return new Promise(resolve=>{const d=$(el);if(!d){resolve(n);return}d.classList.add('rolling');sfx('roll');let i=0;const faces=['⚀','⚁','⚂','⚃','⚄','⚅'],t=setInterval(()=>{d.textContent=faces[Math.floor(Math.random()*6)];if(++i>=10){clearInterval(t);d.textContent=faces[n-1];d.classList.remove('rolling');sfx('tap');resolve(n)}},75)})}
const wait=ms=>new Promise(r=>setTimeout(r,ms));

const names={ludo:'LUDO',solguti:'SOLGUTI',chess:'CHESS',snakes:'SNAKES & LADDERS',carrom:'CARROM',redblack:'RED-BLACK LUCKY 7',ringtoss:'RING TOSS',fairwheel:'চরকি',fairpaan:'লাল পান কালো পান',faircups:'তিন কাপ বল',fairbox:'লাকি বক্স',fairdice:'পাশা ক্লিক'};
function ensure(){let el=$('#mayaGameOverlay');if(el)return el;el=document.createElement('section');el.id='mayaGameOverlay';el.className='maya-game-overlay';el.hidden=true;el.innerHTML='<header class="maya-game-head"><strong id="mayaGameTitle">GAME</strong><button id="mayaGameExit" type="button" aria-label="Exit game">×</button></header><div id="mayaGameBody" class="maya-game-body"></div>';$('#quizModal .quiz-panel').append(el);['click','pointerdown','pointerup','touchstart'].forEach(type=>el.addEventListener(type,e=>e.stopPropagation()));$('#mayaGameExit').onclick=exit;return el}
async function api(path,body){let h={'Content-Type':'application/json'},token=localStorage.getItem('maya_remember_token');if(token)h['X-Maya-Remember']=token;const r=await fetch(path,{method:'POST',credentials:'same-origin',headers:h,body:JSON.stringify(body)});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Error(d.detail||'Could not save game result');return d}
function id(){return 'mg-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,10)}
async function start(key){if(active)return;gameKey=key;matchId=id();settled=false;active=true;const el=ensure();el.hidden=false;$('#mayaGameTitle').textContent=names[key];$('#mayaGameBody').innerHTML='<div class="maya-game-status">গেম খুলছে…</div>';try{const started=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/start',{match_id:matchId,game:key});currentPoints=Number(started.points)||0;renderGame()}catch(e){active=false;el.hidden=true;alert(e.message)}}
function body(html){$('#mayaGameBody').innerHTML=html}
async function finish(result){if(!active||settled)return;settled=true;active=false;clearInterval(interval);try{const d=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/finish',{match_id:matchId,result});$('#mayaGameBody').innerHTML='<div class="maya-game-result">'+(result==='win'?'🏆 YOU WIN!':result==='loss'?'GAME OVER':'DRAW')+'<br><strong>'+(d.awarded_points>0?'+':'')+d.awarded_points+' POINTS</strong><p class="maya-game-note">MAYA ELITE total: '+d.points+' points</p><button class="maya-game-action" id="mayaGameDone">Back to Games</button></div>';$('#mayaGameDone')?.addEventListener('click',closeOverlay);window.dispatchEvent(new Event('maya:game-points-updated'));}catch(e){$('#mayaGameBody').innerHTML='<p>'+e.message+'</p><button class="maya-game-action" id="mayaGameRetry">Retry result</button>';$('#mayaGameRetry')?.addEventListener('click',()=>{settled=false;active=true;finish(result)})}}
function closeOverlay(){clearInterval(interval);ensure().hidden=true;active=false;settled=false;$('#mayaGameBody').replaceChildren()}
async function exit(){if(!active||settled){closeOverlay();return}if($('#mayaGameExitConfirm'))return;const box=document.createElement('div');box.id='mayaGameExitConfirm';box.className='maya-game-confirm-backdrop';box.innerHTML='<div class="maya-game-confirm" role="dialog" aria-modal="true" aria-labelledby="mayaGameConfirmTitle"><strong id="mayaGameConfirmTitle">গেম থেকে বের হবেন?</strong><p>এখন গেম থেকে বেরিয়ে গেলে আপনার ৫০ MAYA ELITE পয়েন্ট কেটে নেওয়া হবে।</p><div><button type="button" id="mayaGameCancelExit">বাতিল</button><button type="button" id="mayaGameOkayExit">OK</button></div></div>';ensure().append(box);$('#mayaGameCancelExit').onclick=()=>box.remove();$('#mayaGameOkayExit').onclick=async()=>{if(!active||settled){box.remove();return}$('#mayaGameOkayExit').disabled=true;await finish('abandon');closeOverlay();const n=$('#quizGameNotice');if(n)n.textContent='Game abandoned · −50 MAYA ELITE points'};$('#mayaGameCancelExit').focus()}
function renderGame(){({ludo:ludo,solguti:solguti,chess:chess,snakes:snakes,carrom:carrom,redblack:redblack,ringtoss:ringtoss,fairwheel:fairMiniGame,fairpaan:fairMiniGame,faircups:fairMiniGame,fairbox:fairMiniGame,fairdice:fairMiniGame}[gameKey]||ludo)()}
function status(t){const e=$('#mayaGameStatus');if(e)e.textContent=t}
function ludo(){
 const colors=['#e64b55','#3988e8'],labels=['YOU','COMPUTER'],start=[0,26];
 const track=[[6,1],[6,2],[6,3],[6,4],[6,5],[5,6],[4,6],[3,6],[2,6],[1,6],[0,6],[0,7],[0,8],[1,8],[2,8],[3,8],[4,8],[5,8],[6,9],[6,10],[6,11],[6,12],[6,13],[6,14],[7,14],[8,14],[8,13],[8,12],[8,11],[8,10],[8,9],[9,8],[10,8],[11,8],[12,8],[13,8],[14,8],[14,7],[14,6],[13,6],[12,6],[11,6],[10,6],[9,6],[8,5],[8,4],[8,3],[8,2],[8,1],[8,0],[7,0],[6,0]];
 const lanes=[[[7,1],[7,2],[7,3],[7,4],[7,5],[7,6]],[[7,13],[7,12],[7,11],[7,10],[7,9],[7,8]]],safe=new Set([0,8,13,21,26,34,39,47]);
 const base=[[[2,2],[4,2],[2,4],[4,4]],[[10,10],[12,10],[10,12],[12,12]]];
 let pieces=Array.from({length:2},()=>Array(1).fill(-1)),turnIdx=0,dice=0,legal=[],sixRun=0,busy=false,ended=false;
 body('<div class="maya-game-status" id="mayaGameStatus">Your turn. Roll the dice. One token per player; no six needed to enter.</div>'+diceMarkup('ludoDice')+'<div class="maya-game-score" id="ludoScore">You 0/1 home · Computer 0/1</div><div id="ludoBoardWrap" class="maya-ludo-wrap"><svg id="ludoSvg" viewBox="0 0 600 600" role="img" aria-label="Two-player Ludo board"></svg></div><button class="maya-game-action" id="ludoRoll">🎲 ROLL DICE</button><p class="maya-game-note">Two players: You vs Computer · One token each · First roll starts play · Capture and finish exactly.</p>');bindSound();
 const svg=$('#ludoSvg'),xy=(r,c)=>[40+c*37.14,40+r*37.14];
 function draw(){let z='<rect width="600" height="600" rx="18" fill="#f6f0df"/>',zones=[{x:18,y:18,c:colors[0]},{x:378,y:378,c:colors[1]}];zones.forEach(a=>{z+='<rect x="'+a.x+'" y="'+a.y+'" width="204" height="204" rx="18" fill="'+a.c+'"/><rect x="'+(a.x+34)+'" y="'+(a.y+34)+'" width="136" height="136" rx="14" fill="#fff" opacity=".94"/>';[[a.x+70,a.y+70],[a.x+134,a.y+70],[a.x+70,a.y+134],[a.x+134,a.y+134]].forEach(([x,y])=>z+='<circle cx="'+x+'" cy="'+y+'" r="19" fill="'+a.c+'" opacity=".7" stroke="#fff" stroke-width="4"/>')});
 track.forEach(([r,c],i)=>{let [x,y]=xy(r,c),fill=safe.has(i)?'#f6d66d':'#fff';if(i===0)fill=colors[0];if(i===26)fill=colors[1];z+='<rect x="'+(x-17)+'" y="'+(y-17)+'" width="34" height="34" rx="5" fill="'+fill+'" stroke="#9b927e"/>';if(safe.has(i))z+='<text x="'+x+'" y="'+(y+7)+'" text-anchor="middle" font-size="18">★</text>'});
 lanes.forEach((lane,p)=>lane.forEach(([r,c])=>{let [x,y]=xy(r,c);z+='<rect x="'+(x-17)+'" y="'+(y-17)+'" width="34" height="34" rx="5" fill="'+colors[p]+'" stroke="#fff" stroke-width="1.5"/>'}));
 z+='<path d="M300 244 L356 300 L300 356 L244 300 Z" fill="#f3d66e" stroke="#8f7b47" stroke-width="2"/><path d="M300 244 L356 300 L300 300 Z" fill="'+colors[0]+'"/><path d="M244 300 L300 300 L300 356 Z" fill="'+colors[1]+'"/><path d="M356 300 L300 300 L300 356 Z" fill="'+colors[1]+'"/>';
 pieces.forEach((arr,p)=>arr.forEach((prog,t)=>{let x,y;if(prog<0)[x,y]=xy(...base[p][t]);else if(prog>=58)[x,y]=[300,300];else if(prog>=52)[x,y]=xy(...lanes[p][prog-52]);else [x,y]=xy(...track[(start[p]+prog)%52]);let same=arr.slice(0,t).filter(v=>v===prog).length;x+=same*5;y+=same*5;let ok=p===0&&legal.includes(t)&&turnIdx===0;z+='<g class="ludo-token" data-token="'+p+':'+t+'" style="cursor:'+(ok?'pointer':'default')+'"><circle cx="'+x+'" cy="'+y+'" r="13" fill="'+colors[p]+'" stroke="'+(ok?'#fff':'#382f27')+'" stroke-width="'+(ok?5:2)+'"/><text x="'+x+'" y="'+(y+5)+'" text-anchor="middle" font-size="12" font-weight="900" fill="#fff">'+(t+1)+'</text></g>'}));svg.innerHTML=z;$('#ludoScore').textContent='You '+pieces[0].filter(v=>v===58).length+'/1 home · Computer '+pieces[1].filter(v=>v===58).length+'/1'}
 function movable(p,d){return pieces[p].map((v,i)=>v<58&&((v<0)||(v>=0&&v+d<=58))?i:-1).filter(i=>i>=0)}
 function next(){turnIdx=(turnIdx+1)%2;dice=0;legal=[];sixRun=0;draw();if(turnIdx===0){status('Your turn. Roll the dice.');$('#ludoRoll').disabled=false}else{status(labels[turnIdx]+' is thinking…');$('#ludoRoll').disabled=true;setTimeout(aiTurn,650)}}
 async function moveToken(p,t,d){busy=true;$('#ludoRoll').disabled=true;let old=pieces[p][t];if(old<0){pieces[p][t]=0;draw();sfx('move');await wait(150);for(let i=1;i<d;i++){pieces[p][t]++;draw();sfx('move');await wait(105)}}else for(let i=0;i<d;i++){pieces[p][t]++;draw();sfx('move');await wait(105)}let prog=pieces[p][t],captured=false;if(prog>=0&&prog<52){let cell=(start[p]+prog)%52;if(!safe.has(cell))for(let q=0;q<2;q++)if(q!==p)pieces[q].forEach((v,k)=>{if(v>=0&&v<52&&(start[q]+v)%52===cell){pieces[q][k]=-1;captured=true}})}if(captured)sfx('capture');draw();if(pieces[p].every(v=>v===58)){ended=true;status(p===0?'🏆 You win Ludo!':'Computer wins Ludo!');sfx(p===0?'win':'lose');finish(p===0?'win':'loss');return}busy=false;if(d===6||captured){if(p===0){status(captured?'Great capture! Roll again.':'You rolled a six. Roll again.');$('#ludoRoll').disabled=false}else{status(labels[p]+' gets another turn…');setTimeout(aiTurn,650)}}else next()}
 function chooseAI(p,d,ms){let best=ms[0],bs=-1e9;for(const t of ms){let v=pieces[p][t],n=v<0?d-1:v+d,sc=n*4+(v<0?90:0)+(n===58?1000:0);if(n<52){let cell=(start[p]+n)%52;if(safe.has(cell))sc+=40;for(let q=0;q<2;q++)if(q!==p&&pieces[q].some(x=>x>=0&&x<52&&(start[q]+x)%52===cell))sc+=260}sc+=Math.random()*3;if(sc>bs){bs=sc;best=t}}return best}
 async function aiTurn(){if(ended||!active||busy)return;busy=true;let p=turnIdx,d=1+Math.floor(Math.random()*6);await rollAnimated('#ludoDice',d);if(!active)return;busy=false;sixRun=d===6?sixRun+1:0;if(sixRun>=3){status(labels[p]+' rolled three sixes. Turn skipped.');await wait(450);next();return}let ms=movable(p,d);if(!ms.length){status(labels[p]+' has no move.');await wait(450);if(d===6){status(labels[p]+' rolls again.');aiTurn();return}next();return}let t=chooseAI(p,d,ms);status(labels[p]+' rolled '+d+' and moved token '+(t+1)+'.');await wait(300);moveToken(p,t,d)}
 $('#ludoRoll').onclick=async()=>{if(busy||ended||turnIdx!==0)return;busy=true;$('#ludoRoll').disabled=true;dice=1+Math.floor(Math.random()*6);await rollAnimated('#ludoDice',dice);if(!active)return;busy=false;sixRun=dice===6?sixRun+1:0;if(sixRun>=3){status('Three sixes! Your turn is skipped.');await wait(450);next();return}legal=movable(0,dice);if(!legal.length){status('No token can move.');await wait(400);if(dice===6){status('You rolled a six. Roll again.');$('#ludoRoll').disabled=false;return}next();return}status('You rolled '+dice+'. Your token is moving automatically…');legal=[];draw();await wait(220);moveToken(0,0,dice)};draw();
}

function solguti(){
 const pts=[],edges=Array.from({length:37},()=>new Set()),add=(x,y)=>{pts.push({x,y});return pts.length-1},grid=[];
 for(let r=0;r<5;r++){grid[r]=[];for(let c=0;c<5;c++)grid[r][c]=add(72+c*54,132+r*50)}
 const top=[add(180,28),add(126,78),add(234,78),add(72,128),add(180,128),add(288,128)],bot=[add(72,338),add(180,338),add(288,338),add(126,388),add(234,388),add(180,438)];
 const edge=(a,b)=>{edges[a].add(b);edges[b].add(a)};
 for(let r=0;r<5;r++)for(let c=0;c<5;c++){if(c<4)edge(grid[r][c],grid[r][c+1]);if(r<4)edge(grid[r][c],grid[r+1][c]);if(r<4&&c<4){if((r+c)%2===0)edge(grid[r][c],grid[r+1][c+1]);else edge(grid[r][c+1],grid[r+1][c])}}
 edge(top[0],top[1]);edge(top[0],top[2]);edge(top[1],top[2]);edge(top[1],top[3]);edge(top[1],top[4]);edge(top[2],top[4]);edge(top[2],top[5]);edge(top[3],top[4]);edge(top[4],top[5]);edge(bot[0],bot[1]);edge(bot[1],bot[2]);edge(bot[0],bot[3]);edge(bot[1],bot[3]);edge(bot[1],bot[4]);edge(bot[2],bot[4]);edge(bot[3],bot[4]);edge(bot[3],bot[5]);edge(bot[4],bot[5]);edge(top[3],grid[0][0]);edge(top[4],grid[0][2]);edge(top[5],grid[0][4]);edge(bot[0],grid[4][0]);edge(bot[1],grid[4][2]);edge(bot[2],grid[4][4]);
 let board=Array(37).fill(null);[...top,...grid[0],...grid[1]].forEach(i=>board[i]='cpu');[...bot,...grid[3],...grid[4]].forEach(i=>board[i]='you');
 let selectedPoint=null,chainPoint=null,thinking=false,capturedYou=0,capturedCpu=0,ended=false;
 body('<div class="maya-game-status" id="mayaGameStatus">Your first move is ready. Select one of your 16 guti, then tap a highlighted point.</div><div class="maya-game-score" id="solScore">You 16 · Computer 16</div>'+soundMarkup()+'<svg id="solSvg" viewBox="0 0 360 460" class="maya-sol-board" aria-label="Traditional 37 point Sholo Guti board"></svg><p class="maya-game-note">Traditional 37-point board · 16 guti each · Move along connected lines or jump an opponent to capture. Continue a capture chain.</p>');bindSound();
 const svg=$('#solSvg');
 function movesFor(b,side,from){let out=[];for(const to of edges[from])if(!b[to])out.push({from,to,capture:null});for(const mid of edges[from])if(b[mid]&&b[mid]!==side)for(const to of edges[mid])if(to!==from&&!b[to]&&pts[to].x-pts[mid].x===pts[mid].x-pts[from].x&&pts[to].y-pts[mid].y===pts[mid].y-pts[from].y)out.push({from,to,capture:mid});return out}
 function allMoves(b,side){let out=[];b.forEach((v,i)=>{if(v===side)out.push(...movesFor(b,side,i))});return out}
 function apply(b,m){let n=b.slice();n[m.to]=n[m.from];n[m.from]=null;if(m.capture)n[m.capture]=null;return n}
 function evaluate(b){let v=0;for(let i=0;i<b.length;i++)if(b[i]){let center=1/(1+Math.abs(pts[i].x-180)+Math.abs(pts[i].y-207));v+=(b[i]==='cpu'?1:-1)*(100+center*15)}v+=(allMoves(b,'cpu').length-allMoves(b,'you').length)*2;return v}
 function bestAI(b){let ms=allMoves(b,'cpu'),best=null,bs=-1e9;for(const m of ms){let n=apply(b,m),v=evaluate(n)+(m.capture?40:0),replies=allMoves(n,'you');if(!replies.length)v+=10000;else{let worst=1e9;for(const r of replies){let nn=apply(n,r),x=evaluate(nn)-(r.capture?45:0);if(x<worst)worst=x}v=v*.35+worst*.65}if(v>bs){bs=v;best=m}}return best}
 function endCheck(){if(capturedCpu>=16||!allMoves(board,'cpu').length){ended=true;status('🏆 You win Sholo Guti!');sfx('win');finish('win');return true}if(capturedYou>=16||!allMoves(board,'you').length){ended=true;status('Computer wins Sholo Guti!');sfx('lose');finish('loss');return true}return false}
 function draw(){let z='<rect x="8" y="8" width="344" height="444" rx="20" fill="#c49a62" stroke="#704b2b" stroke-width="8"/>';edges.forEach((set,i)=>set.forEach(j=>{if(j>i)z+='<line x1="'+pts[i].x+'" y1="'+pts[i].y+'" x2="'+pts[j].x+'" y2="'+pts[j].y+'" stroke="#52391f" stroke-width="3"/>'}));pts.forEach((p,i)=>{z+='<circle cx="'+p.x+'" cy="'+p.y+'" r="17" fill="#76512f" opacity=".16"/>';if(board[i]){let col=board[i]==='you'?'#c8323d':'#171c25';z+='<circle data-point="'+i+'" cx="'+p.x+'" cy="'+p.y+'" r="14" fill="'+col+'" stroke="'+(selectedPoint===i||chainPoint===i?'#ffe36a':'#ead8b4')+'" stroke-width="'+(selectedPoint===i||chainPoint===i?5:2)+'"/>'}else{let activeFrom=chainPoint!==null?chainPoint:selectedPoint,opts=activeFrom===null?[]:movesFor(board,'you',activeFrom);z+='<circle '+(opts.some(m=>m.to===i)?'data-point="'+i+'"':'')+' cx="'+p.x+'" cy="'+p.y+'" r="'+(opts.some(m=>m.to===i)?9:4)+'" fill="'+(opts.some(m=>m.to===i)?'#f6e06b':'#533a25')+'" stroke="#4b3b20" stroke-width="2"/>'}});svg.innerHTML=z;$('#solScore').textContent='You '+(16-capturedYou)+' · Computer '+(16-capturedCpu)}
 function continueAI(from){let opts=movesFor(board,'cpu',from).filter(m=>m.capture);if(!opts.length)return false;let best=opts[0],bs=-1e9;opts.forEach(m=>{let v=evaluate(apply(board,m));if(v>bs){bs=v;best=m}});board=apply(board,best);capturedYou++;sfx('capture');draw();return true}
 async function aiMove(){if(ended||!active)return;thinking=true;status('Computer is thinking strategically…');await wait(450);let m=bestAI(board);if(!m){thinking=false;endCheck();return}board=apply(board,m);if(m.capture){capturedYou++;sfx('capture')}else sfx('move');draw();while(m.capture&&continueAI(m.to)){if(endCheck())return;m={from:m.to,to:m.to,capture:true}}thinking=false;if(endCheck())return;status('Your turn. Select a red guti.')}
 function clickPoint(i){if(thinking||ended)return;if(chainPoint!==null){let m=movesFor(board,'you',chainPoint).find(x=>x.to===i&&x.capture);if(!m)return;board=apply(board,m);capturedCpu++;sfx('capture');draw();if(endCheck())return;let more=movesFor(board,'you',m.to).filter(x=>x.capture);if(more.length){chainPoint=m.to;status('Capture again with the same guti!');draw();return}chainPoint=null;selectedPoint=null;status('Computer is thinking…');aiMove();return}
 if(selectedPoint===null){if(board[i]==='you'){selectedPoint=i;draw()}return}if(board[i]==='you'){selectedPoint=i;draw();return}
 let m=movesFor(board,'you',selectedPoint).find(x=>x.to===i);if(!m)return;board=apply(board,m);selectedPoint=null;if(m.capture){capturedCpu++;sfx('capture')}else sfx('move');draw();if(endCheck())return;let more=m.capture?movesFor(board,'you',m.to).filter(x=>x.capture):[];if(more.length){chainPoint=m.to;status('You captured a guti! Continue jumping with this same guti.');draw();return}status('Computer is thinking…');aiMove()}
 svg.onclick=e=>{let n=e.target.closest('[data-point]');if(n)clickPoint(Number(n.dataset.point))};draw();
}

async function chess(){
 body('<div class="maya-game-status" id="mayaGameStatus">Preparing chess board…</div>'+soundMarkup()+'<div class="maya-game-board chess" id="chessBoard"></div><p class="maya-game-note">Standard chess rules · Computer checks legal replies and chooses tactical moves.</p>');bindSound();
 try{if(!window.Chess){await new Promise((resolve,reject)=>{let sc=document.createElement('script');sc.src='/static/chess.min.js?v=1';sc.onload=resolve;sc.onerror=()=>reject(Error('Chess rules could not load. Check your connection.'));document.head.append(sc)})}
 const game=new window.Chess(),b=$('#chessBoard');let from=null,thinking=false;const val={p:100,n:320,b:330,r:500,q:900,k:20000};
 function evaluate(g){if(g.in_checkmate())return g.turn()==='w'?100000:-100000;let n=0;g.board().forEach((row,r)=>row.forEach((p,c)=>{if(!p)return;let center=3.5-(Math.abs(3.5-r)+Math.abs(3.5-c))/2;n+=(p.color==='b'?1:-1)*(val[p.type]+(p.type==='p'?center*5:center*2))}));if(g.in_check())n+=g.turn()==='w'?22:-22;return n}
 function draw(){b.replaceChildren();game.board().forEach((row,r)=>row.forEach((p,c)=>{let sq=String.fromCharCode(97+c)+(8-r),e=document.createElement('button');e.className='maya-game-cell '+((r+c)%2?'dark':'')+(from===sq?' selected':'');e.textContent=p?({wp:'♙',wr:'♖',wn:'♘',wb:'♗',wq:'♕',wk:'♔',bp:'♟',br:'♜',bn:'♞',bb:'♝',bq:'♛',bk:'♚'}[p.color+p.type]):'';e.onclick=()=>tap(sq);b.append(e)}))}
 function done(){if(game.game_over()){if(game.in_checkmate())finish(game.turn()==='b'?'win':'loss');else finish('draw');return true}return false}
 function computer(){if(!active||thinking)return;thinking=true;status('Computer is thinking…');setTimeout(()=>{let best=null,bs=-1e9;const candidates=game.moves({verbose:true});for(const m of candidates){game.move(m);let score=evaluate(game);if(!game.game_over()){const replies=game.moves({verbose:true});let worst=1e9;for(const r of replies){game.move(r);let v=evaluate(game);if(v<worst)worst=v;game.undo()}score=worst}game.undo();score+=(Math.random()-.5)*.4;if(score>bs){bs=score;best=m}}if(best){game.move(best);sfx(best.captured?'capture':'move')}thinking=false;draw();if(!done())status(game.in_check()?'Check! Your move.':'Your move.')},420)}
 function tap(sq){if(game.turn()!=='w'||thinking||!active)return;if(!from){let p=game.get(sq);if(p&&p.color==='w'){from=sq;draw()}return}let mv=game.move({from,to:sq,promotion:'q'});if(!mv){from=game.get(sq)?.color==='w'?sq:null;draw();return}from=null;sfx(mv.captured?'capture':'move');draw();if(done())return;computer()}
 status('Your move · White');draw();
 }catch(e){status(e.message||'Chess unavailable');$('#mayaGameBody').insertAdjacentHTML('beforeend','<button class="maya-game-action" id="chessRetry">Retry</button>');$('#chessRetry')?.addEventListener('click',chess)}
}

function snakes(){
 let pos=[0,0],busy=false,ended=false;const jumps={3:22,5:8,11:26,20:29,27:1,21:9,17:4,19:7,24:16,32:30,34:12,36:44,48:26,52:71,57:40,62:19,65:85,70:50,75:95,78:58,84:96,91:72,97:78};
 body('<div class="maya-game-status" id="mayaGameStatus">You play first. Reach 100 before the computer.</div>'+diceMarkup('snakesDice')+'<div class="maya-game-board snakes" id="snakesBoard"></div><div class="maya-game-score" id="snakesScore">You 0 · Computer 0</div><button class="maya-game-action" id="snakesRoll">🎲 ROLL DICE</button><p class="maya-game-note">Classic 100-square Snakes &amp; Ladders · Roll a 6 to start · Exact roll to finish.</p>');bindSound();const b=$('#snakesBoard');
 function draw(){b.replaceChildren();for(let row=9;row>=0;row--)for(let col=0;col<10;col++){let n=row%2===0?row*10+col+1:row*10+10-col,e=document.createElement('div');e.className='maya-game-cell '+(row%2?'dark':'');e.textContent=n===pos[0]&&n===pos[1]?'🔴🟡':n===pos[0]?'🔴':n===pos[1]?'🟡':jumps[n]?(jumps[n]>n?'🪜':'🐍'):n;b.append(e)}$('#snakesScore').textContent='You '+pos[0]+' · Computer '+pos[1]}
 async function turn(p){if(busy||ended)return;busy=true;$('#snakesRoll').disabled=true;let d=1+Math.floor(Math.random()*6);await rollAnimated('#snakesDice',d);if(pos[p]===0&&d!==6){status((p===0?'You':'Computer')+' needs a 6 to start.');busy=false;if(p===0){status('No six this turn. Computer is rolling…');setTimeout(()=>turn(1),650)}else{status('Computer did not roll a six. Your turn.');$('#snakesRoll').disabled=false}return}let target=pos[p]+d;if(target<=100){for(let n=pos[p]+1;n<=target;n++){pos[p]=n;draw();sfx('move');await wait(75)}if(jumps[target]){await wait(180);pos[p]=jumps[target];draw();sfx(jumps[target]>target?'win':'lose');status(jumps[target]>target?'Ladder! Climb up!':'Oh no! A snake!')}}if(pos[p]===100){ended=true;status(p===0?'🏆 You win!':'Computer wins!');sfx(p===0?'win':'lose');finish(p===0?'win':'loss');return}busy=false;if(d===6){if(p===0){status('You rolled a six. Roll again!');$('#snakesRoll').disabled=false}else{status('Computer rolled a six. Rolling again…');setTimeout(()=>turn(1),650)}}else if(p===0){status('Computer is rolling…');setTimeout(()=>turn(1),650)}else{status('Your turn. Roll the dice.');$('#snakesRoll').disabled=false}}
 $('#snakesRoll').onclick=()=>turn(0);draw();
}

function carrom(){
 const userColor=Math.random()<.5?'white':'black',computerColor=userColor==='white'?'black':'white',colorName=c=>c==='white'?'White':'Black';
 body('<div class="maya-game-status" id="mayaGameStatus">You are '+colorName(userColor)+'. Computer is '+colorName(computerColor)+'. Pocket all 9 of your coins first to win.</div>'+soundMarkup()+'<canvas id="carromCanvas" width="360" height="360" style="width:min(88vw,360px);aspect-ratio:1;border:10px solid #9b6e3c;border-radius:18px;background:#d9b77e;touch-action:none"></canvas><div class="maya-game-score" id="carromScore"></div><label class="maya-carrom-position">Striker position <input id="carromPosition" type="range" min="48" max="312" value="180" step="1"><span id="carromPositionValue">Center</span></label><p class="maya-game-note">Drag back from the striker to aim. The guide arrow shows the shot direction. White and black sides are assigned randomly; red is the queen. First to pocket all 9 own coins wins.</p>');bindSound();
 const cv=$('#carromCanvas'),ctx=cv.getContext('2d');let coins=[],striker={x:180,y:310,vx:0,vy:0,r:13},score=[0,0],turn=0,drag=null,anim=0,ended=false,pocketedThisShot=false;
 for(let i=0;i<9;i++){let a=i*Math.PI*2/9;coins.push({x:180+Math.cos(a)*22,y:180+Math.sin(a)*22,vx:0,vy:0,r:8,c:'white'})}
 for(let i=0;i<9;i++){let a=i*Math.PI*2/9+Math.PI/9;coins.push({x:180+Math.cos(a)*42,y:180+Math.sin(a)*42,vx:0,vy:0,r:8,c:'black'})}
 coins.push({x:180,y:180,vx:0,vy:0,r:9,c:'red'});const pockets=[[18,18],[342,18],[18,342],[342,342]],sideColor=p=>p===0?userColor:computerColor;
 function scoreText(){const s=$('#carromScore');if(s)s.textContent='You ('+colorName(userColor)+') '+score[0]+'/9 · Computer ('+colorName(computerColor)+') '+score[1]+'/9'}
 function draw(){ctx.clearRect(0,0,360,360);ctx.fillStyle='#d9b77e';ctx.fillRect(0,0,360,360);ctx.strokeStyle='#80552f';ctx.lineWidth=3;ctx.strokeRect(30,30,300,300);ctx.strokeRect(53,53,254,254);ctx.strokeStyle='#a16c3d';ctx.beginPath();ctx.arc(180,180,38,0,Math.PI*2);ctx.stroke();ctx.save();ctx.globalAlpha=.42;ctx.fillStyle='#80552f';ctx.font='900 22px Manrope, sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('M',180,180);ctx.restore();ctx.strokeStyle='#a16c3d';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(48,turn===0?310:50);ctx.lineTo(312,turn===0?310:50);ctx.stroke();pockets.forEach(([x,y])=>{ctx.beginPath();ctx.arc(x,y,15,0,Math.PI*2);ctx.fillStyle='#35251b';ctx.fill()});
  coins.forEach(o=>{ctx.beginPath();ctx.arc(o.x,o.y,o.r,0,Math.PI*2);ctx.fillStyle=o.c==='white'?'#fffaf0':o.c==='black'?'#20232a':'#d92736';ctx.fill();ctx.strokeStyle=o.c==='red'?'#fff':o.c==='white'?'#9b815d':'#eee';ctx.lineWidth=o.c==='red'?2:1.5;ctx.stroke();if(o.c==='red'){ctx.beginPath();ctx.arc(o.x,o.y,3,0,Math.PI*2);ctx.fillStyle='#fff';ctx.fill()}});
  ctx.beginPath();ctx.arc(striker.x,striker.y,striker.r,0,Math.PI*2);ctx.fillStyle=sideColor(turn)==='white'?'#fffaf0':'#20232a';ctx.fill();ctx.strokeStyle='#e7c66e';ctx.lineWidth=3;ctx.stroke();
  if(drag){let dx=striker.x-drag.x,dy=striker.y-drag.y,d=Math.hypot(dx,dy);if(d>2){let ux=dx/d,uy=dy/d,len=Math.min(115,d*2.3),ex=striker.x+ux*len,ey=striker.y+uy*len;ctx.save();ctx.setLineDash([7,5]);ctx.strokeStyle='#f9e6a6';ctx.lineWidth=4.5;ctx.beginPath();ctx.moveTo(striker.x,striker.y);ctx.lineTo(ex,ey);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle='#fff2bd';ctx.beginPath();ctx.moveTo(ex,ey);ctx.lineTo(ex-ux*23-uy*12,ey-uy*23+ux*12);ctx.lineTo(ex-ux*23+uy*12,ey-uy*23-ux*12);ctx.closePath();ctx.fill();ctx.font='900 14px sans-serif';ctx.fillText('AIM',Math.max(35,Math.min(315,ex+5)),Math.max(40,Math.min(320,ey-5)));ctx.restore()}}}
 function finishTurn(){if(ended)return;scoreText();if(score[0]>=9||score[1]>=9){ended=true;let r=score[0]>=9?'win':'loss';status(r==='win'?'🏆 You pocketed all 9 coins! You win carrom!':'Computer pocketed all 9 coins and wins carrom!');sfx(r);finish(r);return}if(pocketedThisShot){pocketedThisShot=false;striker={x:180,y:turn===0?310:50,vx:0,vy:0,r:13};drag=null;draw();if(turn===0)status('You pocketed a coin! Your turn again. Aim and shoot.');else{status('Computer pocketed a coin! Computer shoots again…');setTimeout(aiShot,650)}return}turn=1-turn;pocketedThisShot=false;striker={x:180,y:turn===0?310:50,vx:0,vy:0,r:13};drag=null;draw();if(turn===1){status('Computer ('+colorName(computerColor)+') is aiming…');setTimeout(aiShot,650)}else status('Your turn ('+colorName(userColor)+'). Drag back to aim and release.')}
 function physics(){let objects=[striker,...coins],moving=false;for(let o of objects){o.x+=o.vx;o.y+=o.vy;o.vx*=.993;o.vy*=.993;if(Math.abs(o.vx)<.055)o.vx=0;if(Math.abs(o.vy)<.055)o.vy=0;if(o.vx||o.vy)moving=true;if(o.x<27+o.r||o.x>333-o.r){o.vx*=-.78;o.x=Math.max(27+o.r,Math.min(333-o.r,o.x))}if(o.y<27+o.r||o.y>333-o.r){o.vy*=-.78;o.y=Math.max(27+o.r,Math.min(333-o.r,o.y))}}
  for(let i=0;i<objects.length;i++)for(let j=i+1;j<objects.length;j++){let a=objects[i],b=objects[j],dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy),min=a.r+b.r;if(d<min&&d>0){let nx=dx/d,ny=dy/d,over=min-d;a.x-=nx*over/2;a.y-=ny*over/2;b.x+=nx*over/2;b.y+=ny*over/2;let rel=(a.vx-b.vx)*nx+(a.vy-b.vy)*ny;if(rel>0){a.vx-=rel*nx*.96;b.vx+=rel*nx*.96;a.vy-=rel*ny*.96;b.vy+=rel*ny*.96;sfx('move')}}}
  coins=coins.filter(o=>{if(!pockets.some(([x,y])=>Math.hypot(o.x-x,o.y-y)<28))return true;if(o.c===sideColor(turn)){score[turn]++;pocketedThisShot=true;sfx('capture');return false}if(o.c==='red'){score[turn]++;pocketedThisShot=true;sfx('capture');return false}o.x=180;o.y=180;o.vx=o.vy=0;return true});
  let strikerPocket=pockets.some(([x,y])=>Math.hypot(striker.x-x,striker.y-y)<36);if(strikerPocket){score[turn]=Math.max(0,score[turn]-1);pocketedThisShot=false;striker.x=180;striker.y=turn===0?310:50;striker.vx=striker.vy=0;sfx('lose')}
  draw();if(!moving){cancelAnimationFrame(anim);anim=0;finishTurn()}else anim=requestAnimationFrame(physics)}
 function shoot(vx,vy){if(anim||ended)return;pocketedThisShot=false;striker.vx=vx;striker.vy=vy;sfx('move');anim=requestAnimationFrame(physics)}
 function aiShot(){if(ended||turn!==1)return;let target=null,best=-1e9;for(const coin of coins.filter(c=>c.c===computerColor))for(const [px,py] of pockets){let dx=px-coin.x,dy=py-coin.y,d=Math.hypot(dx,dy);if(d<8)continue;let ux=dx/d,uy=dy/d,hitX=coin.x-ux*24,hitY=coin.y-uy*24,approach=Math.hypot(hitX-striker.x,hitY-striker.y),angle=Math.abs((hitX-striker.x)*uy-(hitY-striker.y)*ux),v=1000-d-approach*.65-angle*2;if(v>best){best=v;target={x:hitX,y:hitY}}}if(!target){let c=coins.find(c=>c.c===computerColor);if(!c){finishTurn();return}target={x:c.x,y:c.y}}let dx=target.x-striker.x,dy=target.y-striker.y,d=Math.hypot(dx,dy)||1;shoot(dx/d*14,dy/d*14)}
 const position=$('#carromPosition'),positionValue=$('#carromPositionValue');function setStrikerX(x){striker.x=Math.max(48,Math.min(312,x));if(position)position.value=String(Math.round(striker.x));if(positionValue)positionValue.textContent=striker.x<125?'Left':striker.x>235?'Right':'Center';draw()}
 if(position)position.oninput=()=>{if(turn!==0||anim||ended)return;setStrikerX(Number(position.value))};
 cv.onpointerdown=e=>{if(turn!==0||anim||ended)return;let r=cv.getBoundingClientRect(),x=(e.clientX-r.left)*360/r.width,y=(e.clientY-r.top)*360/r.height;if(y>275&&y<340&&x>30&&x<330){setStrikerX(x);drag={x,y:striker.y};cv.setPointerCapture(e.pointerId);draw();return}if(Math.hypot(x-striker.x,y-striker.y)<42){drag={x,y};cv.setPointerCapture(e.pointerId);draw()}};
 cv.onpointermove=e=>{if(!drag)return;let r=cv.getBoundingClientRect();drag.x=(e.clientX-r.left)*360/r.width;drag.y=(e.clientY-r.top)*360/r.height;draw()};
 cv.onpointerup=e=>{if(!drag||turn!==0)return;let dx=striker.x-drag.x,dy=striker.y-drag.y;drag=null;let d=Math.hypot(dx,dy);if(d<6){draw();return}let scale=Math.min(18,d*.18)/(d||1);shoot(dx*scale,dy*scale)};
 scoreText();draw();status('You are '+colorName(userColor)+'. Computer is '+colorName(computerColor)+'. Your turn.');
}




async function redblack(){
 let round=0,correct=0,busy=false;
 const labels={red:'লাল পান',black:'কালা পান',seven:'ডাবল সেভেন'};
 body('<div class="maya-game-status" id="mayaGameStatus">প্রতিটি রাউন্ডে লাল পান, কালা পান অথবা সেভেন বেছে নাও। মোট ৫ রাউন্ড।</div><div class="maya-lucky7-score"><span>সঠিক <b id="luckyCorrect">0</b></span><span>রাউন্ড <b id="luckyRound">0/5</b></span></div><div class="maya-lucky7-wheel-wrap"><div class="maya-lucky7-pointer">▼</div><div class="maya-lucky7-wheel" id="luckyWheel"><div class="maya-lucky7-wheel-center">77</div></div></div><div class="maya-lucky7-result" id="luckyResult">চুরকি ঘোরানোর জন্য একটি অপশন বেছে নাও</div><div class="maya-lucky7-choices"><button type="button" data-lucky-choice="red">❤️<b>লাল পান</b></button><button type="button" data-lucky-choice="black">♠️<b>কালা পান</b></button><button type="button" data-lucky-choice="seven">7️⃣<b>সেভেন</b></button></div><p class="maya-game-note">৫টির মধ্যে ৩টি বা তার বেশি সঠিক হলে +৫০ পয়েন্ট। ৩টির কম হলে −৫০ পয়েন্ট। পয়েন্ট তোমার MAYA ELITE লিডারবোর্ডে যোগ হবে।</p>');
 const wheel=$('#luckyWheel'),resultBox=$('#luckyResult');
 const sectors={red:[0,2,4,7,9],black:[1,3,5,8,10],seven:[6,11]};
 const choices=$('.maya-lucky7-choices button');
 function update(){ $('#luckyCorrect').textContent=correct;$('#luckyRound').textContent=round+'/5'; }
 async function choose(choice){
  if(busy||round>=5||!active)return;busy=true;choices.forEach(b=>b.disabled=true);
  const next=round+1;
  resultBox.textContent='চুরকি ঘুরছে…';sfx('roll');
  try{
   const d=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/redblack/round',{match_id:matchId,round:next,choice});
   const options=sectors[d.result]||[0],target=options[Math.floor(Math.random()*options.length)],turns=5+Math.floor(Math.random()*3);
   const rotation=turns*360+(360-target*30-15);
   wheel.style.transform='rotate('+rotation+'deg)';
   await wait(2600);
   round=d.completed; if(d.correct)correct++;
   resultBox.innerHTML=(d.correct?'✅ সঠিক! ':'❌ ভুল! ')+'ফলাফল: <strong>'+labels[d.result]+'</strong>';
   status('তুমি বেছে নিয়েছিলে '+labels[choice]+' · চুরকিতে এসেছে '+labels[d.result]);
   update();sfx(d.correct?'win':'lose');
   if(round===5){
    resultBox.textContent='৫ রাউন্ড শেষ · '+correct+'/5 সঠিক · ফলাফল হিসাব হচ্ছে…';
    const final=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/redblack/finish',{match_id:matchId});
    settled=true;active=false;
    body('<div class="maya-game-result">'+(final.result==='win'?'🏆 YOU WIN!':'GAME OVER')+'<br><strong>'+correct+'/5 সঠিক</strong><br><strong>'+(final.awarded_points>0?'+':'')+final.awarded_points+' POINTS</strong><p class="maya-game-note">MAYA ELITE মোট: '+final.points+' পয়েন্ট</p><button class="maya-game-action" id="mayaGameDone">Back to Games</button></div>');
    $('#mayaGameDone')?.addEventListener('click',closeOverlay);
    window.dispatchEvent(new Event('maya:game-points-updated'));return;
   }
  }catch(e){resultBox.textContent=e.message;status('আবার চেষ্টা করো।');}
  busy=false;choices.forEach(b=>b.disabled=false);
 }
 choices.forEach(b=>b.addEventListener('click',()=>choose(b.dataset.luckyChoice)));
 update();
}


async function ringtoss(){
 let round=0,hits=0,busy=false,finished=false,raf=0,drag=null,last=0,hitValue=0;
 const vals=[15,20,30,50,100],targets=vals.map((v,i)=>({x:0,y:225,r:25,value:v,hit:false}));
 body('<div class="maya-game-status" id="mayaGameStatus">রিংয়ের ওপর আঙুল রেখে নিচের দিকে টেনে ছেড়ে দিন।</div><div class="maya-ring-hud"><span>রিং <b id="ringRound">0/5</b></span><span>লাগানো <b id="ringHits">0</b></span><span>পয়েন্ট <b id="ringPoints">0</b></span></div><div class="maya-ring-stage"><canvas id="ringTossCanvas" aria-label="Ring toss target board"></canvas><div class="maya-ring-hint">রিং ধরে টেনে ছেড়ে দিন</div></div><div class="maya-ring-controls"><button type="button" id="ringThrow" class="maya-game-action" disabled>RING THROW</button><button type="button" id="ringResetAim" class="maya-ring-secondary">আবার লক্ষ্য</button></div><p class="maya-game-note">৫টি রিং · ৩টি বা বেশি লাগলে সব টার্গেটের পয়েন্ট যোগ হবে · ৩টির কম হলে −৫০ পয়েন্ট।</p>');
 const cv=$('#ringTossCanvas'),ctx=cv.getContext('2d',{alpha:false}),throwBtn=$('#ringThrow'),resetBtn=$('#ringResetAim');let W=420,H=600,dpr=1,ring={x:210,y:520,vx:0,vy:0,active:false},aim={x:210,y:450},shotHit=0;
 function resize(){let r=cv.getBoundingClientRect();dpr=Math.min(2,devicePixelRatio||1);W=Math.max(300,r.width);cv.width=W*dpr;cv.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);targets.forEach((t,i)=>t.x=W*(.14+i*.18));ring.x=W/2;draw()}
 function drawRing(x,y,s=1){ctx.save();ctx.translate(x,y);ctx.scale(s,s*.62);ctx.lineWidth=9;ctx.strokeStyle='#f8e5b6';ctx.shadowColor='#0009';ctx.shadowBlur=7;ctx.beginPath();ctx.ellipse(0,0,30,18,0,0,Math.PI*2);ctx.stroke();ctx.lineWidth=2;ctx.strokeStyle='#fff';ctx.beginPath();ctx.ellipse(0,0,30,18,0,0,Math.PI*2);ctx.stroke();ctx.restore()}
 function draw(){ctx.clearRect(0,0,W,H);let g=ctx.createLinearGradient(0,0,0,H);g.addColorStop(0,'#19344f');g.addColorStop(1,'#182637');ctx.fillStyle=g;ctx.fillRect(0,0,W,H);ctx.fillStyle='#47734f';ctx.fillRect(0,180,W,420);ctx.fillStyle='#ad7946';ctx.beginPath();ctx.moveTo(W*.08,205);ctx.lineTo(W*.92,205);ctx.lineTo(W,600);ctx.lineTo(0,600);ctx.fill();ctx.strokeStyle='#f5d89d';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(W*.08,205);ctx.lineTo(W*.92,205);ctx.stroke();
 const colors=['#df4b57','#f5bd39','#3dc29a','#5799e9','#b17be4'];targets.forEach((t,i)=>{ctx.fillStyle='#0005';ctx.beginPath();ctx.ellipse(t.x,t.y+5,25,8,0,0,Math.PI*2);ctx.fill();ctx.fillStyle=colors[i];ctx.beginPath();ctx.roundRect(t.x-17,t.y-49,34,49,8);ctx.fill();ctx.fillStyle='#fff8';ctx.fillRect(t.x-10,t.y-42,6,28);ctx.fillStyle='#f4dfb0';ctx.fillRect(t.x-8,t.y-57,16,9);ctx.fillStyle='#182637';ctx.font='bold 13px system-ui';ctx.textAlign='center';ctx.fillText(t.value,t.x,t.y-20);ctx.strokeStyle=t.hit?'#8bffc0':'#ffebbd';ctx.lineWidth=t.hit?5:2;ctx.beginPath();ctx.ellipse(t.x,t.y,23,9,0,0,Math.PI*2);ctx.stroke();if(t.hit){ctx.fillStyle='#9dffc7';ctx.fillText('HIT',t.x,t.y-67)}});
 if(drag&&!ring.active){ctx.setLineDash([7,6]);ctx.strokeStyle='#fff1c5';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(ring.x,ring.y);ctx.lineTo(aim.x,aim.y);ctx.stroke();ctx.setLineDash([])}
 drawRing(ring.x,ring.y,Math.max(.5,.55+ring.y/H*.5))}
 function hud(total){$('#ringRound').textContent=round+'/5';$('#ringHits').textContent=hits;$('#ringPoints').textContent=total}
 function pos(e){let r=cv.getBoundingClientRect();return{x:(e.clientX-r.left)*W/r.width,y:(e.clientY-r.top)*H/r.height}}
 function down(e){if(busy||finished||round>=5||ring.active)return;let p=pos(e);if(Math.hypot(p.x-ring.x,p.y-ring.y)>85)return;drag=e.pointerId;aim=p;cv.setPointerCapture(e.pointerId);throwBtn.disabled=false;draw()}
 function move(e){if(drag!==e.pointerId)return;aim=pos(e);draw()}
 async function up(e){if(drag!==e.pointerId)return;let p=pos(e);drag=null;launch(ring.x-p.x,p.y-ring.y)}
 async function launch(dx,dy){if(busy||ring.active||finished)return;if(dy<12){status('রিং ছোড়ার জন্য নিচের দিকে টেনে ছাড়ুন।');draw();return}busy=true;throwBtn.disabled=true;resetBtn.disabled=true;round++;shotHit=0;hud(0);ring={x:W/2,y:520,vx:Math.max(-7,Math.min(7,dx*.04)),vy:-Math.max(18,Math.min(22,dy*.055)),active:true};status('রিং ছুটছে…');last=0;cancelAnimationFrame(raf);raf=requestAnimationFrame(tick)}
 function tick(ts){if(!ring.active||!active)return;if(!last)last=ts;let dt=Math.min(2,(ts-last)/16.67);last=ts;ring.x+=ring.vx*dt;ring.y+=ring.vy*dt;ring.vy+=.43*dt;ring.vx*=Math.pow(.994,dt);
  if(!shotHit){for(const t of targets){if(t.hit)continue;if(Math.hypot(ring.x-t.x,ring.y-t.y)<27&&ring.y>t.y-27&&ring.y<t.y+22){shotHit=t.value;t.hit=true;hits++;sfx('capture');status('টার্গেটে লেগেছে! '+t.value+' পয়েন্ট');break}}}
  if(ring.y<100||ring.x<0||ring.x>W||ring.y>H+20||ring.vy>3){ring.active=false}
  draw();if(ring.active){raf=requestAnimationFrame(tick);return}
  ring.active=false;busy=false;resetBtn.disabled=false;throwBtn.disabled=true;recordRound()}
 async function recordRound(){try{const d=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/ringtoss/round',{match_id:matchId,round,hit_value:shotHit});if(round===5){finishGame();return}ring={x:W/2,y:520,vx:0,vy:0,active:false};hud(targets.reduce((s,t)=>s+(t.hit?t.value:0),0));status(shotHit?'রিং লেগেছে। পরের রিং ছুড়ুন।':'রিং লাগেনি। পরের রিং ছুড়ুন।');draw()}catch(e){status(e.message||'রাউন্ড সংরক্ষণ করা যায়নি।');busy=false;resetBtn.disabled=false}}
 async function finishGame(){if(finished)return;finished=true;status('ফলাফল হিসাব হচ্ছে…');try{const d=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/ringtoss/finish',{match_id:matchId});settled=true;active=false;body('<div class="maya-game-result">'+(d.result==='win'?'🏆 GREAT THROW!':'GAME OVER')+'<br><strong>'+d.hits+'/5 রিং লেগেছে</strong><br><strong>'+(d.awarded_points>0?'+':'')+d.awarded_points+' POINTS</strong><p class="maya-game-note">টার্গেট পয়েন্ট: '+d.hit_points+' · MAYA ELITE মোট: '+d.points+'</p><button class="maya-game-action" id="mayaGameDone">Back to Games</button>');$('#mayaGameDone')?.addEventListener('click',closeOverlay);window.dispatchEvent(new Event('maya:game-points-updated'))}catch(e){finished=false;status(e.message+' · আবার চেষ্টা করুন।')}}
 function reset(){if(busy||finished||round>=5)return;ring={x:W/2,y:520,vx:0,vy:0,active:false};throwBtn.disabled=true;resetBtn.disabled=true;status('রিং ধরে টেনে ছেড়ে দিন।');draw()}
 cv.addEventListener('pointerdown',down);cv.addEventListener('pointermove',move);cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',()=>{drag=null;draw()});throwBtn.onclick=()=>{if(drag!==null){let dx=ring.x-aim.x,dy=ring.y-aim.y;drag=null;launch(dx,dy)}};resetBtn.onclick=reset;addEventListener('resize',resize,{passive:true});resize();hud(0);resetBtn.disabled=true;
}


/* Lightweight fairground mini-games: all outcomes and score changes come from the server. */
function fairMiniGame(){
 const FAIR_API_BASE='/api/quiz/';
 const labels={fairwheel:'চরকি',fairpaan:'লাল পান কালো পান',faircups:'তিন কাপ বল',fairbox:'লাকি বক্স',fairdice:'পাশা ক্লিক'};
 let busy=false,choice=null,shuffleDone=false,prepared=false;
 const wheelValues=[0,10,20,50,0,100,5,0];
 const scoreMarkup='<div class="fair-score-card">তোমার মোট পয়েন্ট <strong id="fairTotal">'+currentPoints+'</strong></div>';
 let markup=scoreMarkup+'<div class="maya-game-status" id="fairStatus">একবার খেলো, ফলাফল দেখো!</div><div id="fairSpinner" class="fair-spinner-wrap" hidden><span class="fair-spinner"></span><span>সার্ভার থেকে ফল আসছে…</span></div>';
 if(gameKey==='fairwheel'){
  markup+='<div class="fair-wheel" id="fairWheel"><div class="fair-wheel-labels">'+wheelValues.map((v,i)=>'<span style="transform:rotate('+(i*45)+'deg) translateY(-94px) rotate('+(-i*45)+'deg)">'+v+'</span>').join('')+'</div><div class="fair-wheel-hub">চরকি</div></div><button type="button" class="maya-game-action fair-main-btn" id="fairSpin">🎡 ঘোরাও</button>';
 }else if(gameKey==='fairpaan'){
  markup+='<div class="fair-pots"><button type="button" data-fair-choice="0" class="fair-pot"><span class="fair-pot-lid">🥬</span><b>পাত্র ১</b></button><button type="button" data-fair-choice="1" class="fair-pot"><span class="fair-pot-lid">🥬</span><b>পাত্র ২</b></button></div><p class="maya-game-note">যে পাত্রে লাল পান আছে সেটি বেছে নাও। সঠিক হলে ১০০ পয়েন্ট।</p>';
 }else if(gameKey==='faircups'){
  markup+='<p class="maya-game-note">বলটি কোন কাপের নিচে আছে খুঁজে বের করো। কাপগুলো নড়ছে…</p><div class="fair-cups" id="fairCups">'+[0,1,2].map(i=>'<button type="button" class="fair-cup" data-fair-choice="'+i+'" disabled><span>🥤</span><b>কাপ '+(i+1)+'</b></button>').join('')+'</div><p class="maya-game-note" id="fairCupHint">কাপ বদল হচ্ছে, একটু অপেক্ষা করো…</p>';
 }else if(gameKey==='fairbox'){
  markup+='<p class="maya-game-note">একটি বাক্স বেছে খোলো। ভেতরে ০ থেকে ১০০ পয়েন্ট থাকতে পারে।</p><div class="fair-boxes">'+Array.from({length:9},(_,i)=>'<button type="button" class="fair-box" data-fair-choice="'+i+'" aria-label="বাক্স '+(i+1)+'">🎁<small>'+(i+1)+'</small></button>').join('')+'</div>';
 }else{
  markup+='<p class="maya-game-note">১ থেকে ৬-এর একটি সংখ্যা বেছে নিয়ে পাশা ছুঁড়ো। মিললে ৬০ পয়েন্ট।</p><div class="fair-dice-picks">'+[1,2,3,4,5,6].map(n=>'<button type="button" class="fair-number" data-dice-choice="'+n+'">'+n+'</button>').join('')+'</div><div class="fair-dice-face" id="fairDiceFace">⚀</div><button type="button" class="maya-game-action fair-main-btn" id="fairRoll" disabled>🎲 পাশা ছুঁড়ো</button>';
 }
 body(markup);
 const statusBox=$('#fairStatus'),spinner=$('#fairSpinner');
 function setBusy(on){busy=on;spinner.hidden=!on;$('#mayaGameBody').querySelectorAll('button').forEach(b=>b.disabled=on||b.disabled)}
 function revealResult(d){
  settled=true;active=false;const positive=Number(d.awarded_points)||0;currentPoints=Number(d.points)||currentPoints;
  let title='ফলাফল';
  if(gameKey==='fairwheel')title='চরকিতে এসেছে '+d.value+' পয়েন্ট';
  if(gameKey==='fairpaan')title=(d.correct?'🎉 সঠিক পাত্র! ':'ভুল পাত্র! ')+'লাল পান ছিল '+(Number(d.pot_index)+1)+' নম্বর পাত্রে।';
  if(gameKey==='faircups')title=d.correct?'🎉 বল পেয়েছ!':'বল ছিল '+(Number(d.ball_index)+1)+' নম্বর কাপে।';
  if(gameKey==='fairbox')title='বাক্সে ছিল '+d.value+' পয়েন্ট';
  if(gameKey==='fairdice')title='পাশায় উঠেছে '+d.rolled+(d.correct?' · মিলেছে!':' · মেলেনি।');
  $('#mayaGameBody').innerHTML='<div class="fair-score-card">তোমার মোট পয়েন্ট <strong>'+currentPoints+'</strong></div><div class="maya-fair-result"><strong>'+title+'</strong><b class="fair-award">'+(positive?'+':'')+positive+' পয়েন্ট</b><span>নতুন মোট: '+currentPoints+' পয়েন্ট</span><button type="button" class="maya-game-action" id="mayaGameDone">গেম তালিকায় ফেরত</button></div>';
  $('#mayaGameDone').addEventListener('click',closeOverlay);
  window.dispatchEvent(new Event('maya:game-points-updated'));
 }
 async function play(pick){
  if(busy||settled||!active)return;
  choice=pick;setBusy(true);statusBox.textContent='ফলাফল যাচাই হচ্ছে…';
  try{
   const d=await api(FAIR_API_BASE+encodeURIComponent(uid())+'/game/fair/play',{match_id:matchId,game:gameKey,choice:pick});
   if(gameKey==='fairwheel'){
    const wheel=$('#fairWheel');wheel.style.transform='rotate('+(1440+(360-(Number(d.segment)*45+22.5)))+'deg)';
    await wait(1250);
   }else if(gameKey==='fairpaan'){
    const pots=$('.fair-pots');if(pots){pots.classList.add('fair-reveal');const winner=$('.fair-pot[data-fair-choice="'+d.pot_index+'"]');if(winner)winner.classList.add('fair-pot-correct')}
    await wait(350);
   }else if(gameKey==='faircups'){
    $all('.fair-cup').forEach((b,i)=>{if(i===Number(d.ball_index))b.classList.add('cup-reveal')});
    await wait(350);
   }else if(gameKey==='fairbox'){
    const b=$('.fair-box[data-fair-choice="'+pick+'"]');if(b){b.classList.add('box-open');b.textContent='✨ '+d.value}
    await wait(300);
   }else if(gameKey==='fairdice'){
    const face=$('#fairDiceFace'),faces=['⚀','⚁','⚂','⚃','⚄','⚅'];face.classList.add('rolling');
    await wait(650);face.textContent=faces[Number(d.rolled)-1];face.classList.remove('rolling');
   }
   revealResult(d);
  }catch(e){busy=false;spinner.hidden=true;$('#mayaGameBody').querySelectorAll('button').forEach(b=>b.disabled=false);if(gameKey==='fairdice'&&choice===null)$('#fairRoll').disabled=true;statusBox.textContent=e.message||'আবার চেষ্টা করো।';}
 }
 if(gameKey==='fairwheel')$('#fairSpin').addEventListener('click',()=>play('spin'));
 if(gameKey==='fairpaan')$all('.fair-pot').forEach(b=>b.addEventListener('click',()=>play(Number(b.dataset.fairChoice))));
 if(gameKey==='faircups'){
  // The ball position was generated by the server when the game session started.
  const cups=$all('.fair-cup');cups.forEach((b,i)=>{b.style.animationDelay=(i*90)+'ms';b.classList.add('cup-shuffle')});
  setTimeout(()=>{shuffleDone=true;$('#fairCupHint').textContent='এবার একটি কাপ বেছে নাও।';cups.forEach(b=>b.disabled=false)},2100);
  cups.forEach(b=>b.addEventListener('click',()=>{if(shuffleDone)play(Number(b.dataset.fairChoice))}));
 }
 if(gameKey==='fairbox')$all('.fair-box').forEach(b=>b.addEventListener('click',()=>play(Number(b.dataset.fairChoice))));
 if(gameKey==='fairdice'){
  const nums=$all('.fair-number'),roll=$('#fairRoll');
  nums.forEach(b=>b.addEventListener('click',()=>{if(busy)return;nums.forEach(x=>x.classList.toggle('selected',x===b));choice=Number(b.dataset.diceChoice);roll.disabled=false}));
  roll.addEventListener('click',()=>{if(choice!==null)play(choice)});
 }
}
const $all=s=>Array.from(document.querySelectorAll(s));

document.addEventListener('click',e=>{const g=e.target.closest('[data-maya-game]');if(g){e.preventDefault();start(g.dataset.mayaGame)}});
window.addEventListener('maya:game-points-updated',()=>{if($('#quizModal')&&!$('#quizModal').classList.contains('hidden')){const b=$('#quizBoardTab');if(b?.classList.contains('active'))b.click()}});window.mayaGames={start,exit};
})();