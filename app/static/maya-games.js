(()=>{
'use strict';
const $=s=>document.querySelector(s),uid=()=>localStorage.getItem('maya_uid')||'';
let active=null,matchId='',gameKey='',settled=false,boardState=null,turn='you',selected=-1,interval=null,currentPoints=0,fairScenePlan=null;

let soundOn=true,audioCtx=null;
function tone(freq=440,duration=.08,type='sine',gain=.035){if(!soundOn)return;try{audioCtx=audioCtx||new (window.AudioContext||window.webkitAudioContext)();if(audioCtx.state==='suspended')audioCtx.resume();const o=audioCtx.createOscillator(),g=audioCtx.createGain();o.type=type;o.frequency.value=freq;g.gain.setValueAtTime(gain,audioCtx.currentTime);g.gain.exponentialRampToValueAtTime(.001,audioCtx.currentTime+duration);o.connect(g);g.connect(audioCtx.destination);o.start();o.stop(audioCtx.currentTime+duration)}catch(e){}}
function sfx(k){if(!soundOn)return;if(k==='roll'){[180,260,340,230,390].forEach((f,i)=>setTimeout(()=>tone(f,.07,'square',.018),i*65))}else if(k==='move')tone(520,.055,'triangle');else if(k==='capture'){tone(190,.14,'sawtooth');setTimeout(()=>tone(110,.16,'sawtooth'),90)}else if(k==='win'){[523,659,784,1046].forEach((f,i)=>setTimeout(()=>tone(f,.18,'triangle'),i*130))}else if(k==='lose'){[392,330,262].forEach((f,i)=>setTimeout(()=>tone(f,.2,'triangle'),i*150))}else tone(420,.07)}
function diceMarkup(id='gameDice'){return '<div class="maya-dice-row"><div id="'+id+'" class="maya-dice">⚀</div><button type="button" id="mayaSoundToggle" class="maya-sound-toggle" aria-label="Toggle sound">🔊</button></div>'}
function soundMarkup(){return '<div class="maya-dice-row"><button type="button" id="mayaSoundToggle" class="maya-sound-toggle" aria-label="Toggle sound">🔊 Sound</button></div>'}
function bindSound(){const b=$('#mayaSoundToggle');if(b)b.onclick=()=>{soundOn=!soundOn;b.textContent=soundOn?'🔊':'🔇';if(soundOn)sfx('tap')}}
function rollAnimated(el,n){return new Promise(resolve=>{const d=$(el);if(!d){resolve(n);return}d.classList.add('rolling');sfx('roll');let i=0;const faces=['⚀','⚁','⚂','⚃','⚄','⚅'],t=setInterval(()=>{d.textContent=faces[Math.floor(Math.random()*6)];if(++i>=10){clearInterval(t);d.textContent=faces[n-1];d.classList.remove('rolling');sfx('tap');resolve(n)}},75)})}
const wait=ms=>new Promise(r=>setTimeout(r,ms));

const names={ludo:'LUDO',solguti:'SOLGUTI',chess:'CHESS',snakes:'SNAKES & LADDERS',carrom:'CARROM',redblack:'RED-BLACK LUCKY 7',ringtoss:'RING TOSS',fairwheel:'চরকি',fairpaan:'লাল পান কালো পান',faircups:'টিন ক্যান অ্যালি',fairbox:'লাকি বক্স',fairdice:'পাশা ক্লিক',fairlucky7:'লাল পান · কালো পান · সাত',fairring:'আংটি ছোড়া',fairbamboo:'বাঁশ ধরা',fairchicken:'মুরগির খাঁচা',fairpot:'মাটির হাঁড়ি ভাঙা',faircowrie:'কড়ি খেলা',fairhand:'হাতের ভাগ্য',fairhorse:'ঘোড়দৌড়',fairfishing:'মাছ ধরা',faircard:'তাসের রং ধরা',fairlottery:'নম্বর লটারি',fairnewcolor:'রং মিলানো',fairnewhand:'ডান হাত বাঁ হাত',fairnewfruit:'ফল গোনা',fairnewwhiteball:'সাদা কালো বল',fairnewsmallbig:'ছোট বড় সংখ্যা',fairnewdoor:'দরজা খোলা',fairnewpond:'মাছের পুকুর',fairnewnest:'পাখির ডিম',fairnewstop:'ঠিক সময়ে থামা',fairnewsunrise:'সূর্যোদয়ের রং',fairnewmoon:'চাঁদের আলো',fairnewbird:'পাখি উড়ল',fairnewletter:'ডাকঘরের চিঠি',fairnewrooster:'ভাগ্যের মোরগ',fairnewboat:'নদীর নৌকা',fairnewrice:'ধানের শিষ',fairnewleaf:'পাতার রং',fairnewrain:'বৃষ্টির ফোঁটা',fairnewclock:'ঘড়ির কাঁটা',fairnewkey:'গোপন চাবি',fairnewshadow:'রঙিন ছায়া',fairnewrhythm:'নাচের তাল',fairnewmoonlady:'চাঁদের বুড়ি',fairnewflower:'ফুলের মৌসুম',fairnewdoll:'খেলনা পুতুল',fairnewshell:'ঝিনুক খোঁজা',fairnewcloud:'মেঘের আকৃতি',fairnewpath:'ভ্রমণের পথ',fairnewpeak:'পাহাড়ের চূড়া',fairnewcarpet:'জাদুর কার্পেট'};
function ensure(){let el=$('#mayaGameOverlay');if(el)return el;el=document.createElement('section');el.id='mayaGameOverlay';el.className='maya-game-overlay';el.hidden=true;el.innerHTML='<header class="maya-game-head"><strong id="mayaGameTitle">GAME</strong><button id="mayaGameHistoryHead" type="button" class="maya-game-history-head">History</button><button id="mayaGameExit" type="button" aria-label="Exit game">×</button></header><div id="mayaGameBody" class="maya-game-body"></div>';$('#quizModal .quiz-panel').append(el);['click','pointerdown','pointerup','touchstart'].forEach(type=>el.addEventListener(type,e=>e.stopPropagation()));$('#mayaGameExit').onclick=exit;$('#mayaGameHistoryHead').onclick=openGameHistory;return el}
async function api(path,body){let h={'Content-Type':'application/json'},token=localStorage.getItem('maya_remember_token');if(token)h['X-Maya-Remember']=token;const r=await fetch(path,{method:'POST',credentials:'same-origin',headers:h,body:JSON.stringify(body)});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Error(d.detail||'Could not save game result');return d}
function id(){return 'mg-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,10)}
function historyStorageKey(key){return 'maya_game_history_v1:'+encodeURIComponent(uid())+':'+encodeURIComponent(key)}
function recordGameHistory(key,record){
 try{const storageKey=historyStorageKey(key),old=JSON.parse(localStorage.getItem(storageKey)||'[]');old.unshift({id:Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,7),at:new Date().toISOString(),...record});localStorage.setItem(storageKey,JSON.stringify(old.slice(0,100)))}catch(e){}
}
async function openGameHistory(){
 const lang=['bn','hi','en'].includes(localStorage.getItem('maya_language'))?localStorage.getItem('maya_language'):'bn';
 const copy={bn:{title:'এই গেমের খেলার হিস্ট্রি',empty:'এখনও কোনো রাউন্ড খেলা হয়নি।',loading:'হিস্ট্রি লোড হচ্ছে…',win:'জিতেছ',loss:'হেরেছ',draw:'ড্র',points:'পয়েন্ট',back:'ফিরে যাও'},hi:{title:'इस गेम का खेल इतिहास',empty:'अभी तक कोई राउंड नहीं खेला गया।',loading:'इतिहास लोड हो रहा है…',win:'जीत',loss:'हार',draw:'ड्रॉ',points:'अंक',back:'वापस'},en:{title:'This game history',empty:'No rounds played yet.',loading:'Loading history…',win:'Won',loss:'Lost',draw:'Draw',points:'points',back:'Back'}}[lang];
 $('#mayaGameBody').innerHTML='<section class="maya-game-history"><h3>'+copy.title+'</h3><p class="maya-game-history-empty">'+copy.loading+'</p></section>';
 let rows=[];
 try{
  const data=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/history',{game:gameKey});
  rows=Array.isArray(data.history)?data.history:[];
 }catch(e){
  try{rows=JSON.parse(localStorage.getItem(historyStorageKey(gameKey))||'[]')}catch{}
 }
 const fmt=entry=>{const raw=entry.finished||entry.at||entry.started||0;const date=typeof raw==='number'?new Date(raw>100000000000?raw:raw*1000):new Date(raw);return Number.isNaN(date.getTime())?'':date.toLocaleString(lang==='bn'?'bn-BD':lang==='hi'?'hi-IN':'en-IN',{dateStyle:'medium',timeStyle:'short'})};
 const status=r=>{const value=String(r.result||'').toLowerCase();return value.includes('win')?copy.win:value.includes('loss')||value.includes('abandon')?copy.loss:copy.draw};
 const html=rows.length?rows.map(r=>'<article class="maya-game-history-row"><time>'+esc(fmt(r))+'</time><strong class="'+(status(r)===copy.win?'is-win':status(r)===copy.loss?'is-loss':'')+'">'+esc(status(r))+'</strong><span>'+(Number(r.points)>0?'+':'')+Number(r.points||0)+' '+copy.points+'</span></article>').join(''):'<p class="maya-game-history-empty">'+copy.empty+'</p>';
 $('#mayaGameBody').innerHTML='<section class="maya-game-history"><h3>'+copy.title+'</h3><div class="maya-game-history-list">'+html+'</div><button type="button" class="maya-game-action" id="mayaGameHistoryBack">'+copy.back+'</button></section>';
 $('#mayaGameHistoryBack').onclick=closeOverlay;
}

async function start(key){if(active)return;gameKey=key;matchId=id();settled=false;active=true;const el=ensure();el.hidden=false;const uiLang=localStorage.getItem('maya_language')||'bn';const gameTitles={hi:{fairwheel:'चर्खी',fairpaan:'लाल पान काला पान',faircups:'टिन कैन अली',fairbox:'लकी बॉक्स',fairdice:'पासा क्लिक',fairlucky7:'लाल पान · काला पान · सात',fairring:'अंगूठी फेंक',fairbamboo:'बाँस पकड़ो',fairchicken:'मुर्गी का पिंजरा',fairpot:'मटका फोड़',faircowrie:'कौड़ी खेल',fairhand:'हाथ की किस्मत',fairhorse:'घुड़दौड़',fairfishing:'मछली पकड़ना',faircard:'ताश का रंग',fairlottery:'नंबर लॉटरी'},en:{fairwheel:'Lucky Wheel',fairpaan:'Red Paan / Black Paan',faircups:'Tin Can Alley',fairbox:'Lucky Box',fairdice:'Dice Click',fairlucky7:'Red Paan · Black Paan · Seven',fairring:'Ring Toss',fairbamboo:'Bamboo Pick',fairchicken:'Chicken Cage',fairpot:'Pot Break',faircowrie:'Cowrie Toss',fairhand:'Lucky Hand',fairhorse:'Horse Race',fairfishing:'Fishing',faircard:'Card Color',fairlottery:'Number Lottery'}};Object.entries(QUICK_GAME_DEFS).forEach(([k,d])=>{if(gameTitles[uiLang])gameTitles[uiLang][k]=d.title[uiLang]});$('#mayaGameTitle').textContent=(gameTitles[uiLang]||{})[key]||(window.mayaArcade?.title(key,uiLang))||names[key]||key;$('#mayaGameHistoryHead').textContent=uiLang==='en'?'History':uiLang==='hi'?'इतिहास':'হিস্ট্রি';$('#mayaGameBody').innerHTML='<div class="maya-game-status">'+(({bn:'লোড হচ্ছে…',hi:'लोड हो रहा है…',en:'Loading…'})[localStorage.getItem('maya_language')||'bn']||'Loading…')+'</div>';try{const started=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/start',{match_id:matchId,game:key});currentPoints=Number(started.points)||0;fairScenePlan=started.fair_scene||null;window.dispatchEvent(new Event('maya:game-usage-updated'));renderGame()}catch(e){active=false;el.hidden=true;if(/আজকের ৩টি ফ্রি গেম|free games|subscription/i.test(String(e.message||''))){window.dispatchEvent(new Event('maya:open-subscription'));}else{alert(e.message)}}}
function body(html){$('#mayaGameBody').innerHTML=html}
async function finish(result){if(!active||settled)return;settled=true;active=false;clearInterval(interval);try{const d=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/finish',{match_id:matchId,result});recordGameHistory(gameKey,{result,points:Number(d.awarded_points)||0,total:Number(d.points)||0});$('#mayaGameBody').innerHTML='<div class="maya-game-result">'+(result==='win'?'🏆 YOU WIN!':result==='loss'?'GAME OVER':'DRAW')+'<br><strong>'+(d.awarded_points>0?'+':'')+d.awarded_points+' POINTS</strong><p class="maya-game-note">MAYA ELITE total: '+d.points+' points</p><button class="maya-game-action" id="mayaGameHistoryOpen">Game History</button> <button class="maya-game-action" id="mayaGameDone">Back to Games</button></div>';$('#mayaGameDone')?.addEventListener('click',closeOverlay);$('#mayaGameHistoryOpen')?.addEventListener('click',openGameHistory);window.dispatchEvent(new Event('maya:game-points-updated'));}catch(e){$('#mayaGameBody').innerHTML='<p>'+e.message+'</p><button class="maya-game-action" id="mayaGameRetry">Retry result</button>';$('#mayaGameRetry')?.addEventListener('click',()=>{settled=false;active=true;finish(result)})}}
function closeOverlay(){clearInterval(interval);window.mayaArcade?.stop?.();ensure().hidden=true;active=false;settled=false;$('#mayaGameBody').replaceChildren()}
async function exit(){if(!active||settled||String(gameKey).startsWith('fair')){closeOverlay();return}if($('#mayaGameExitConfirm'))return;const box=document.createElement('div');box.id='mayaGameExitConfirm';box.className='maya-game-confirm-backdrop';box.innerHTML='<div class="maya-game-confirm" role="dialog" aria-modal="true" aria-labelledby="mayaGameConfirmTitle"><strong id="mayaGameConfirmTitle">গেম থেকে বের হবেন?</strong><p>এখন গেম থেকে বেরিয়ে গেলে আপনার ৫০ MAYA ELITE পয়েন্ট কেটে নেওয়া হবে।</p><div><button type="button" id="mayaGameCancelExit">বাতিল</button><button type="button" id="mayaGameOkayExit">OK</button></div></div>';ensure().append(box);$('#mayaGameCancelExit').onclick=()=>box.remove();$('#mayaGameOkayExit').onclick=async()=>{if(!active||settled){box.remove();return}$('#mayaGameOkayExit').disabled=true;await finish('abandon');closeOverlay();const n=$('#quizGameNotice');if(n)n.textContent='Game abandoned · −50 MAYA ELITE points'};$('#mayaGameCancelExit').focus()}
function renderGame(){
 // Route all three-choice fair games through the shared fair-game renderer.
 if(window.mayaArcade?.has(gameKey)){const lang=['bn','hi','en'].includes(localStorage.getItem('maya_language'))?localStorage.getItem('maya_language'):'bn';window.mayaArcade.start(gameKey,lang,finish);return;}\n if(QUICK_GAME_DEFS[gameKey]){fairMiniGame();return;}
 const renderers={ludo,solguti,chess,snakes,carrom,redblack,ringtoss,
  fairwheel:fairMiniGame,fairpaan:fairMiniGame,faircups:fairMiniGame,fairbox:fairMiniGame,
  fairdice:fairMiniGame,fairlucky7:fairMiniGame,fairring:fairMiniGame,fairbamboo:fairMiniGame,
  fairchicken:fairMiniGame,fairpot:fairMiniGame,faircowrie:fairMiniGame,fairhand:fairMiniGame,
  fairhorse:fairMiniGame,fairfishing:fairMiniGame,faircard:fairMiniGame,fairlottery:fairMiniGame};
 const renderer=renderers[gameKey];
 if(!renderer){body('<div class="maya-game-status">এই গেমটি এখন পাওয়া যাচ্ছে না।</div><button class="maya-game-action" type="button" onclick="window.mayaGames.exit()">গেমের তালিকায় ফিরুন</button>');return;}
 renderer();
 if(['ludo','solguti','chess','snakes','carrom','redblack','ringtoss'].includes(gameKey)){
  const lang=['bn','hi','en'].includes(localStorage.getItem('maya_language'))?localStorage.getItem('maya_language'):'bn';
  const titles={ludo:{bn:'লুডু',hi:'लूडो',en:'Ludo'},solguti:{bn:'ষোলো গুটি',hi:'शोलो गुटी',en:'Sholo Guti'},chess:{bn:'দাবা',hi:'शतरंज',en:'Chess'},snakes:{bn:'সাপ-লুডু',hi:'साँप-सीढ़ी',en:'Snakes & Ladders'},carrom:{bn:'ক্যারম',hi:'कैरम',en:'Carrom'}};
  const holder=document.createElement('div');holder.innerHTML=fairActorStageMarkup(gameKey,lang,titles[gameKey][lang]);
  $('#mayaGameBody').prepend(holder.firstElementChild);
  let actionBusy=false,lastAction=0;
  const trigger=()=>{const now=Date.now();if(actionBusy||now-lastAction<500)return;lastAction=now;actionBusy=true;animateFairGameAction({},0,lang).finally(()=>{actionBusy=false})};
  const bodyEl=$('#mayaGameBody');
  bodyEl.addEventListener('click',e=>{
   const target=e.target;
   const selector=gameKey==='ludo'?'#ludoRoll, #ludoSvg':gameKey==='solguti'?'#solSvg':gameKey==='chess'?'#chessBoard':gameKey==='snakes'?'#snakesRoll':gameKey==='redblack'?'.maya-lucky7-choices button':gameKey==='ringtoss'?'#ringThrow':'';
   if(selector&&target.closest(selector))trigger();
  });
  if(gameKey==='carrom')$('#carromCanvas')?.addEventListener('pointerup',trigger);
 }
}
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
    settled=true;active=false;recordGameHistory(gameKey,{result:final.result==='win'?'win':'loss',points:Number(final.awarded_points)||0,total:Number(final.points)||0,correct,rounds:5});
    body('<div class="maya-game-result">'+(final.result==='win'?'🏆 YOU WIN!':'GAME OVER')+'<br><strong>'+correct+'/5 সঠিক</strong><br><strong>'+(final.awarded_points>0?'+':'')+final.awarded_points+' POINTS</strong><p class="maya-game-note">MAYA ELITE মোট: '+final.points+' পয়েন্ট</p><button class="maya-game-action" id="mayaGameHistoryOpen">Game History</button> <button class="maya-game-action" id="mayaGameDone">Back to Games</button></div>');$('#mayaGameHistoryOpen')?.addEventListener('click',openGameHistory);$('#mayaGameDone')?.addEventListener('click',closeOverlay);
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
 async function finishGame(){if(finished)return;finished=true;status('ফলাফল হিসাব হচ্ছে…');try{const d=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/ringtoss/finish',{match_id:matchId});settled=true;active=false;recordGameHistory(gameKey,{result:d.result==='win'?'win':'loss',points:Number(d.awarded_points)||0,total:Number(d.points)||0,hits:Number(d.hits)||0,hitPoints:Number(d.hit_points)||0,rounds:5});body('<div class="maya-game-result">'+(d.result==='win'?'🏆 GREAT THROW!':'GAME OVER')+'<br><strong>'+d.hits+'/5 রিং লেগেছে</strong><br><strong>'+(d.awarded_points>0?'+':'')+d.awarded_points+' POINTS</strong><p class="maya-game-note">টার্গেট পয়েন্ট: '+d.hit_points+' · MAYA ELITE মোট: '+d.points+'</p><button class="maya-game-action" id="mayaGameHistoryOpen">Game History</button> <button class="maya-game-action" id="mayaGameDone">Back to Games</button>');$('#mayaGameHistoryOpen')?.addEventListener('click',openGameHistory);$('#mayaGameDone')?.addEventListener('click',closeOverlay);window.dispatchEvent(new Event('maya:game-points-updated'))}catch(e){finished=false;status(e.message+' · আবার চেষ্টা করুন।')}}
 function reset(){if(busy||finished||round>=5)return;ring={x:W/2,y:520,vx:0,vy:0,active:false};throwBtn.disabled=true;resetBtn.disabled=true;status('রিং ধরে টেনে ছেড়ে দিন।');draw()}
 cv.addEventListener('pointerdown',down);cv.addEventListener('pointermove',move);cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',()=>{drag=null;draw()});throwBtn.onclick=()=>{if(drag!==null){let dx=ring.x-aim.x,dy=ring.y-aim.y;drag=null;launch(dx,dy)}};resetBtn.onclick=reset;addEventListener('resize',resize,{passive:true});resize();hud(0);resetBtn.disabled=true;
}


/* Fairground mini-games. All outcomes and points are authoritative on the server. */
const QUICK_GAME_DEFS={
  fairnewcolor:{title:{bn:"রং মিলানো",hi:"रंग मिलान",en:"Color Match"},options:{bn:["🔴 লাল","🔵 নীল","🟡 হলুদ"],hi:["🔴 लाल","🔵 नीला","🟡 पीला"],en:["🔴 Red","🔵 Blue","🟡 Yellow"]}},
  fairnewhand:{title:{bn:"ডান হাত বাঁ হাত",hi:"दायाँ-बायाँ हाथ",en:"Right or Left Hand"},options:{bn:["🤚 ডান হাত","✋ বাঁ হাত","👐 দুই হাত"],hi:["🤚 दायाँ हाथ","✋ बायाँ हाथ","👐 दोनों हाथ"],en:["🤚 Right hand","✋ Left hand","👐 Both hands"]}},
  fairnewfruit:{title:{bn:"ফল গোনা",hi:"फल चुनो",en:"Pick a Fruit"},options:{bn:["🥭 আম","🍌 কলা","🍎 আপেল"],hi:["🥭 आम","🍌 केला","🍎 सेब"],en:["🥭 Mango","🍌 Banana","🍎 Apple"]}},
  fairnewwhiteball:{title:{bn:"সাদা কালো বল",hi:"सफेद-काली गेंद",en:"White Ball"},options:{bn:["⚽ বল ১","⚽ বল ২","⚽ বল ৩"],hi:["⚽ गेंद १","⚽ गेंद २","⚽ गेंद ३"],en:["⚽ Ball 1","⚽ Ball 2","⚽ Ball 3"]}},
  fairnewsmallbig:{title:{bn:"ছোট বড় সংখ্যা",hi:"छोटी-बड़ी संख्या",en:"Small or Big"},options:{bn:["🔢 সংখ্যা ১","🔢 সংখ্যা ২","🔢 সংখ্যা ৩"],hi:["🔢 संख्या १","🔢 संख्या २","🔢 संख्या ३"],en:["🔢 Number 1","🔢 Number 2","🔢 Number 3"]}},
  fairnewdoor:{title:{bn:"দরজা খোলা",hi:"दरवाज़ा खोलो",en:"Open a Door"},options:{bn:["🚪 দরজা ১","🚪 দরজা ২","🚪 দরজা ৩"],hi:["🚪 दरवाज़ा १","🚪 दरवाज़ा २","🚪 दरवाज़ा ३"],en:["🚪 Door 1","🚪 Door 2","🚪 Door 3"]}},
  fairnewpond:{title:{bn:"মাছের পুকুর",hi:"मछली का तालाब",en:"Fish Pond"},options:{bn:["🐟 পুকুর ১","🐟 পুকুর ২","🐟 পুকুর ৩"],hi:["🐟 तालाब १","🐟 तालाब २","🐟 तालाब ३"],en:["🐟 Pond 1","🐟 Pond 2","🐟 Pond 3"]}},
  fairnewnest:{title:{bn:"পাখির ডিম",hi:"चिड़िया का घोंसला",en:"Bird's Nest"},options:{bn:["🪺 বাসা ১","🪺 বাসা ২","🪺 বাসা ৩"],hi:["🪺 घोंसला १","🪺 घोंसला २","🪺 घोंसला ३"],en:["🪺 Nest 1","🪺 Nest 2","🪺 Nest 3"]}},
  fairnewstop:{title:{bn:"ঠিক সময়ে থামা",hi:"सही समय पर रुको",en:"Stop at the Right Time"},options:{bn:["⏱️ ৩ সেকেন্ড","⏱️ ৫ সেকেন্ড","⏱️ ৭ সেকেন্ড"],hi:["⏱️ ३ सेकंड","⏱️ ५ सेकंड","⏱️ ७ सेकंड"],en:["⏱️ 3 seconds","⏱️ 5 seconds","⏱️ 7 seconds"]}},
  fairnewsunrise:{title:{bn:"সূর্যোদয়ের রং",hi:"सूर्योदय का रंग",en:"Sunrise Color"},options:{bn:["🌅 কমলা","🌅 গোলাপি","🌅 সোনালি"],hi:["🌅 नारंगी","🌅 गुलाबी","🌅 सुनहरा"],en:["🌅 Orange","🌅 Pink","🌅 Golden"]}},
  fairnewmoon:{title:{bn:"চাঁদের আলো",hi:"चाँद की खिड़की",en:"Moonlight Window"},options:{bn:["🪟 জানালা ১","🪟 জানালা ২","🪟 জানালা ৩"],hi:["🪟 खिड़की १","🪟 खिड़की २","🪟 खिड़की ३"],en:["🪟 Window 1","🪟 Window 2","🪟 Window 3"]}},
  fairnewbird:{title:{bn:"পাখি উড়ল",hi:"पक्षी उड़ चला",en:"Bird Takes Flight"},options:{bn:["🌳 গাছ ১","🌳 গাছ ২","🌳 গাছ ৩"],hi:["🌳 पेड़ १","🌳 पेड़ २","🌳 पेड़ ३"],en:["🌳 Tree 1","🌳 Tree 2","🌳 Tree 3"]}},
  fairnewletter:{title:{bn:"ডাকঘরের চিঠি",hi:"डाकघर का पत्र",en:"Post Office Letter"},options:{bn:["✉️ খাম ১","✉️ খাম ২","✉️ খাম ৩"],hi:["✉️ लिफ़ाफ़ा १","✉️ लिफ़ाफ़ा २","✉️ लिफ़ाफ़ा ३"],en:["✉️ Envelope 1","✉️ Envelope 2","✉️ Envelope 3"]}},
  fairnewrooster:{title:{bn:"ভাগ্যের মোরগ",hi:"किस्मत का मुर्गा",en:"Lucky Rooster"},options:{bn:["🐓 মোরগ ১","🐓 মোরগ ২","🐓 মোরগ ৩"],hi:["🐓 मुर्गा १","🐓 मुर्गा २","🐓 मुर्गा ३"],en:["🐓 Rooster 1","🐓 Rooster 2","🐓 Rooster 3"]}},
  fairnewboat:{title:{bn:"নদীর নৌকা",hi:"नदी की नाव",en:"River Boat"},options:{bn:["🚣 নৌকা ১","🚣 নৌকা ২","🚣 নৌকা ৩"],hi:["🚣 नाव १","🚣 नाव २","🚣 नाव ३"],en:["🚣 Boat 1","🚣 Boat 2","🚣 Boat 3"]}},
  fairnewrice:{title:{bn:"ধানের শিষ",hi:"धान की बाल",en:"Rice Stalk"},options:{bn:["🌾 শিষ ১","🌾 শিষ ২","🌾 শিষ ৩"],hi:["🌾 बाल १","🌾 बाल २","🌾 बाल ३"],en:["🌾 Stalk 1","🌾 Stalk 2","🌾 Stalk 3"]}},
  fairnewleaf:{title:{bn:"পাতার রং",hi:"पत्ता झरेगा",en:"Falling Leaf"},options:{bn:["🍃 পাতা ১","🍃 পাতা ২","🍃 পাতা ৩"],hi:["🍃 पत्ता १","🍃 पत्ता २","🍃 पत्ता ३"],en:["🍃 Leaf 1","🍃 Leaf 2","🍃 Leaf 3"]}},
  fairnewrain:{title:{bn:"বৃষ্টির ফোঁটা",hi:"बारिश की बूँद",en:"Rain Cloud"},options:{bn:["🌧️ মেঘ ১","🌧️ মেঘ ২","🌧️ মেঘ ৩"],hi:["🌧️ बादल १","🌧️ बादल २","🌧️ बादल ३"],en:["🌧️ Cloud 1","🌧️ Cloud 2","🌧️ Cloud 3"]}},
  fairnewclock:{title:{bn:"ঘড়ির কাঁটা",hi:"घड़ी का समय",en:"Clock Time"},options:{bn:["🕒 ঘড়ি ১","🕒 ঘড়ি ২","🕒 ঘড়ি ৩"],hi:["🕒 घड़ी १","🕒 घड़ी २","🕒 घड़ी ३"],en:["🕒 Clock 1","🕒 Clock 2","🕒 Clock 3"]}},
  fairnewkey:{title:{bn:"গোপন চাবি",hi:"गुप्त चाबी",en:"Secret Key"},options:{bn:["🔒 তালা ১","🔒 তালা ২","🔒 তালা ৩"],hi:["🔒 ताला १","🔒 ताला २","🔒 ताला ३"],en:["🔒 Lock 1","🔒 Lock 2","🔒 Lock 3"]}},
  fairnewshadow:{title:{bn:"রঙিন ছায়া",hi:"रंगीन परछाईं",en:"Colorful Shadows"},options:{bn:["🌑 ছায়া ১","🌘 ছায়া ২","🌒 ছায়া ৩"],hi:["🌑 परछाईं १","🌘 परछाईं २","🌒 परछाईं ३"],en:["🌑 Shadow 1","🌘 Shadow 2","🌒 Shadow 3"]}},
  fairnewrhythm:{title:{bn:"নাচের তাল",hi:"नृत्य की ताल",en:"Dance Rhythm"},options:{bn:["🥁 তাল ১","🎵 তাল ২","🪘 তাল ৩"],hi:["🥁 ताल १","🎵 ताल २","🪘 ताल ३"],en:["🥁 Beat 1","🎵 Beat 2","🪘 Beat 3"]}},
  fairnewmoonlady:{title:{bn:"চাঁদের বুড়ি",hi:"चाँद की बुढ़िया",en:"Moon Granny"},options:{bn:["🌌 আকাশ ১","🌃 আকাশ ২","🌠 আকাশ ৩"],hi:["🌌 आसमान १","🌃 आसमान २","🌠 आसमान ३"],en:["🌌 Sky 1","🌃 Sky 2","🌠 Sky 3"]}},
  fairnewflower:{title:{bn:"ফুলের মৌসুম",hi:"फूलों का मौसम",en:"Flower Season"},options:{bn:["🌹 গোলাপ","🌻 সূর্যমুখী","🌼 গাঁদা"],hi:["🌹 गुलाब","🌻 सूरजमुखी","🌼 गेंदा"],en:["🌹 Rose","🌻 Sunflower","🌼 Marigold"]}},
  fairnewdoll:{title:{bn:"খেলনা পুতুল",hi:"खिलौना गुड़िया",en:"Toy Doll"},options:{bn:["🎁 বাক্স ১","🎁 বাক্স ২","🎁 বাক্স ৩"],hi:["🎁 डिब्बा १","🎁 डिब्बा २","🎁 डिब्बा ३"],en:["🎁 Box 1","🎁 Box 2","🎁 Box 3"]}},
  fairnewshell:{title:{bn:"ঝিনুক খোঁজা",hi:"सीप की खोज",en:"Find the Pearl"},options:{bn:["🐚 ঝিনুক ১","🐚 ঝিনুক ২","🐚 ঝিনুক ৩"],hi:["🐚 सीप १","🐚 सीप २","🐚 सीप ३"],en:["🐚 Shell 1","🐚 Shell 2","🐚 Shell 3"]}},
  fairnewcloud:{title:{bn:"মেঘের আকৃতি",hi:"बादल का आकार",en:"Cloud Shape"},options:{bn:["☁️ মেঘ ১","🌥️ মেঘ ২","🌤️ মেঘ ৩"],hi:["☁️ बादल १","🌥️ बादल २","🌤️ बादल ३"],en:["☁️ Cloud 1","🌥️ Cloud 2","🌤️ Cloud 3"]}},
  fairnewpath:{title:{bn:"ভ্রমণের পথ",hi:"यात्रा का रास्ता",en:"Travel Route"},options:{bn:["🛤️ পথ ১","🌉 পথ ২","🌳 পথ ৩"],hi:["🛤️ रास्ता १","🌉 रास्ता २","🌳 रास्ता ३"],en:["🛤️ Route 1","🌉 Route 2","🌳 Route 3"]}},
  fairnewpeak:{title:{bn:"পাহাড়ের চূড়া",hi:"पहाड़ की चोटी",en:"Mountain Peak"},options:{bn:["🏔️ চূড়া ১","⛰️ চূড়া ২","🏔️ চূড়া ৩"],hi:["🏔️ चोटी १","⛰️ चोटी २","🏔️ चोटी ३"],en:["🏔️ Peak 1","⛰️ Peak 2","🏔️ Peak 3"]}},
  fairnewcarpet:{title:{bn:"জাদুর কার্পেট",hi:"जादुई कालीन",en:"Magic Carpet"},options:{bn:["🪄 কার্পেট ১","🪄 কার্পেট ২","🪄 কার্পেট ৩"],hi:["🪄 कालीन १","🪄 कालीन २","🪄 कालीन ३"],en:["🪄 Carpet 1","🪄 Carpet 2","🪄 Carpet 3"]}}
 };
const QUICK_SCENES={
 fairnewcolor:{character:'👩‍🎨',role:{bn:'রঙের শিল্পী',hi:'रंगों की कलाकार',en:'Color artist'},back:'🎨',mood:'paint'},
 fairnewhand:{character:'🧙',role:{bn:'জাদুকর',hi:'जादूगर',en:'Magician'},back:'✨',mood:'magic'},
 fairnewfruit:{character:'🧑‍🌾',role:{bn:'ফলচাষি',hi:'फल किसान',en:'Fruit farmer'},back:'🥭',mood:'orchard'},
 fairnewwhiteball:{character:'🤹',role:{bn:'বল খেলোয়াড়',hi:'गेंद खिलाड़ी',en:'Ball performer'},back:'⚽',mood:'sport'},
 fairnewsmallbig:{character:'👨‍🏫',role:{bn:'সংখ্যার শিক্ষক',hi:'संख्या शिक्षक',en:'Number teacher'},back:'🔢',mood:'class'},
 fairnewdoor:{character:'🧝',role:{bn:'প্রাসাদের রক্ষক',hi:'महल का रक्षक',en:'Castle keeper'},back:'🏰',mood:'castle'},
 fairnewpond:{character:'🧑‍🎣',role:{bn:'জেলে',hi:'मछुआरा',en:'Fisher'},back:'💧',mood:'pond'},
 fairnewnest:{character:'🧒',role:{bn:'পাখির বন্ধু',hi:'पक्षियों का दोस्त',en:'Bird friend'},back:'🌳',mood:'forest'},
 fairnewstop:{character:'🤖',role:{bn:'রোবট টাইমকিপার',hi:'रोबोट टाइमकीपर',en:'Robot timekeeper'},back:'⏱️',mood:'clock'},
 fairnewsunrise:{character:'🧘',role:{bn:'সূর্যসাধক',hi:'सूर्य साधक',en:'Sun watcher'},back:'🌄',mood:'sunrise'},
 fairnewmoon:{character:'👩‍🚀',role:{bn:'মহাকাশচারী',hi:'अंतरिक्ष यात्री',en:'Astronaut'},back:'🌙',mood:'space'},
 fairnewbird:{character:'🧝‍♀️',role:{bn:'বনপরী',hi:'वन परी',en:'Forest fairy'},back:'🦋',mood:'woods'},
 fairnewletter:{character:'📮',role:{bn:'ডাকপিয়ন',hi:'डाकिया',en:'Post carrier'},back:'✉️',mood:'post'},
 fairnewrooster:{character:'👨‍🌾',role:{bn:'খামারি',hi:'किसान',en:'Farm keeper'},back:'🐓',mood:'farm'},
 fairnewboat:{character:'🧔‍♂️',role:{bn:'নৌকার মাঝি',hi:'नाविक',en:'Boatman'},back:'🌊',mood:'river'},
 fairnewrice:{character:'👩‍🌾',role:{bn:'কৃষাণি',hi:'किसान महिला',en:'Rice farmer'},back:'🌾',mood:'field'},
 fairnewleaf:{character:'🧚',role:{bn:'পাতার পরী',hi:'पत्तों की परी',en:'Leaf fairy'},back:'🍃',mood:'garden'},
 fairnewrain:{character:'🌂',role:{bn:'বৃষ্টির বন্ধু',hi:'बारिश का दोस्त',en:'Rain keeper'},back:'🌧️',mood:'rain'},
 fairnewclock:{character:'🕰️',role:{bn:'ঘড়িওয়ালা',hi:'घड़ीसाज़',en:'Clock maker'},back:'🕒',mood:'workshop'},
 fairnewkey:{character:'🗝️',role:{bn:'চাবির রক্ষক',hi:'चाबी का रक्षक',en:'Key keeper'},back:'🔐',mood:'treasure'},
 fairnewshadow:{character:'🧛',role:{bn:'ছায়ার জাদুকর',hi:'परछाईं का जादूगर',en:'Shadow wizard'},back:'🌘',mood:'shadow'},
 fairnewrhythm:{character:'💃',role:{bn:'নৃত্যশিল্পী',hi:'नर्तकी',en:'Dancer'},back:'🎶',mood:'dance'},
 fairnewmoonlady:{character:'👵',role:{bn:'চাঁদের বুড়ি',hi:'चाँद की दादी',en:'Moon granny'},back:'🌌',mood:'moon'},
 fairnewflower:{character:'🌺',role:{bn:'ফুলওয়ালি',hi:'फूलवाली',en:'Flower seller'},back:'🌷',mood:'flower'},
 fairnewdoll:{character:'🧸',role:{bn:'খেলনা কারিগর',hi:'खिलौना कारीगर',en:'Toy maker'},back:'🎠',mood:'toy'},
 fairnewshell:{character:'🧜‍♀️',role:{bn:'সমুদ্রকন্যা',hi:'जलपरी',en:'Mermaid'},back:'🐠',mood:'ocean'},
 fairnewcloud:{character:'🧑‍🚀',role:{bn:'মেঘশিল্পী',hi:'बादल कलाकार',en:'Cloud artist'},back:'☁️',mood:'cloud'},
 fairnewpath:{character:'🧭',role:{bn:'পথপ্রদর্শক',hi:'राह दिखाने वाला',en:'Path guide'},back:'🗺️',mood:'journey'},
 fairnewpeak:{character:'🧗',role:{bn:'পর্বতারোহী',hi:'पर्वतारोही',en:'Mountaineer'},back:'🏔️',mood:'mountain'},
 fairnewcarpet:{character:'🧞',role:{bn:'কার্পেটের জিন',hi:'कालीन का जिन्न',en:'Carpet genie'},back:'🪄',mood:'carpet'}
};
function quickSceneMarkup(key,lang,title,options){
 const scene=QUICK_SCENES[key]||QUICK_SCENES.fairnewcolor,role=scene.role[lang]||scene.role.bn;
 const objects={fairnewcolor:'🎨',fairnewhand:'✨',fairnewfruit:'🥭',fairnewwhiteball:'⚽',fairnewsmallbig:'🔢',fairnewdoor:'🗝️',fairnewpond:'🐟',fairnewnest:'🥚',fairnewstop:'⏱️',fairnewsunrise:'🌞',fairnewmoon:'🌙',fairnewbird:'🪶',fairnewletter:'✉️',fairnewrooster:'🐓',fairnewboat:'⛵',fairnewrice:'🌾',fairnewleaf:'🍃',fairnewrain:'💧',fairnewclock:'🕒',fairnewkey:'🔑',fairnewshadow:'🌑',fairnewrhythm:'🥁',fairnewmoonlady:'🌟',fairnewflower:'🌸',fairnewdoll:'🪆',fairnewshell:'🐚',fairnewcloud:'☁️',fairnewpath:'🧭',fairnewpeak:'💎',fairnewcarpet:'🪄'};
 const item=objects[key]||'🌸';
 const personas={fairnewcolor:[ '#e04d77','#31517d','#39243a','#ffe2a8','🎨' ],fairnewhand:[ '#267f9c','#263c62','#17243a','#c7f3ff','🧤' ],fairnewfruit:[ '#e5a12b','#5b793b','#563323','#ffe7a2','🍊' ],fairnewwhiteball:[ '#e8e8ef','#252d49','#20243b','#f7f7ff','🏅' ],fairnewsmallbig:[ '#7655bd','#343d72','#251d3d','#f1d7ff','📏' ],fairnewdoor:[ '#477c55','#69452f','#2a2532','#e8cf9e','🗝️' ],fairnewpond:[ '#238b9a','#264b75','#172b3e','#b9f0e8','🐠' ],fairnewnest:[ '#ad7040','#4d6544','#34251e','#f8db9a','🪺' ],fairnewstop:[ '#d04d42','#283b5e','#24243a','#ffe1a1','⏱️' ],fairnewsunrise:[ '#e58c37','#684a79','#432a3e','#fff0b3','🌅' ],fairnewmoon:[ '#354b92','#242a55','#171b38','#d8ddff','🌙' ],fairnewbird:[ '#4b9b69','#66412d','#2d241f','#d5f5bd','🪶' ],fairnewletter:[ '#b65b92','#3f4773','#38223c','#f9d7ec','✉️' ],fairnewrooster:[ '#bf4c36','#4b6139','#2b201e','#ffe0a1','🐓' ],fairnewboat:[ '#317fbd','#314d71','#202a40','#c9efff','⚓' ],fairnewrice:[ '#9b8a43','#526b42','#403326','#f6e8aa','🌾' ],fairnewleaf:[ '#43864e','#3f5b43','#26352a','#d8f2c8','🍃' ],fairnewrain:[ '#4d83b7','#34466c','#25243b','#d4eaff','☔' ],fairnewclock:[ '#9a653a','#33445e','#2a2730','#f4d5a3','🕰️' ],fairnewkey:[ '#bd9237','#4c5a73','#332a24','#ffedb2','🔑' ],fairnewshadow:[ '#554a79','#282d4b','#171b28','#d9d1ff','🌘' ],fairnewrhythm:[ '#b64b53','#4e385f','#2c1e2b','#ffd4c7','🥁' ],fairnewmoonlady:[ '#8c62ba','#3f456f','#352443','#f0d7ff','✨' ],fairnewflower:[ '#d65c87','#486b50','#35243b','#ffd7e7','🌸' ],fairnewdoll:[ '#bf729e','#625079','#38283f','#f8d8ed','🪆' ],fairnewshell:[ '#c17a50','#4d6272','#352b28','#ffe0c5','🐚' ],fairnewcloud:[ '#719acb','#43577a','#2a3147','#e3efff','☁️' ],fairnewpath:[ '#6c8950','#5c4d3b','#31271f','#e5e8bd','🧭' ],fairnewpeak:[ '#5c82a9','#47576c','#29303d','#d5e8f8','💎' ],fairnewcarpet:[ '#ad4850','#3e526e','#34202b','#ffd5b2','🪄' ]};
 const p=personas[key]||personas.fairnewcolor;
 const personaStyle='--host-shirt:'+p[0]+';--host-pants:'+p[1]+';--host-hair:'+p[2]+';--host-accent:'+p[3]+';';


 const hostLooks=[
  ['#e9a77f','M68 78 Q48 20 105 11 Q160 2 166 60 L151 78 Q139 46 110 49 Q88 49 73 89Z'],
  ['#b97855','M65 80 Q59 15 112 12 Q159 14 160 72 L144 58 Q126 39 95 52 L76 91Z'],
  ['#f0bd91','M67 83 Q45 38 76 15 Q115 -8 151 22 Q174 47 151 84 L138 58 Q113 34 87 58Z'],
  ['#8f553e','M64 84 Q53 34 83 13 Q116 -6 150 16 Q174 39 155 83 L144 63 Q113 41 80 68Z'],
  ['#d99b72','M64 82 Q63 19 110 12 Q165 13 160 79 L148 65 Q132 39 106 45 Q81 50 75 88Z'],
  ['#f3c59b','M66 78 Q47 28 87 10 Q128 -7 156 30 L159 79 Q136 49 111 47 Q84 48 72 89Z'],
  ['#a9684c','M65 81 Q55 26 97 10 Q148 -3 164 46 L153 83 Q137 50 108 49 Q82 51 73 91Z'],
  ['#e4ad86','M63 82 Q52 38 82 15 Q116 -7 148 16 Q170 36 156 82 L143 63 Q114 42 84 62Z'],
  ['#c78663','M65 79 Q49 17 104 8 Q158 8 164 65 L151 78 Q135 47 109 46 Q85 49 74 89Z'],
  ['#f0c29d','M67 81 Q56 23 99 11 Q151 -3 163 49 L153 82 Q136 48 110 48 Q84 50 73 90Z']
 ];
 const hostIndex=Math.max(0,Object.keys(personas).indexOf(key)),hd=hostLooks[hostIndex%hostLooks.length];
 const hostSkin=hd[0],hostWide=hostIndex%3,hostHair=hd[1];
 const hostShirt=hostWide===0?'M68 132 Q110 108 153 132 L165 247 Q110 268 55 246Z':hostWide===1?'M73 130 Q110 116 148 130 L157 249 Q110 259 62 245Z':'M64 135 Q110 105 157 135 L169 243 Q110 274 51 242Z';
 const hostAccessory=['<path d="M82 30 Q110 2 140 28 L145 38 L78 38Z"/>','<path d="M75 53 Q110 42 151 53" fill="none" stroke="var(--host-accent)" stroke-width="9"/>','<path d="M100 14 L110 0 L120 14" fill="none" stroke="var(--host-accent)" stroke-width="7"/>'][hostIndex%3];
 const hostArt='<svg class="fair-human-body" viewBox="0 0 220 360" role="img" aria-label="Distinct full-body cartoon host '+(hostIndex+1)+'">'+
 '<ellipse cx="110" cy="344" rx="62" ry="10" fill="#1d1230" opacity=".18"/>'+
 '<path class="human-leg human-leg-left" d="M82 238 L76 316 Q72 335 91 337 L106 337 L111 257Z" fill="var(--host-pants)" stroke="#17233e" stroke-width="4"/>'+
 '<path class="human-leg human-leg-right" d="M112 254 L123 318 Q126 337 146 337 L160 333 L145 239Z" fill="var(--host-pants)" stroke="#17233e" stroke-width="4"/>'+
 '<path d="M73 330 Q91 322 110 335 L107 350 L62 350 Q57 340 73 330 M127 331 Q145 321 164 330 Q174 343 161 350 L119 350Z" fill="#392644"/>'+
 '<path d="'+hostShirt+'" fill="var(--host-shirt)" stroke="#57324b" stroke-width="5"/>'+
 '<path d="M77 145 Q110 164 144 145 L137 220 L84 220Z" fill="var(--host-accent)" opacity=".85"/>'+
 '<path class="human-arm human-arm-left" d="M72 145 Q48 155 42 198 L27 221 Q19 232 29 239 Q40 244 49 229 L78 192Z" fill="'+hostSkin+'" stroke="#75473e" stroke-width="4"/>'+
 '<path class="human-arm human-arm-right" d="M148 145 Q174 151 179 183 L177 212 Q193 215 194 227 Q193 241 177 237 L158 228 Q148 222 151 205 L137 180Z" fill="'+hostSkin+'" stroke="#75473e" stroke-width="4"/>'+
 '<circle cx="194" cy="226" r="12" fill="'+hostSkin+'" stroke="#75473e" stroke-width="3"/>'+
 '<path d="M69 73 Q70 19 113 20 Q158 20 158 78 L150 123 Q136 150 109 150 Q79 145 68 112Z" fill="'+hostSkin+'" stroke="#75473e" stroke-width="4"/>'+
 '<path d="'+hostHair+'" fill="var(--host-hair)"/>'+
 '<path d="M83 94 Q91 88 99 94 M121 94 Q130 88 138 94" fill="none" stroke="#39243a" stroke-width="5" stroke-linecap="round"/>'+
 '<ellipse cx="94" cy="105" rx="4" ry="5" fill="#292039"/><ellipse cx="129" cy="105" rx="4" ry="5" fill="#292039"/>'+
 '<path d="M101 124 Q111 133 123 123" fill="none" stroke="#9b4658" stroke-width="4" stroke-linecap="round"/>'+
 '<path d="M98 146 L110 164 L123 146" fill="#fff" stroke="#6f294f" stroke-width="3"/>'+
 hostAccessory+
 '<path d="M181 210 Q194 196 201 205 Q208 216 198 228 L188 237 Q177 233 181 210Z" fill="'+hostSkin+'" stroke="#75473e" stroke-width="3"/>'+
 '</svg>';
 const cagePalettes=[['#b87943','#70401f','#f2c58a'],['#2878c7','#174778','#a9d9ff'],['#32945b','#175b35','#b8efc9'],['#292d38','#10141d','#858c9a'],['#d83e52','#8e1d35','#ffc0cb'],['#8a55c5','#4e2b7d','#ddc4ff'],['#e5a52f','#926014','#ffe4a0'],['#159c9a','#075c62','#a5f0e8'],['#e97832','#994016','#ffd0a8'],['#e7dce9','#8d7a91','#fff7ff'],['#5c6bc0','#303d82','#c5ceff'],['#a85b42','#653321','#f0b79e'],['#d2b83e','#83701b','#fff0a0'],['#3c9db8','#1b5a70','#b5edff'],['#bb4d9b','#70265d','#f6c4e8'],['#7b8d3d','#46531d','#dce9a0'],['#56616d','#252d38','#cbd5df'],['#f06b80','#9b3045','#ffd0d9'],['#4caa9c','#24675d','#c3f3e8'],['#b78bde','#704d96','#eddcff'],['#c58b35','#78501a','#f8d99b'],['#4279a8','#23435f','#c0e2ff'],['#8b5555','#542e35','#edc1c1'],['#6d9b4b','#3d6428','#d4edb8'],['#bd6c36','#78401d','#ffd0a5'],['#5269a8','#293c70','#c3d1ff'],['#9a9a9a','#555','#eee'],['#d16b2c','#873e15','#ffd1a4'],['#3f8d83','#20564f','#b5e6dc'],['#9b6b45','#5d3a23','#e8c29d']];
 const shuffledPalettes=cagePalettes.slice().sort(()=>Math.random()-.5).slice(0,3);
 const propSets={
fairnewcolor:['🟥','🟦','🟨'],fairnewhand:['🪄','🎩','✨'],fairnewfruit:['🍎','🍊','🥭'],fairnewwhiteball:['⚽','🏀','⚾'],fairnewsmallbig:['🔹','🔶','🔷'],fairnewdoor:['🚪','🗝️','🏰'],fairnewpond:['🐟','🪷','🛶'],fairnewnest:['🥚','🪺','🐦'],fairnewstop:['🟢','🟡','🔴'],fairnewsunrise:['🌅','🌞','🌄'],fairnewmoon:['🌙','⭐','🪐'],fairnewbird:['🕊️','🦋','🪶'],fairnewletter:['📮','✉️','📜'],fairnewrooster:['🐓','🌽','🐣'],fairnewboat:['⛵','🛶','🚣'],fairnewrice:['🌾','🌱','🌿'],fairnewleaf:['🍃','🍂','🌿'],fairnewrain:['☁️','🌧️','🌈'],fairnewclock:['🕰️','⏰','⌛'],fairnewkey:['🔑','🔒','🗝️'],fairnewshadow:['🌑','🌘','🌕'],fairnewrhythm:['🥁','🪘','🎶'],fairnewmoonlady:['🌟','🪄','🌠'],fairnewflower:['🌹','🌻','🌷'],fairnewdoll:['🪆','🧸','🎎'],fairnewshell:['🐚','🦪','💎'],fairnewcloud:['☁️','🌤️','🌩️'],fairnewpath:['🧭','🗺️','🚩'],fairnewpeak:['⛰️','🏔️','💎'],fairnewcarpet:['🪄','🧞','🧶']};
const props=propSets[key]||[item,item,item];
 const boards={
  fairnewcolor:['🎨','🟥　🟦　🟨','color-palette'],fairnewhand:['🤚','↖　↗　✋','hand-signals'],fairnewfruit:['🧺','🍎　🍌　🥭','fruit-basket'],fairnewwhiteball:['🏟️','⚽　🏀　⚾','ball-arena'],fairnewsmallbig:['📏','３　８　５','number-scale'],fairnewdoor:['🏛️','🚪　🚪　🚪','door-arches'],fairnewpond:['🌊','🐟　🪷　🐠','pond-ripples'],fairnewnest:['🌳','🥚　🐣　🪺','nest-branches'],fairnewstop:['⏱️','０２　０５　０７','timer-dials'],fairnewsunrise:['🌄','🌅　🌞　🌇','sunrise-horizon'],fairnewmoon:['🌌','🌙　🌕　🌘','moon-phases'],fairnewbird:['🌲','🪶　🕊️　🦜','bird-perches'],fairnewletter:['📮','✉️　📜　💌','mail-station'],fairnewrooster:['🐓','🌽　🐣　🌾','rooster-yard'],fairnewboat:['🌊','⛵　🛶　🚣','river-boats'],fairnewrice:['🌾','🌱　🌾　🌿','rice-field'],fairnewleaf:['🍃','🍂　🍃　🌿','leaf-garden'],fairnewrain:['🌧️','☁️　💧　🌈','rain-clouds'],fairnewclock:['🕰️','🕒　⏰　⌛','clock-workshop'],fairnewkey:['🔐','🔑　🗝️　🔒','lock-workbench'],fairnewshadow:['🌗','🌑　🌘　🌒','shadow-theatre'],fairnewrhythm:['🥁','🥁　🎵　🪘','rhythm-stage'],fairnewmoonlady:['✨','🌌　🌠　🌃','star-sky'],fairnewflower:['🌺','🌹　🌻　🌼','flower-garden'],fairnewdoll:['🪆','🎁　🧸　🎎','toy-workshop'],fairnewshell:['🐚','🐚　🦪　💎','pearl-shore'],fairnewcloud:['☁️','☁️　🌥️　🌤️','cloud-gallery'],fairnewpath:['🧭','🛤️　🌉　🌳','route-map'],fairnewpeak:['🏔️','⛰️　🏔️　🗻','mountain-ridge'],fairnewcarpet:['🪄','🧶　🪄　🧞','magic-carpet']};
 const board=boards[key]||boards.fairnewcolor;
 const choices=options.map((option,index)=>'<button type="button" class="fair-answer-card fair-answer-'+key+'" data-fair-choice="'+index+'" disabled><span class="fair-answer-symbol">'+props[index]+'</span><b>'+(index+1)+'</b><small>'+option+'</small></button>').join('');
 return '<section class="fair-human-stage fair-scene-'+key+' fair-board-'+board[2]+'" id="fairCharacterStage" style="'+personaStyle+'">'+
 '<div class="fair-human-scenery"><span class="fair-human-sun"></span><span class="fair-human-scenery-icon">'+scene.back+'</span><span class="fair-human-role">'+role+'</span></div>'+
 '<div class="fair-human-person" aria-label="'+role+'"><span class="fair-human-costume-prop">'+p[4]+'</span>'+
 ''+hostArt+'<span class="fair-human-held-item">'+item+'</span><span class="fair-human-nameplate">'+role+'</span></div>'+
 '<div class="fair-human-table-wrap"><div class="fair-human-instruction">'+title+'</div>'+
 '<div class="fair-game-world fair-world-'+key+'"><div class="fair-world-art"><span>'+board[0]+'</span><strong>'+board[1]+'</strong></div>'+
 '<div class="fair-answer-grid">'+choices+'</div></div><div class="fair-human-table-front"></div></div>'+
 '<div class="fair-human-action-caption">'+(lang==='en'?'Watch the host demonstrate this game, then make your choice':lang==='hi'?'किरदार का प्रदर्शन देखें और फिर अपना चुनाव करें':'চরিত্রটির খেলা দেখো, তারপর নিজের উত্তর বেছে নাও')+'</div></section>';
}

function potBreakSceneMarkup(lang,title){
 const copy=lang==='en'?{hint:'Choose pot 1, 2 or 3. The host will run in and smash one pot.',pot:'Pot',ready:'Choose a pot'}:lang==='hi'?{hint:'मटका १, २ या ३ चुनें। किरदार दौड़कर एक मटका तोड़ेगा।',pot:'मटका',ready:'एक मटका चुनें'}:{hint:'১, ২ অথবা ৩ নম্বর হাঁড়ি বেছে নাও। চরিত্রটি দৌড়ে এসে একটি হাঁড়ি ভাঙবে।',pot:'হাঁড়ি',ready:'একটি হাঁড়ি বেছে নাও'};
 const pots=[0,1,2].map(i=>'<button type="button" class="pot-break-pot" data-fair-choice="'+i+'" data-pot-index="'+i+'" aria-label="'+copy.pot+' '+(i+1)+'"><span class="pot-break-intact"><svg viewBox="0 0 120 120" aria-hidden="true"><ellipse cx="60" cy="22" rx="34" ry="9" fill="#9b542f" stroke="#66351f" stroke-width="4"/><path d="M26 24 C25 43 15 52 21 78 C26 103 43 111 60 111 C77 111 94 103 99 78 C105 52 95 43 94 24 Q60 35 26 24Z" fill="url(#potClay'+i+')" stroke="#713b24" stroke-width="5"/><path d="M34 47 Q60 57 86 47 M29 72 Q60 85 91 72" fill="none" stroke="#e6a06b" stroke-width="4" opacity=".7"/></svg></span><span class="pot-break-shards" aria-hidden="true">◢　◣<br>　◥ ◤</span><b>'+(i+1)+'</b><small>'+copy.pot+' '+(i+1)+'</small></button>').join('');
 return '<section id="potBreakStage" class="pot-break-stage"><svg class="pot-break-defs" width="0" height="0" aria-hidden="true"><defs><linearGradient id="potClay0" x1="0" x2="1"><stop stop-color="#8b4528"/><stop offset=".45" stop-color="#c87945"/><stop offset="1" stop-color="#8e482a"/></linearGradient><linearGradient id="potClay1" x1="0" x2="1"><stop stop-color="#98502d"/><stop offset=".5" stop-color="#d18a53"/><stop offset="1" stop-color="#91492b"/></linearGradient><linearGradient id="potClay2" x1="0" x2="1"><stop stop-color="#824126"/><stop offset=".5" stop-color="#bd7040"/><stop offset="1" stop-color="#87452a"/></linearGradient></defs></svg><div class="pot-break-sky"><span>🌳</span><span>☀️</span><span>🌳</span></div><div class="pot-break-title">'+title+'</div><div class="pot-break-host" id="potBreakHost" aria-label="Full body cartoon character holding a wooden stick"><svg viewBox="0 0 180 260" role="img" aria-label="Full body cartoon pot breaker"><ellipse cx="88" cy="250" rx="52" ry="8" fill="#38251a" opacity=".2"/><path class="pot-host-leg pot-host-leg-a" d="M65 153 L58 220 L43 242 Q41 252 58 252 L84 225 L91 166Z" fill="#29496d" stroke="#18283c" stroke-width="4"/><path class="pot-host-leg pot-host-leg-b" d="M94 158 L105 218 L124 240 Q139 248 143 237 L121 208 L124 153Z" fill="#29496d" stroke="#18283c" stroke-width="4"/><path d="M48 239 Q64 229 81 241 L81 252 L43 254 Q35 248 48 239 M119 235 Q136 228 145 239 L149 250 L116 252Z" fill="#4c2d28"/><path d="M54 73 Q87 58 119 75 L128 160 Q87 174 48 158Z" fill="#d94f38" stroke="#71372e" stroke-width="5"/><path d="M68 84 L87 112 L106 84 L111 151 L65 151Z" fill="#f3c76d"/><path d="M57 89 Q39 100 34 131 L23 153 Q18 165 29 169 Q39 172 47 157 L74 119 M116 88 Q138 95 142 122 L145 139" fill="#c98761" stroke="#71372e" stroke-width="5" stroke-linecap="round"/><circle cx="149" cy="140" r="10" fill="#c98761"/><path d="M55 62 Q48 22 84 14 Q121 10 128 53 L119 85 Q103 101 78 89 Q57 81 55 62Z" fill="#c98761" stroke="#71372e" stroke-width="4"/><path d="M54 58 Q48 15 85 8 Q125 7 132 46 L123 58 Q112 35 91 37 Q70 38 61 65Z" fill="#302323"/><ellipse cx="78" cy="59" rx="4" ry="5" fill="#241b1b"/><ellipse cx="105" cy="59" rx="4" ry="5" fill="#241b1b"/><path d="M83 76 Q93 84 104 74" fill="none" stroke="#793c39" stroke-width="4" stroke-linecap="round"/><path class="pot-break-stick" d="M143 136 L173 64" stroke="#74421f" stroke-width="9" stroke-linecap="round"/><path d="M168 65 L178 43" stroke="#b57b43" stroke-width="12" stroke-linecap="round"/></svg></div><div class="pot-break-ground"></div><div class="pot-break-pots">'+pots+'</div><div class="pot-break-hint">'+copy.hint+'</div><div class="pot-break-status" id="potBreakStatus">'+copy.ready+'</div></section>';
}
async function animatePotBreak(data,pick,lang){
 const stage=$('#potBreakStage'),host=$('#potBreakHost'),pots=$all('.pot-break-pot');if(!stage||!host)return;
 const target=Number(data.pot),targetPot=pots[target],picked=pots[Number(pick)],status=$('#potBreakStatus');
 if(picked)picked.classList.add('pot-break-picked');
 if(status)status.textContent=lang==='en'?'The character is running to a pot…':lang==='hi'?'किरदार मटके की ओर दौड़ रहा है…':'চরিত্রটি হাঁড়ির দিকে দৌড়ে যাচ্ছে…';
 stage.classList.add('pot-break-running');
 if(targetPot){const from=host.getBoundingClientRect(),to=targetPot.getBoundingClientRect(),dx=to.left+to.width/2-(from.left+from.width/2),dy=to.top+to.height/2-(from.top+from.height*.72);host.animate([{transform:'translate(0,0) scale(1)'},{transform:'translate('+dx+'px,'+dy+'px) scale(.82)'}],{duration:1050,easing:'cubic-bezier(.2,.75,.25,1)',fill:'forwards'});}
 await wait(1080);stage.classList.remove('pot-break-running');stage.classList.add('pot-break-swing');await wait(420);
 if(targetPot){targetPot.classList.add('pot-break-smashed');targetPot.querySelector('.pot-break-shards')?.classList.add('pot-break-shards-show');}
 stage.classList.remove('pot-break-swing');stage.classList.add('pot-break-dust');
 if(status)status.textContent=data.correct?(lang==='en'?'You chose the pot that broke!':lang==='hi'?'आपने वही मटका चुना जो टूटा!':'তুমি যে হাঁড়িটি বেছেছিলে সেটাই ভেঙেছে!'):(lang==='en'?'Another pot was smashed. No points this time.':lang==='hi'?'दूसरा मटका टूटा। इस बार अंक नहीं मिले।':'অন্য হাঁড়িটি ভেঙেছে। এবার পয়েন্ট পাওনি।');
 await wait(650);
}


const FAIR_CHARACTER_ACTIONS={
 fairnewcolor:{verb:'Paint a bright colour',tool:'🖌️',effect:'🎨',pose:'translate(34px,-8px) rotate(-16deg)',arm:'-72deg',toolPose:'rotate(-58deg) translate(12px,-10px)'},
 fairnewhand:{verb:'Show a magic hand trick',tool:'✨',effect:'🌟',pose:'translate(16px,-4px) rotate(12deg)',arm:'-110deg',toolPose:'rotate(32deg) scale(1.4)'},
 fairnewfruit:{verb:'Pick and toss a fruit',tool:'🧺',effect:'🥭',pose:'translate(38px,-14px) rotate(9deg)',arm:'-88deg',toolPose:'translate(45px,-34px) rotate(55deg)'},
 fairnewwhiteball:{verb:'Kick the ball',tool:'⚽',effect:'💨',pose:'translate(30px,4px) rotate(-18deg)',arm:'-25deg',toolPose:'translate(55px,-8px) rotate(220deg)'},
 fairnewsmallbig:{verb:'Stretch out a measuring tape',tool:'📏',effect:'📐',pose:'translate(25px,-3px) scale(1.06)',arm:'-82deg',toolPose:'scaleX(1.7) rotate(-12deg)'},
 fairnewdoor:{verb:'Open the wooden door',tool:'🗝️',effect:'🚪',pose:'translate(34px,0) rotate(7deg)',arm:'-95deg',toolPose:'rotate(75deg) translateX(16px)'},
 fairnewpond:{verb:'Cast the fishing net into the pond',tool:'🎣',effect:'🐟',pose:'translate(42px,8px) rotate(-9deg)',arm:'-105deg',toolPose:'translate(35px,25px) rotate(35deg)'},
 fairnewnest:{verb:'Climb up and place an egg in the nest',tool:'🥚',effect:'🪺',pose:'translate(20px,-32px) rotate(-7deg)',arm:'-125deg',toolPose:'translate(25px,-40px)'},
 fairnewstop:{verb:'Run and stop suddenly at the mark',tool:'🛑',effect:'⏱️',pose:'translate(45px,0) rotate(0deg) scale(.96)',arm:'-35deg',toolPose:'rotate(-18deg)'},
 fairnewsunrise:{verb:'Raise both hands to lift the sun',tool:'🌞',effect:'✨',pose:'translateY(-22px) scale(1.05)',arm:'-150deg',toolPose:'translateY(-40px) scale(1.3)'},
 fairnewmoon:{verb:'Raise a lantern toward the moon',tool:'🏮',effect:'🌙',pose:'translate(20px,-12px) rotate(-8deg)',arm:'-135deg',toolPose:'translate(18px,-42px) rotate(-12deg)'},
 fairnewbird:{verb:'Release a bird from the hand',tool:'🕊️',effect:'🪽',pose:'translate(28px,-10px) rotate(5deg)',arm:'-115deg',toolPose:'translate(65px,-55px) rotate(25deg)'},
 fairnewletter:{verb:'Walk forward and deliver the letter',tool:'✉️',effect:'📬',pose:'translateX(48px)',arm:'-92deg',toolPose:'translate(35px,-8px) rotate(8deg)'},
 fairnewrooster:{verb:'Scatter grain for the rooster',tool:'🌾',effect:'🐓',pose:'translate(25px,10px) rotate(10deg)',arm:'-60deg',toolPose:'translate(28px,30px) rotate(60deg)'},
 fairnewboat:{verb:'Row the boat across the river',tool:'🛶',effect:'🌊',pose:'translateX(22px) rotate(-8deg)',arm:'-70deg',toolPose:'rotate(65deg) translateY(14px)'},
 fairnewrice:{verb:'Bend down and sow the rice seeds',tool:'🌾',effect:'🌱',pose:'translate(20px,24px) rotate(17deg)',arm:'-35deg',toolPose:'translate(20px,36px) rotate(40deg)'},
 fairnewleaf:{verb:'Blow the leaf into the air',tool:'🍃',effect:'💨',pose:'translate(20px,-5px) rotate(-10deg)',arm:'-90deg',toolPose:'translate(55px,-40px) rotate(150deg)'},
 fairnewrain:{verb:'Tilt the cloud and pour rain',tool:'☁️',effect:'🌧️',pose:'translate(25px,-8px) rotate(12deg)',arm:'-120deg',toolPose:'rotate(45deg) translate(18px,22px)'},
 fairnewclock:{verb:'Wind the clock with a key',tool:'🗝️',effect:'🕒',pose:'translate(25px,0) rotate(5deg)',arm:'-85deg',toolPose:'rotate(100deg)'},
 fairnewkey:{verb:'Insert the key and unlock the lock',tool:'🔑',effect:'🔓',pose:'translate(30px,0) rotate(-5deg)',arm:'-90deg',toolPose:'translateX(22px) rotate(90deg)'},
 fairnewshadow:{verb:'Sweep away the shadow',tool:'🧹',effect:'✨',pose:'translate(28px,12px) rotate(16deg)',arm:'-50deg',toolPose:'translateX(45px) rotate(-55deg)'},
 fairnewrhythm:{verb:'Dance and beat the drum',tool:'🥁',effect:'🎵',pose:'translateY(-12px) rotate(13deg)',arm:'-120deg',toolPose:'rotate(38deg) translateY(10px)'},
 fairnewmoonlady:{verb:'Wave a star wand across the sky',tool:'🪄',effect:'🌠',pose:'translate(25px,-14px) rotate(-12deg)',arm:'-140deg',toolPose:'translate(45px,-48px) rotate(60deg)'},
 fairnewflower:{verb:'Water the flowers with a jug',tool:'🚿',effect:'🌸',pose:'translate(25px,4px) rotate(8deg)',arm:'-100deg',toolPose:'rotate(55deg) translate(22px,25px)'},
 fairnewdoll:{verb:'Wrap and present the toy doll',tool:'🎁',effect:'🪆',pose:'translate(25px,-4px) rotate(-5deg)',arm:'-82deg',toolPose:'translate(28px,-16px) scale(1.2)'},
 fairnewshell:{verb:'Bend down and search for a pearl',tool:'🐚',effect:'💎',pose:'translate(25px,26px) rotate(20deg)',arm:'-35deg',toolPose:'translate(18px,38px) scale(1.2)'},
 fairnewcloud:{verb:'Fan the clouds across the sky',tool:'🌬️',effect:'☁️',pose:'translateX(26px) rotate(-7deg)',arm:'-125deg',toolPose:'translate(48px,-18px) rotate(30deg)'},
 fairnewpath:{verb:'Point out the correct travel route',tool:'🧭',effect:'🛤️',pose:'translate(30px,-5px) rotate(-4deg)',arm:'-115deg',toolPose:'translateX(48px) rotate(-18deg)'},
 fairnewpeak:{verb:'Climb the mountain peak',tool:'🧗',effect:'🏔️',pose:'translate(30px,-35px) rotate(-12deg)',arm:'-135deg',toolPose:'translate(30px,-45px) rotate(-20deg)'},
 fairnewcarpet:{verb:'Cast a spell and fly on the magic carpet',tool:'🪄',effect:'🧞',pose:'translate(45px,-35px) rotate(-10deg)',arm:'-150deg',toolPose:'translate(45px,-55px) rotate(28deg)'},
 fairwheel:{verb:'Push and spin the lucky wheel',tool:'🎡',effect:'✨',pose:'translateX(35px) rotate(8deg)',arm:'-100deg',toolPose:'rotate(180deg)'},
 fairpaan:{verb:'Lift the clay pot lid and check inside',tool:'🍃',effect:'🏺',pose:'translate(30px,8px) rotate(12deg)',arm:'-90deg',toolPose:'translateY(-28px) rotate(30deg)'},
 faircups:{verb:'Throw a ball at the three stacked tin cans',tool:'⚾',effect:'💥',pose:'translate(45px,-12px) rotate(-18deg)',arm:'-115deg',toolPose:'translate(75px,-22px) rotate(35deg)'},
 fairbox:{verb:'Open the mystery gift box',tool:'🎁',effect:'🎊',pose:'translate(25px,4px) rotate(8deg)',arm:'-110deg',toolPose:'translateY(-35px) rotate(18deg)'},
 fairdice:{verb:'Throw the dice onto the board',tool:'🎲',effect:'🎯',pose:'translateX(28px) rotate(-12deg)',arm:'-75deg',toolPose:'translate(55px,-28px) rotate(240deg)'},
 fairlucky7:{verb:'Spin the three-part lucky wheel',tool:'🎡',effect:'7️⃣',pose:'translate(35px,-5px) rotate(7deg)',arm:'-100deg',toolPose:'rotate(220deg)'},
 fairring:{verb:'Swing the arm and toss a ring at the peg',tool:'⭕',effect:'🎯',pose:'translate(35px,0) rotate(-14deg)',arm:'-105deg',toolPose:'translate(65px,-15px) rotate(180deg)'},
 fairbamboo:{verb:'Pull and bend the bamboo stalk',tool:'🎋',effect:'🌿',pose:'translate(35px,12px) rotate(15deg)',arm:'-85deg',toolPose:'rotate(65deg) translateX(30px)'},
 fairchicken:{verb:'Walk to the cage and open its little door',tool:'🪶',effect:'🐔',pose:'translateX(40px)',arm:'-95deg',toolPose:'translate(28px,18px) rotate(70deg)'},
 faircowrie:{verb:'Flick the cowrie shells onto the mat',tool:'🐚',effect:'🪙',pose:'translate(25px,6px) rotate(-8deg)',arm:'-80deg',toolPose:'translate(50px,-20px) rotate(160deg)'},
 fairhand:{verb:'Reach into the bowl and draw a lucky ticket',tool:'📜',effect:'🎟️',pose:'translate(20px,10px) rotate(10deg)',arm:'-35deg',toolPose:'translate(22px,-40px) rotate(-12deg)'},
 fairhorse:{verb:'Wave the flag and start the horse race',tool:'🏁',effect:'🐎',pose:'translateX(25px) rotate(-8deg)',arm:'-145deg',toolPose:'translate(35px,-40px) rotate(25deg)'},
 fairfishing:{verb:'Cast the fishing rod and reel in the line',tool:'🎣',effect:'🐟',pose:'translate(40px,5px) rotate(-12deg)',arm:'-125deg',toolPose:'translate(55px,22px) rotate(50deg)'},
 faircard:{verb:'Pick up and flip the playing card',tool:'🃏',effect:'🂡',pose:'translate(20px,-5px) rotate(9deg)',arm:'-95deg',toolPose:'translate(35px,-28px) rotateY(180deg)'},
 fairlottery:{verb:'Pull the numbered lottery ticket from the drum',tool:'🎱',effect:'🎟️',pose:'translate(30px,0) rotate(-6deg)',arm:'-100deg',toolPose:'translate(30px,-42px) rotate(35deg)'},
 redblack:{verb:'Set the lucky wheel spinning and reveal its colour',tool:'🎡',effect:'7️⃣',pose:'translate(35px,-5px) rotate(7deg)',arm:'-100deg',toolPose:'rotate(220deg)'},
 ringtoss:{verb:'Aim, swing and throw a ring toward the prize pegs',tool:'⭕',effect:'🎯',pose:'translate(40px,4px) rotate(-14deg)',arm:'-105deg',toolPose:'translate(65px,-15px) rotate(180deg)'},
 ludo:{verb:'Roll the dice and move a Ludo token around the board',tool:'🎲',effect:'🔴',pose:'translate(34px,0) rotate(8deg)',arm:'-92deg',toolPose:'translate(45px,-20px) rotate(160deg)'},
 solguti:{verb:'Flick a Sholo Guti piece along the board lines',tool:'🔴',effect:'⚫',pose:'translate(25px,12px) rotate(13deg)',arm:'-42deg',toolPose:'translate(42px,18px) rotate(85deg)'},
 chess:{verb:'Lift and move a chess piece to its square',tool:'♟️',effect:'♛',pose:'translate(24px,-8px) rotate(-7deg)',arm:'-105deg',toolPose:'translate(28px,-34px) rotate(18deg)'},
 snakes:{verb:'Roll the dice and guide the token up a ladder or past a snake',tool:'🎲',effect:'🐍',pose:'translate(36px,0) rotate(-9deg)',arm:'-90deg',toolPose:'translate(48px,-20px) rotate(190deg)'},
 carrom:{verb:'Aim and flick the carrom striker across the board',tool:'🟡',effect:'🎯',pose:'translate(30px,12px) rotate(16deg)',arm:'-38deg',toolPose:'translate(55px,20px) rotate(95deg)'}
};
function fairActorStageMarkup(key,lang,title){
 const a=FAIR_CHARACTER_ACTIONS[key]||FAIR_CHARACTER_ACTIONS.fairwheel;
 const words=lang==='en'?'A character will perform this game action':lang==='hi'?'किरदार इस खेल की क्रिया करेगा':'চরিত্রটি এই গেমের কাজটি করে দেখাবে';
 return '<section class="fair-actor-stage" data-fair-actor-stage="'+key+'"><div class="fair-actor-sky"><span>☀️</span><span>🌳</span></div><div class="fair-actor-caption">'+title+'</div><div class="fair-actor-person" aria-label="Full body cartoon character"><svg viewBox="0 0 220 350" role="img" aria-label="Full body animated cartoon character"><ellipse cx="110" cy="338" rx="58" ry="9" fill="#273044" opacity=".22"/><path class="fair-actor-leg fair-actor-leg-left" d="M83 236 L75 309 L62 331 Q60 342 78 342 L106 316 L111 251Z" fill="#31517d" stroke="#17233e" stroke-width="4"/><path class="fair-actor-leg fair-actor-leg-right" d="M112 250 L126 313 L146 334 Q161 342 166 330 L145 301 L145 238Z" fill="#31517d" stroke="#17233e" stroke-width="4"/><path d="M60 327 Q81 320 102 334 L101 347 L58 347 Q50 340 60 327 M130 328 Q149 319 166 331 L170 344 L127 347Z" fill="#392644"/><path d="M69 128 Q110 108 151 128 L163 244 Q110 263 56 244Z" fill="#d95b46" stroke="#71372e" stroke-width="5"/><path d="M80 140 L110 172 L140 140 L135 220 L84 220Z" fill="#f3c76d"/><path class="fair-actor-arm fair-actor-arm-left" d="M70 143 Q44 155 38 192 L25 220 Q18 234 30 240 Q42 243 50 226 L78 190Z" fill="#c98761" stroke="#71372e" stroke-width="5"/><path class="fair-actor-arm fair-actor-arm-right" d="M150 143 Q176 151 181 182 L180 209 Q196 214 196 227 Q193 241 178 237 L159 226 Q149 218 153 200 L139 178Z" fill="#c98761" stroke="#71372e" stroke-width="5"/><circle cx="194" cy="226" r="11" fill="#c98761"/><path d="M69 73 Q69 19 112 18 Q158 18 158 78 L150 120 Q137 148 110 149 Q79 145 68 111Z" fill="#c98761" stroke="#71372e" stroke-width="4"/><path d="M65 73 Q49 22 93 9 Q140 -5 163 38 L158 73 Q143 49 117 45 Q88 43 72 82Z" fill="#2b2020"/><ellipse cx="94" cy="99" rx="4" ry="5" fill="#211a1a"/><ellipse cx="129" cy="99" rx="4" ry="5" fill="#211a1a"/><path d="M101 120 Q111 130 123 119" fill="none" stroke="#873d3a" stroke-width="4" stroke-linecap="round"/><path class="fair-actor-tool" d="M178 211 L201 165" stroke="#74421f" stroke-width="8" stroke-linecap="round"/><circle cx="203" cy="160" r="9" fill="#d49b57"/><text class="fair-actor-held" x="185" y="145" font-size="27">'+a.tool+'</text></svg><span class="fair-actor-name">MAYABANDHAN FAIR HOST</span></div><div class="fair-actor-prop" aria-hidden="true">'+a.effect+'</div><div class="fair-actor-action-text">'+words+'</div><div class="fair-actor-effect" aria-hidden="true"></div></section>';
}
function fairActionTarget(key,d,pick){
 let idx=Number(d?.winning_choice??d?.pot_index??d?.ball_index??d?.winner??pick);if(key==='fairdice')idx=Number(pick)-1;
 const selectors={fairnewcolor:'.fair-answer-card',fairnewhand:'.fair-answer-card',fairnewfruit:'.fair-answer-card',fairnewwhiteball:'.fair-answer-card',fairnewsmallbig:'.fair-answer-card',fairnewdoor:'.fair-answer-card',fairnewpond:'.fair-answer-card',fairnewnest:'.fair-answer-card',fairnewstop:'.fair-answer-card',fairnewsunrise:'.fair-answer-card',fairnewmoon:'.fair-answer-card',fairnewbird:'.fair-answer-card',fairnewletter:'.fair-answer-card',fairnewrooster:'.fair-answer-card',fairnewboat:'.fair-answer-card',fairnewrice:'.fair-answer-card',fairnewleaf:'.fair-answer-card',fairnewrain:'.fair-answer-card',fairnewclock:'.fair-answer-card',fairnewkey:'.fair-answer-card',fairnewshadow:'.fair-answer-card',fairnewrhythm:'.fair-answer-card',fairnewmoonlady:'.fair-answer-card',fairnewflower:'.fair-answer-card',fairnewdoll:'.fair-answer-card',fairnewshell:'.fair-answer-card',fairnewcloud:'.fair-answer-card',fairnewpath:'.fair-answer-card',fairnewpeak:'.fair-answer-card',fairnewcarpet:'.fair-answer-card',fairpaan:'.fair-pot',faircups:'.tin-can',fairbox:'.fair-box',fairbamboo:'.fair-pick',fairchicken:'.fair-pick',fairhorse:'.fair-horse-lane',fairlottery:'.fair-pick',faircard:'.fair-pick',faircowrie:'.fair-pick',fairdice:'.fair-pick',redblack:'.maya-lucky7-wheel',ringtoss:'#ringTossCanvas'};
 const selector=selectors[key];if(!selector)return $('#mayaGameBody .fair-hero-icon')||$('#mayaGameBody .fair-wheel')||$('#mayaGameBody .fairLuckyWheel');
 const nodes=$all('#mayaGameBody '+selector);return nodes[Math.max(0,Math.min(nodes.length-1,Number.isFinite(idx)?idx:0))]||nodes[0]||$('#mayaGameBody '+selector);
}
async function animateFairGameAction(d,pick,lang){
 const a=FAIR_CHARACTER_ACTIONS[gameKey];if(!a)return;
 const quick=!!QUICK_GAME_DEFS[gameKey],stage=quick?$('#fairCharacterStage'):$('[data-fair-actor-stage="'+gameKey+'"]');
 if(!stage)return;
 const actor=stage.querySelector(quick?'.fair-human-person':'.fair-actor-person');
 const arm=stage.querySelector(quick?'.human-arm-right':'.fair-actor-arm-right');
 const leftArm=stage.querySelector(quick?'.human-arm-left':'.fair-actor-arm-left');
 const tool=stage.querySelector(quick?'.fair-human-held-item':'.fair-actor-tool');
 const prop=stage.querySelector(quick?'.fair-human-scenery-icon':'.fair-actor-prop');
 const target=fairActionTarget(gameKey,d,pick);
 const winner=Number(d?.winning_choice??d?.pot_index??d?.ball_index??d?.winner??pick);
 const status=quick?null:stage.querySelector('.fair-actor-action-text');
 if(status)status.textContent=lang==='en'?a.verb:lang==='hi'?'किरदार खेल की क्रिया कर रहा है…':'চরিত্রটি গেমের কাজটি করছে…';
 stage.classList.add('fair-actor-performing');
 if(quick)stage.classList.add('fair-human-action-'+gameKey);
 const travel=quick&&target&&actor?(()=>{const x=actor.getBoundingClientRect(),y=target.getBoundingClientRect();return {x:y.left+y.width/2-x.left-x.width/2,y:y.top+y.height/2-x.top-y.height*.65}})():{x:0,y:0};
 // Four-beat choreography: notice the object, approach, perform this game's own action, then react.
 const actionPose=a.pose||'translate(24px,-8px) rotate(-10deg)';
 const actorChoreography={
  fairnewcolor:[['translate(0,0) rotate(0)','translate(-8px,-5px) rotate(-8deg)','translate(10px,0) rotate(18deg)','translate(18px,-4px) rotate(-16deg)','translate(26px,0) rotate(12deg)','translate(0,0) rotate(0)'],[0,.16,.34,.58,.78,1]],
  fairnewhand:[['translate(0,0) scale(1)','translateY(-12px) scale(1.05)','translate(8px,-24px) rotate(12deg)','translate(-8px,-18px) rotate(-14deg)','translateY(-8px) scale(1.08)','translate(0,0)'],[0,.18,.38,.6,.8,1]],
  fairnewfruit:[['translate(0,0)','translate(0,-8px) rotate(-5deg)','translate(12px,-38px) rotate(10deg)','translate(28px,-52px) rotate(18deg)','translate(22px,-15px) rotate(-8deg)','translate(0,0)'],[0,.16,.42,.62,.82,1]],
  fairnewwhiteball:[['translate(0,0)','translate(-12px,0) rotate(-8deg)','translate(-22px,8px) rotate(-18deg)','translate(20px,-8px) rotate(20deg)','translate(34px,0) rotate(8deg)','translate(0,0)'],[0,.18,.38,.58,.78,1]],
  fairnewsmallbig:[['translate(0,0)','translateY(-5px) scaleY(1.04)','translate(12px,0) scaleX(1.12)','translate(22px,0) scaleX(1.2)','translate(8px,0)','translate(0,0)'],[0,.2,.42,.64,.82,1]],
  fairnewdoor:[['translate(0,0)','translateX(12px)','translate(25px,0) rotate(8deg)','translate(28px,0) rotate(-8deg)','translate(16px,0)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewpond:[['translate(0,0)','translate(-8px,8px) rotate(-10deg)','translate(12px,18px) rotate(12deg)','translate(28px,-12px) rotate(-8deg)','translate(20px,-20px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewnest:[['translate(0,0)','translateY(-18px) rotate(-5deg)','translate(8px,-38px) rotate(8deg)','translate(18px,-58px) rotate(-4deg)','translate(12px,-28px)','translate(0,0)'],[0,.18,.4,.64,.82,1]],
  fairnewstop:[['translate(0,0)','translateX(-18px) rotate(-8deg)','translateX(38px) rotate(8deg)','translateX(48px) scale(.88)','translateX(42px) scale(.82)','translate(0,0)'],[0,.18,.46,.58,.78,1]],
  fairnewsunrise:[['translateY(12px) scale(.92)','translateY(0) scale(1)','translateY(-14px) scale(1.04)','translateY(-24px) scale(1.08)','translateY(-12px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewmoon:[['translate(0,0)','translateY(-8px)','translate(12px,-22px) rotate(-8deg)','translate(22px,-32px) rotate(8deg)','translate(14px,-18px)','translate(0,0)'],[0,.18,.42,.62,.82,1]],
  fairnewbird:[['translate(0,0)','translateY(-8px) rotate(-5deg)','translate(10px,-24px) rotate(8deg)','translate(32px,-48px) rotate(14deg)','translate(40px,-56px) rotate(18deg)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewletter:[['translate(0,0)','translateX(12px)','translateX(30px) rotate(5deg)','translate(48px,-5px) rotate(10deg)','translate(58px,0)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewrooster:[['translate(0,0)','translateY(8px) rotate(-8deg)','translate(12px,20px) rotate(12deg)','translate(24px,12px) rotate(5deg)','translate(16px,0)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewboat:[['translate(0,0) rotate(0)','translate(-8px,4px) rotate(-8deg)','translate(10px,-2px) rotate(8deg)','translate(-8px,4px) rotate(-8deg)','translate(12px,-2px) rotate(8deg)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewrice:[['translate(0,0)','translateY(8px) rotate(-5deg)','translate(12px,24px) rotate(14deg)','translate(24px,30px) rotate(20deg)','translate(12px,10px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewleaf:[['translate(0,0)','translateX(-8px) rotate(-8deg)','translate(10px,-8px) rotate(12deg)','translate(28px,-18px) rotate(-12deg)','translate(40px,-24px) rotate(18deg)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewrain:[['translate(0,0)','translateY(-8px) rotate(-5deg)','translate(10px,12px) rotate(8deg)','translate(22px,20px) rotate(18deg)','translate(12px,8px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewclock:[['translate(0,0)','translate(8px,0) rotate(8deg)','translate(8px,0) rotate(28deg)','translate(8px,0) rotate(55deg)','translate(0,0) rotate(-8deg)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewkey:[['translate(0,0)','translateX(12px)','translate(22px,0) rotate(18deg)','translate(22px,0) rotate(-18deg)','translate(14px,0) rotate(5deg)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewshadow:[['translate(0,0)','translateX(-12px) skewX(-8deg)','translateX(18px) skewX(12deg)','translateX(34px) skewX(-14deg)','translateX(12px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewrhythm:[['translate(0,0)','translateY(-12px) rotate(-8deg)','translateY(8px) rotate(10deg)','translateY(-12px) rotate(-10deg)','translateY(8px) rotate(8deg)','translate(0,0)'],[0,.18,.38,.58,.78,1]],
  fairnewmoonlady:[['translate(0,0)','translateY(-10px) rotate(-8deg)','translate(12px,-28px) rotate(12deg)','translate(22px,-38px) rotate(-12deg)','translate(10px,-20px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewflower:[['translate(0,0)','translateY(8px)','translate(12px,20px) rotate(8deg)','translate(22px,24px) rotate(-8deg)','translate(12px,10px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewdoll:[['translate(0,0)','translateY(8px) scale(.98)','translate(12px,12px) rotate(8deg)','translate(12px,12px) rotate(-8deg)','translateY(4px) scale(1.02)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewshell:[['translate(0,0)','translateY(10px) rotate(-8deg)','translate(12px,18px) rotate(8deg)','translate(24px,8px) rotate(16deg)','translate(18px,-4px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewcloud:[['translate(0,0)','translateY(-8px)','translate(12px,-18px) scale(1.02)','translate(26px,-22px) scale(1.04)','translate(18px,-12px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewpath:[['translate(0,0)','translateX(12px) rotate(5deg)','translateX(28px) rotate(-5deg)','translateX(42px) rotate(5deg)','translateX(52px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewpeak:[['translate(0,0)','translateY(-10px) rotate(-8deg)','translate(12px,-24px) rotate(8deg)','translate(24px,-42px) rotate(-8deg)','translate(32px,-56px)','translate(0,0)'],[0,.18,.4,.62,.82,1]],
  fairnewcarpet:[['translate(0,0)','translateY(-8px) rotate(-5deg)','translate(10px,-22px) rotate(5deg)','translate(24px,-42px) rotate(-8deg)','translate(38px,-58px) rotate(5deg)','translate(0,0)'],[0,.18,.4,.62,.82,1]]
 };
 const choreography=actorChoreography[gameKey];
 const actorFrames=choreography?choreography[0].map((transform,i)=>({transform,offset:choreography[1][i]})):[
  {transform:'translate(0,0) rotate(0deg) scale(1)'},
  {transform:'translate('+(-travel.x*.12)+'px,-5px) rotate(-4deg) scale(1.02)',offset:.18},
  {transform:'translate('+travel.x+'px,'+(travel.y-12)+'px) scale(.94)',offset:.48},
  {transform:actionPose,offset:.72},
  {transform:'translate('+travel.x+'px,'+(travel.y-5)+'px) scale(.96)',offset:.88},
  {transform:'translate(0,0) rotate(0deg) scale(1)'}
 ];
 const actorAnimation=actor?.animate(actorFrames,{duration:2350,easing:'cubic-bezier(.2,.72,.24,1)',fill:'both'});
 const armAnimation=arm?.animate([
  {transform:'rotate(0deg)'},{transform:'rotate(-18deg)',offset:.2},
  {transform:'rotate('+a.arm+')',offset:.58},
  {transform:'rotate('+(Number.parseFloat(a.arm)||-80)*.45+'deg)',offset:.78},
  {transform:'rotate(0deg)'}
 ],{duration:2100,easing:'ease-in-out',fill:'both'});
 leftArm?.animate([{transform:'rotate(0deg)'},{transform:'rotate(18deg)',offset:.25},{transform:'rotate(-12deg)',offset:.62},{transform:'rotate(0deg)'}],{duration:1900,easing:'ease-in-out'});
 const motionByGame={
  fairnewcolor:'paint',fairnewhand:'magic',fairnewfruit:'toss',fairnewwhiteball:'kick',fairnewsmallbig:'measure',
  fairnewdoor:'unlock',fairnewpond:'fish',fairnewnest:'nest',fairnewstop:'stop',fairnewsunrise:'sunrise',
  fairnewmoon:'lantern',fairnewbird:'release',fairnewletter:'deliver',fairnewrooster:'feed',fairnewboat:'row',
  fairnewrice:'sow',fairnewleaf:'blow',fairnewrain:'pour',fairnewclock:'wind',fairnewkey:'unlock',
  fairnewshadow:'sweep',fairnewrhythm:'drum',fairnewmoonlady:'wave',fairnewflower:'water',fairnewdoll:'wrap',
  fairnewshell:'search',fairnewcloud:'fan',fairnewpath:'point',fairnewpeak:'climb',fairnewcarpet:'fly'
 };
 const motion=motionByGame[gameKey]||'gesture';
 const toolSequences={
  paint:[{transform:'rotate(-48deg) translate(-10px,4px)'},{transform:'translateX(34px) rotate(28deg)',offset:.35},{transform:'translateX(-24px) rotate(-24deg)',offset:.7},{transform:'none'}],
  magic:[{transform:'scale(.65) rotate(-70deg)'},{transform:'scale(1.55) rotate(110deg)',offset:.45},{transform:'scale(.8) rotate(260deg)',offset:.75},{transform:'none'}],
  toss:[{transform:'translate(-18px,8px) rotate(-35deg)'},{transform:'translate(22px,-38px) rotate(45deg)',offset:.38},{transform:'translate(78px,-72px) rotate(170deg)',offset:.72},{transform:'translate(95px,-60px) rotate(220deg)'}],
  kick:[{transform:'translate(-20px,8px) rotate(-20deg)'},{transform:'translate(8px,10px) rotate(10deg)',offset:.3},{transform:'translate(76px,-28px) rotate(250deg)',offset:.68},{transform:'translate(92px,-12px) rotate(360deg)'}],
  measure:[{transform:'scaleX(.5) rotate(-8deg)'},{transform:'scaleX(1.7) rotate(0deg)',offset:.5},{transform:'scaleX(1.2) rotate(8deg)',offset:.78},{transform:'none'}],
  unlock:[{transform:'translateX(-12px) rotate(-30deg)'},{transform:'translateX(16px) rotate(65deg)',offset:.45},{transform:'translateX(16px) rotate(150deg)',offset:.7},{transform:'none'}],
  fish:[{transform:'translate(-18px,12px) rotate(-30deg)'},{transform:'translate(38px,28px) rotate(28deg)',offset:.42},{transform:'translate(62px,-30px) rotate(-18deg)',offset:.75},{transform:'none'}],
  nest:[{transform:'translateY(12px) rotate(-15deg)'},{transform:'translate(22px,-42px) rotate(12deg)',offset:.5},{transform:'translate(34px,-28px) rotate(0deg)',offset:.76},{transform:'none'}],
  stop:[{transform:'translateX(-25px) rotate(-10deg)'},{transform:'translateX(45px) rotate(8deg)',offset:.42},{transform:'translateX(45px) scale(.7)',offset:.58},{transform:'none'}],
  sunrise:[{transform:'translateY(22px) scale(.8)'},{transform:'translateY(-45px) scale(1.3)',offset:.55},{transform:'translateY(-30px) scale(1.15)',offset:.8},{transform:'none'}],
  lantern:[{transform:'translateY(15px) rotate(-12deg)'},{transform:'translate(18px,-45px) rotate(12deg)',offset:.55},{transform:'translate(22px,-32px) rotate(-5deg)',offset:.8},{transform:'none'}],
  release:[{transform:'translate(-12px,4px) rotate(-25deg)'},{transform:'translate(22px,-32px) rotate(20deg)',offset:.4},{transform:'translate(75px,-70px) rotate(60deg)',offset:.75},{transform:'none'}],
  deliver:[{transform:'translateX(-15px) rotate(-8deg)'},{transform:'translateX(28px) rotate(8deg)',offset:.48},{transform:'translate(55px,-10px) rotate(15deg)',offset:.75},{transform:'none'}],
  feed:[{transform:'translateY(-12px) rotate(-25deg)'},{transform:'translate(20px,28px) rotate(35deg)',offset:.5},{transform:'translate(40px,22px) rotate(65deg)',offset:.75},{transform:'none'}],
  row:[{transform:'rotate(-48deg) translateY(-10px)'},{transform:'rotate(55deg) translateY(12px)',offset:.35},{transform:'rotate(-48deg) translateY(-10px)',offset:.7},{transform:'none'}],
  sow:[{transform:'translateY(-8px) rotate(-12deg)'},{transform:'translate(20px,38px) rotate(38deg)',offset:.55},{transform:'translate(32px,28px) rotate(15deg)',offset:.78},{transform:'none'}],
  blow:[{transform:'translateX(-10px) rotate(-20deg)'},{transform:'translate(45px,-35px) rotate(80deg)',offset:.5},{transform:'translate(72px,-50px) rotate(150deg)',offset:.78},{transform:'none'}],
  pour:[{transform:'rotate(-10deg)'},{transform:'translate(18px,20px) rotate(55deg)',offset:.48},{transform:'translate(30px,25px) rotate(72deg)',offset:.75},{transform:'none'}],
  wind:[{transform:'rotate(-25deg)'},{transform:'rotate(120deg)',offset:.38},{transform:'rotate(260deg)',offset:.72},{transform:'none'}],
  sweep:[{transform:'translateX(-20px) rotate(-25deg)'},{transform:'translateX(38px) rotate(30deg)',offset:.5},{transform:'translateX(65px) rotate(45deg)',offset:.78},{transform:'none'}],
  drum:[{transform:'translateY(-15px) rotate(-30deg)'},{transform:'translate(12px,24px) rotate(45deg)',offset:.3},{transform:'translate(-12px,24px) rotate(-45deg)',offset:.58},{transform:'none'}],
  wave:[{transform:'rotate(-30deg) translateY(10px)'},{transform:'rotate(55deg) translate(22px,-24px)',offset:.5},{transform:'rotate(-20deg) translate(42px,-38px)',offset:.78},{transform:'none'}],
  water:[{transform:'translateY(-12px) rotate(-20deg)'},{transform:'translate(25px,25px) rotate(65deg)',offset:.5},{transform:'translate(42px,30px) rotate(82deg)',offset:.78},{transform:'none'}],
  wrap:[{transform:'scale(.75) rotate(-20deg)'},{transform:'scale(1.2) rotate(30deg)',offset:.45},{transform:'scale(1.05) rotate(-8deg)',offset:.75},{transform:'none'}],
  search:[{transform:'translateY(12px) rotate(-25deg)'},{transform:'translate(18px,34px) rotate(20deg)',offset:.48},{transform:'translate(32px,24px) scale(1.25)',offset:.78},{transform:'none'}],
  fan:[{transform:'rotate(-35deg)'},{transform:'translateX(35px) rotate(30deg)',offset:.5},{transform:'translateX(60px) rotate(-25deg)',offset:.78},{transform:'none'}],
  point:[{transform:'translateX(-10px) rotate(-10deg)'},{transform:'translateX(38px) rotate(15deg)',offset:.5},{transform:'translateX(58px) rotate(-8deg)',offset:.78},{transform:'none'}],
  climb:[{transform:'translateY(14px) rotate(-20deg)'},{transform:'translate(20px,-28px) rotate(35deg)',offset:.45},{transform:'translate(38px,-50px) rotate(-18deg)',offset:.78},{transform:'none'}],
  fly:[{transform:'translateY(12px) rotate(-15deg)'},{transform:'translate(20px,-45px) rotate(20deg)',offset:.45},{transform:'translate(58px,-58px) rotate(-10deg)',offset:.78},{transform:'none'}]
 };
 tool?.animate(toolSequences[motion]||[{transform:'none'},{transform:a.toolPose,offset:.5},{transform:'none'}],{duration:2050,easing:'cubic-bezier(.2,.7,.2,1)',fill:'both'});
 const effectSequences={
  paint:['scale(.5) rotate(-30deg)','scale(1.35) rotate(18deg)','scale(1) rotate(0deg)'],
  toss:['translate(-18px,10px) scale(.7)','translate(52px,-35px) scale(1.25)','translate(70px,8px) scale(.8)'],
  kick:['translate(-15px,8px) scale(.8)','translate(55px,-22px) scale(1.25)','translate(78px,12px) scale(.75)'],
  unlock:['rotate(-45deg) scale(.7)','rotate(90deg) scale(1.3)','rotate(0deg) scale(1)'],
  row:['translateX(-18px) rotate(-15deg)','translateX(30px) rotate(15deg)','translateX(0)'],
  sow:['translateY(20px) scale(.7)','translateY(-12px) scale(1.2)','translateY(0)'],
  pour:['rotate(-20deg) scale(.8)','rotate(35deg) scale(1.25)','rotate(0) scale(1)'],
  drum:['scale(.75) rotate(-15deg)','scale(1.4) rotate(18deg)','scale(1) rotate(0)'],
  climb:['translateY(20px) scale(.7)','translateY(-25px) scale(1.2)','translateY(0)'],
  fly:['translateY(20px) rotate(-12deg)','translateY(-45px) rotate(12deg)','translateY(0) rotate(0)']
 };
 const fxFrames=effectSequences[motion]||['scale(.6) rotate(-12deg)','scale(1.35) rotate(14deg)','scale(1) rotate(0)'];
 prop?.animate([{transform:fxFrames[0],opacity:.7},{transform:fxFrames[1],opacity:1,offset:.55},{transform:fxFrames[2],opacity:1}],{duration:1900,easing:'ease-out'});
 if(target){
  target.classList.add('fair-action-target');
  const targetFrames={
   paint:['scale(.85) rotate(-12deg)','scale(1.18) rotate(10deg)','scale(1)'],
   toss:['translateY(0) rotate(0deg)','translate(18px,-18px) rotate(25deg)','translate(42px,28px) rotate(65deg)'],
   kick:['translateX(0) rotate(0deg)','translate(26px,-12px) rotate(90deg)','translate(48px,18px) rotate(180deg)'],
   unlock:['rotateY(0deg)','rotateY(75deg)','rotateY(0deg)'],
   row:['translateX(-8px) rotate(-5deg)','translateX(8px) rotate(5deg)','translateX(0)'],
   pour:['rotate(-8deg)','rotate(18deg)','rotate(0deg)'],
   drum:['scale(1)','scale(1.12)','scale(.96)'],
   climb:['translateY(0)','translateY(-16px)','translateY(0)'],
   fly:['translateY(0) rotate(0deg)','translateY(-18px) rotate(5deg)','translateY(0) rotate(0deg)']
  }[motion]||['scale(.9)','scale(1.12) rotate(5deg)','scale(1)'];
  target.animate([{transform:targetFrames[0]},{transform:targetFrames[1],offset:.55},{transform:targetFrames[2]}],{duration:2050,easing:'ease-in-out'});
 }
 const fx=stage.querySelector('.fair-actor-effect')||stage.querySelector('.fair-human-scenery-icon');
 if(fx){fx.textContent=a.effect;fx.animate([{transform:'scale(.1) rotate(-35deg)',opacity:0},{transform:'scale(.75) rotate(10deg)',opacity:.8,offset:.3},{transform:'scale(1.4) rotate(18deg)',opacity:1,offset:.65},{transform:'scale(.9) rotate(0)',opacity:0}],{duration:1850,easing:'ease-out'});}
 await wait(2350);
 if(quick){
  const buttons=$all('#mayaGameBody .fair-answer-card');
  buttons[Number(pick)]?.classList.add('quick-choice-picked');
  buttons[winner]?.classList.add('quick-choice-reveal','fair-answer-correct');
  buttons[winner]?.querySelector('.fair-hidden-object')?.classList.add('fair-object-reveal');
  stage.classList.remove('fair-human-action-'+gameKey);
 }
 stage.classList.remove('fair-actor-performing');
 [actorAnimation,armAnimation].filter(Boolean).forEach(animation=>{try{animation.cancel()}catch{}});
}
function fairMiniGame(){
 const FAIR_API_BASE='/api/quiz/';
 const lang=(()=>{const v=localStorage.getItem('maya_language')||'bn';return ['bn','hi','en'].includes(v)?v:'bn'})();
 const T={
 bn:{loading:'লোড হচ্ছে…',score:'তোমার মোট পয়েন্ট',spin:'চরকি ঘোরাও',choose:'একটি বেছে নাও',play:'শুরু করো',result:'খেলার ফল',earned:'পেয়েছ',total:'নতুন মোট',back:'গেমের তালিকায় ফেরত',playAgain:'আবার খেলো',retry:'আবার চেষ্টা করো',correct:'সঠিক হয়েছে!',wrong:'মেলেনি, পয়েন্ট ০',ring:'আংটি ছোড়ো',bamboo:'একটি বাঁশ বেছে নাও',chicken:'একটি খাঁচা বেছে নাও',pot:'একটি হাঁড়ি বেছে নাও',cowrie:'চিত না পট বেছে নাও',hand:'চিট তোলো',horse:'ঘোড়া বেছে নিয়ে দৌড় শুরু করো',fish:'বড়শি ফেলো',card:'লাল বা কালো বেছে তাস উল্টাও',lottery:'১–৯ থেকে নম্বর বেছে লটারি টানো',head:'চিত',tail:'পট',red:'লাল পান',black:'কালো পান',seven:'সাত',loadingError:'লোড হয়নি। আবার চেষ্টা করো।',noFish:'মাছ ওঠেনি',fishUp:'মাছ উঠেছে!',ringYes:'আংটি খুঁটিতে আটকে গেছে!',ringNo:'আংটি আটকায়নি',chickenYes:'খাঁচায় মুরগি ছিল!',chickenNo:'এই খাঁচায় মুরগি ছিল না',horseWin:'এই ঘোড়াটি জিতেছে!',horseLose:'অন্য ঘোড়াটি জিতেছে',cardRed:'লাল তাস',cardBlack:'কালো তাস',pot1:'পাত্র ১',pot2:'পাত্র ২',paanInstruction:'লাল পান থাকা পাত্রটি বেছে নাও। সঠিক হলে ১০০ পয়েন্ট।',cupInstruction:'তিনটি টিনের মধ্যে কোনটিতে বল লাগবে আগে বেছে নাও।',cup:'টিন',boxInstruction:'একটি বাক্স বেছে খোলো।',box:'বাক্স',diceInstruction:'১ থেকে ৬-এর একটি সংখ্যা বেছে নাও।',paanWas:'লাল পান ছিল',ballWas:'বল ছিল'}};
 const U={
 hi:{loading:'लोड हो रहा है…',score:'आपके कुल अंक',spin:'चर्खी घुमाएँ',choose:'एक विकल्प चुनें',play:'शुरू करें',result:'खेल का परिणाम',earned:'आपको मिले',total:'नया कुल',back:'गेम सूची में वापस',playAgain:'फिर से खेलें',retry:'फिर कोशिश करें',correct:'सही जवाब!',wrong:'मेल नहीं हुआ, 0 अंक',ring:'अंगूठी फेंकें',bamboo:'एक बाँस चुनें',chicken:'एक पिंजरा चुनें',pot:'एक मटका चुनें',cowrie:'चित या पट चुनें',hand:'पर्ची निकालें',horse:'घोड़ा चुनकर दौड़ शुरू करें',fish:'काँटा डालें',card:'लाल या काला चुनकर पत्ता पलटें',lottery:'1–9 में से नंबर चुनकर लॉटरी निकालें',head:'चित',tail:'पट',red:'लाल पान',black:'काला पान',seven:'सात',loadingError:'लोड नहीं हुआ। फिर कोशिश करें।',noFish:'मछली नहीं मिली',fishUp:'मछली मिल गई!',ringYes:'अंगूठी खूंटी में फँस गई!',ringNo:'अंगूठी नहीं फँसी',chickenYes:'पिंजरे में मुर्गी थी!',chickenNo:'इस पिंजरे में मुर्गी नहीं थी',horseWin:'यह घोड़ा जीत गया!',horseLose:'दूसरा घोड़ा जीता',cardRed:'लाल पत्ता',cardBlack:'काला पत्ता',pot1:'पात्र 1',pot2:'पात्र 2',paanInstruction:'लाल पान वाला पात्र चुनें। सही होने पर 100 अंक।',cupInstruction:'तीन टिन में से चुनें कि गेंद किससे टकराएगी।',cup:'टिन',boxInstruction:'एक बॉक्स चुनें और खोलें।',box:'बॉक्स',diceInstruction:'1 से 6 में से एक संख्या चुनें।',paanWas:'लाल पान पात्र में था',ballWas:'गेंद कप में थी'},
 en:{loading:'Loading…',score:'Your total points',spin:'Spin the wheel',choose:'Choose one',play:'Play',result:'Game result',earned:'You earned',total:'New total',back:'Back to games',playAgain:'Play again',retry:'Try again',correct:'Correct!',wrong:'No match, 0 points',ring:'Throw the ring',bamboo:'Choose a bamboo',chicken:'Choose a cage',pot:'Choose a pot',cowrie:'Choose heads or tails',hand:'Draw a ticket',horse:'Choose a horse and start the race',fish:'Cast the fishing line',card:'Choose red or black and flip',lottery:'Choose 1–9 and draw the lottery',head:'Heads',tail:'Tails',red:'Red Paan',black:'Black Paan',seven:'Seven',loadingError:'Could not load. Please try again.',noFish:'No fish this time',fishUp:'You caught a fish!',ringYes:'The ring landed on the peg!',ringNo:'The ring missed',chickenYes:'There was a chicken in the cage!',chickenNo:'No chicken in this cage',horseWin:'Your horse won!',horseLose:'Another horse won',cardRed:'Red card',cardBlack:'Black card',pot1:'Pot 1',pot2:'Pot 2',paanInstruction:'Choose the pot with the red paan. Correct choice earns 100 points.',cupInstruction:'Pick which of the three cans the ball will hit.',cup:'Can',boxInstruction:'Choose one box to open.',box:'Box',diceInstruction:'Choose a number from 1 to 6.',paanWas:'Red paan was in pot',ballWas:'The ball was under cup'}
 }[lang]||{};
 const tr=k=>((lang==='bn'?T:lang==='hi'?U:U)[k]||T[k]||k);
 const titleMap={fairwheel:{bn:'চরকি',hi:'चर्खी',en:'Lucky Wheel'},fairpaan:{bn:'লাল পান কালো পান',hi:'लाल पान काला पान',en:'Red Paan / Black Paan'},faircups:{bn:'টিন ক্যান অ্যালি',hi:'टिन कैन अली',en:'Tin Can Alley'},fairbox:{bn:'লাকি বক্স',hi:'लकी बॉक्स',en:'Lucky Box'},fairdice:{bn:'পাশা ক্লিক',hi:'पासा क्लिक',en:'Dice Click'},fairlucky7:{bn:'লাল পান · কালো পান · সাত',hi:'लाल पान · काला पान · सात',en:'Red Paan · Black Paan · Seven'},fairring:{bn:'আংটি ছোড়া',hi:'अंगूठी फेंक',en:'Ring Toss'},fairbamboo:{bn:'বাঁশ ধরা',hi:'बाँस पकड़ो',en:'Bamboo Pick'},fairchicken:{bn:'মুরগির খাঁচা',hi:'मुर्गी का पिंजरा',en:'Chicken Cage'},fairpot:{bn:'মাটির হাঁড়ি ভাঙা',hi:'मटका फोड़',en:'Pot Break'},faircowrie:{bn:'কড়ি খেলা',hi:'कौड़ी खेल',en:'Cowrie Toss'},fairhand:{bn:'হাতের ভাগ্য',hi:'हाथ की किस्मत',en:'Lucky Hand'},fairhorse:{bn:'ঘোড়দৌড়',hi:'घुड़दौड़',en:'Horse Race'},fairfishing:{bn:'বড়শি দিয়ে মাছ ধরা',hi:'मछली पकड़ना',en:'Fishing'},faircard:{bn:'তাসের রং ধরা',hi:'ताश का रंग',en:'Card Color'},fairlottery:{bn:'নম্বর লটারি',hi:'नंबर लॉटरी',en:'Number Lottery'}};
 Object.entries(QUICK_GAME_DEFS).forEach(([k,d])=>{titleMap[k]=d.title});
 const title=(titleMap[gameKey]||{})[lang]||(titleMap[gameKey]||{}).bn||gameKey;
 const esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let busy=false,choice=null;
 const scoreMarkup='<div class="fair-score-card"><span>'+tr('score')+'</span><strong id="fairTotal">'+currentPoints+'</strong></div>';
 const spin='<div id="fairSpinner" class="fair-spinner-wrap" hidden><span class="fair-spinner"></span><span>'+tr('loading')+'</span></div>';
 let markup=scoreMarkup+'<div class="maya-game-status" id="fairStatus">'+tr('choose')+'</div>'+spin;
 if(!QUICK_GAME_DEFS[gameKey]&&gameKey!=='fairpot')markup+=fairActorStageMarkup(gameKey,lang,title);
 const btn=(id,label)=>'<button type="button" class="maya-game-action fair-main-btn" id="'+id+'">'+label+'</button>';
 const picks=(arr,cls='fair-pick-grid')=>'<div class="'+cls+'">'+arr.map((a,i)=>'<button type="button" class="fair-pick" data-fair-choice="'+i+'">'+a+'</button>').join('')+'</div>';
 if(QUICK_GAME_DEFS[gameKey]){const fallback=QUICK_GAME_DEFS[gameKey].options[lang]||QUICK_GAME_DEFS[gameKey].options.bn;const opts=Array.isArray(fairScenePlan?.options)&&fairScenePlan.options.length===3?fairScenePlan.options:fallback;markup+=quickSceneMarkup(gameKey,lang,fairScenePlan?.prompt||title,opts)}
 else if(gameKey==='fairwheel') markup+='<div class="fair-wheel" id="fairWheel"><div class="fair-wheel-labels">'+[0,10,20,50,0,100,5,0].map((v,i)=>'<span style="transform:rotate('+(i*45)+'deg) translateY(-94px) rotate('+(-i*45)+'deg)">'+v+'</span>').join('')+'</div><div class="fair-wheel-hub">MAYA</div></div>'+btn('fairSpin',tr('spin'));
 else if(gameKey==='fairpaan') markup+='<div class="fair-pots"><button type="button" data-fair-choice="0" class="fair-pot"><span class="fair-pot-lid">🍃</span><b>'+tr('pot1')+'</b></button><button type="button" data-fair-choice="1" class="fair-pot"><span class="fair-pot-lid">🍃</span><b>'+tr('pot2')+'</b></button></div><p class="maya-game-note">'+tr('paanInstruction')+'</p>';
 else if(gameKey==='faircups') markup+='<p class="maya-game-note">'+tr('cupInstruction')+'</p><div class="tin-alley-stage" id="tinAlleyStage"><div class="tin-alley-banner">🎯 TIN CAN ALLEY</div><div class="tin-alley-cans">'+[1,2,3].map((n,i)=>'<button type="button" class="tin-can" data-fair-choice="'+i+'" aria-label="'+tr('cup')+' '+n+'"><span class="tin-can-rim"></span><span class="tin-can-number">'+n+'</span><span class="tin-can-shine"></span></button>').join('')+'</div><div class="tin-alley-throw-line"><span class="tin-alley-ball">⚾</span><span class="tin-alley-target-line"></span></div><div class="tin-alley-ground"></div><p class="tin-alley-caption">'+(lang==='en'?'Pick a can. The host will throw a ball at one!':lang==='hi'?'एक टिन चुनें। किरदार एक पर गेंद फेंकेगा!':'একটি টিন বেছে নাও। চরিত্রটি একটিতে বল ছুড়বে!')+'</p></div>';
 else if(gameKey==='fairbox') markup+='<p class="maya-game-note">'+tr('boxInstruction')+'</p><div class="fair-boxes">'+Array.from({length:9},(_,i)=>'<button type="button" class="fair-box" data-fair-choice="'+i+'">🎁<small>'+(i+1)+'</small></button>').join('')+'</div>';
 else if(gameKey==='fairdice') markup+='<p class="maya-game-note">'+tr('diceInstruction')+'</p>'+picks([1,2,3,4,5,6],'fair-dice-picks')+'<div class="fair-dice-face" id="fairDiceFace">⚀</div>'+btn('fairRoll','🎲');
 else if(gameKey==='fairlucky7') markup+='<div class="fair-lucky7-wheel-wrap"><div class="fair-lucky7-wheel" id="fairLuckyWheel"><span>🍃 '+tr('red')+'</span><span>🍃 '+tr('black')+'</span><span>7</span></div></div>'+picks(['🍃 '+tr('red'),'🍃 '+tr('black'),'7 '+tr('seven')],'fair-lucky7-choices')+btn('fairLuckySpin',tr('spin'));
 else if(gameKey==='fairring') markup+='<div class="fair-hero-icon">🎯</div>'+btn('fairRing',tr('ring'));
 else if(gameKey==='fairbamboo') markup+='<p class="maya-game-note">'+tr('bamboo')+'</p>'+picks(['🎋 1','🎋 2','🎋 3','🎋 4','🎋 5']);
 else if(gameKey==='fairchicken') markup+='<p class="maya-game-note">'+tr('chicken')+'</p>'+picks(['🐔 1','🐔 2','🐔 3','🐔 4']);
 else if(gameKey==='fairpot') markup+=potBreakSceneMarkup(lang,title);
 else if(gameKey==='faircowrie') markup+='<p class="maya-game-note">'+tr('cowrie')+'</p>'+picks(['🪙 '+tr('head'),'🪙 '+tr('tail')])+btn('fairCowriePlay',tr('play'));
 else if(gameKey==='fairhand') markup+='<div class="fair-hero-icon">✋ 📜</div>'+btn('fairHand',tr('hand'));
 else if(gameKey==='fairhorse') markup+='<p class="maya-game-note">'+tr('horse')+'</p><div class="fair-horse-race" id="fairHorseRace">'+[1,2,3,4].map((n,i)=>'<button type="button" class="fair-horse-lane fair-pick" data-fair-choice="'+i+'"><b>'+n+'</b><span class="fair-track-line"></span><span class="fair-horse-runner">🐎</span><small>'+((lang==='en')?'HORSE ':lang==='hi'?'घोड़ा ':'ঘোড়া ')+n+'</small></button>').join('')+'</div>'+btn('fairHorsePlay',tr('play'));
 else if(gameKey==='fairfishing') markup+='<div class="fair-hero-icon">🎣 🐟</div>'+btn('fairFish',tr('fish'));
 else if(gameKey==='faircard') markup+='<div class="fair-playing-card" id="fairPlayingCard">🂠</div>'+picks(['🔴 '+tr('red'),'⚫ '+tr('black')])+btn('fairCardPlay',tr('play'));
 else if(gameKey==='fairlottery') markup+='<p class="maya-game-note">'+tr('lottery')+'</p>'+picks([1,2,3,4,5,6,7,8,9])+btn('fairLotteryPlay',tr('play'));
 body(markup);
 if(QUICK_GAME_DEFS[gameKey]){
  const stage=$('#fairCharacterStage'),cards=$all('#mayaGameBody .fair-answer-card');
  if(stage){
   stage.classList.add('fair-human-intro');
   (async()=>{
    await wait(550);
    stage.classList.add('fair-demo-active');
    const art=stage.querySelector('.fair-world-art');
    if(art){art.animate([{transform:'translateY(8px) scale(.92)',opacity:.55},{transform:'translateY(0) scale(1.04)',opacity:1},{transform:'translateY(0) scale(1)'}],{duration:900,easing:'cubic-bezier(.2,.8,.2,1)'});}
    await wait(950);
    stage.classList.remove('fair-human-intro');
    stage.classList.add('fair-human-ready');
    cards.forEach(card=>card.disabled=false);
    statusBox.textContent=lang==='en'?'The host has demonstrated the challenge. Make your choice!':lang==='hi'?'किरदार ने खेल दिखा दिया। अब अपना चुनाव करें!':'চরিত্রটি খেলার নমুনা দেখিয়েছে। এবার নিজের উত্তর বেছে নাও!';
   })();
  }
 }
 const statusBox=$('#fairStatus'),spinner=$('#fairSpinner');
 function setBusy(on){busy=on;spinner.hidden=!on;$('#mayaGameBody').querySelectorAll('button').forEach(b=>b.disabled=on)}
 function resultTitle(d){
  if(QUICK_GAME_DEFS[gameKey]){const fallback=QUICK_GAME_DEFS[gameKey].options[lang]||QUICK_GAME_DEFS[gameKey].options.bn;const opts=Array.isArray(fairScenePlan?.options)&&fairScenePlan.options.length===3?fairScenePlan.options:fallback;const chosen=opts[Number(d.selected_choice)]||'';const winning=opts[Number(d.winning_choice)]||'';return d.result==='win'?'🎉 '+chosen+' — '+(lang==='en'?'Correct!':lang==='hi'?'सही जवाब!':'মিলেছে!'):'🔎 '+(lang==='en'?'You chose':lang==='hi'?'आपने चुना':'তুমি বেছেছ')+' '+chosen+' · '+(lang==='en'?'Correct option':lang==='hi'?'सही विकल्प':'সঠিকটি')+' '+winning}
  if(gameKey==='fairlucky7')return tr('result')+': '+[tr('red'),tr('black'),tr('seven')][d.winning]+(d.correct?' · '+tr('correct'):' · '+tr('wrong'));
  if(gameKey==='fairring')return d.caught?tr('ringYes'):tr('ringNo');
  if(gameKey==='fairbamboo')return '🎋 '+d.value+' '+(lang==='en'?'points':lang==='hi'?'अंक':'পয়েন্ট')+' · '+d.values.join(' / ');
  if(gameKey==='fairchicken')return d.correct?tr('chickenYes'):tr('chickenNo');
  if(gameKey==='fairpot')return d.correct?(lang==='en'?'🏺 You smashed the chosen pot!':lang==='hi'?'🏺 आपने सही मटका चुना!':'🏺 ঠিক হাঁড়িটাই ভেঙেছে!'):(lang==='en'?'The other pot broke.':lang==='hi'?'दूसरा मटका टूटा।':'অন্য হাঁড়িটি ভেঙেছে।');
  if(gameKey==='faircowrie')return (d.side===0?tr('head'):tr('tail'))+(d.correct?' · '+tr('correct'):' · '+tr('wrong'));
  if(gameKey==='fairhand')return '📜 '+d.ticket_points+' '+(lang==='en'?'points':lang==='hi'?'अंक':'পয়েন্ট');
  if(gameKey==='fairhorse')return d.correct?tr('horseWin'):tr('horseLose');
  if(gameKey==='fairfishing')return d.fish?tr('fishUp')+' · '+d.weight_points:tr('noFish');
  if(gameKey==='faircard')return (d.color===0?tr('cardRed'):tr('cardBlack'))+(d.correct?' · '+tr('correct'):' · '+tr('wrong'));
  if(gameKey==='fairlottery')return '🎱 '+d.number+(d.correct?' · '+tr('correct'):' · '+tr('wrong'));
  if(gameKey==='fairwheel')return '🎡 '+d.value+' '+(lang==='en'?'points':lang==='hi'?'अंक':'পয়েন্ট');
  if(gameKey==='fairpaan')return (d.correct?'🎉 ':'')+tr('paanWas')+' '+(Number(d.pot_index)+1)+' '+tr('pot1').replace('1','')+'.';
  if(gameKey==='faircups')return d.correct?'🎉 '+tr('correct'):tr('ballWas')+' '+(Number(d.ball_index)+1)+' '+tr('cup')+'.';
  if(gameKey==='fairbox')return '🎁 '+d.value+' '+(lang==='en'?'points':lang==='hi'?'अंक':'পয়েন্ট');
  if(gameKey==='fairdice')return '🎲 '+d.rolled+(d.correct?' · '+tr('correct'):' · '+tr('wrong'));
  return tr('result');
 }
 function showResult(d){
  settled=true;active=false;const positive=Number(d.awarded_points)||0;currentPoints=Number(d.points)||currentPoints;
  recordGameHistory(gameKey,{result:d.correct||d.won||d.caught||d.fish?'win':positive>0?'win':'loss',points:positive,total:currentPoints,choice:choice});
  const quickAgain=!!QUICK_GAME_DEFS[gameKey];
  $('#mayaGameBody').innerHTML='<div class="fair-score-card"><span>'+tr('score')+'</span><strong>'+currentPoints+'</strong></div><div class="maya-fair-result"><strong>'+esc(resultTitle(d))+'</strong><b class="fair-award">'+(positive?'+':'')+positive+' '+(lang==='en'?'points':lang==='hi'?'अंक':'পয়েন্ট')+'</b><span>'+tr('total')+': '+currentPoints+'</span><button type="button" class="maya-game-action" id="mayaGameHistoryOpen">'+(lang==='en'?'Game History':lang==='hi'?'खेल इतिहास':'খেলার হিস্ট্রি')+'</button><button type="button" class="maya-game-action" id="mayaGameDone">'+tr(quickAgain?'playAgain':'back')+'</button></div>';
  $('#mayaGameHistoryOpen').addEventListener('click',openGameHistory);$('#mayaGameDone').addEventListener('click',()=>{if(quickAgain)start(gameKey);else closeOverlay()});window.dispatchEvent(new Event('maya:game-points-updated'));
 }
 const dialogueThemes={
 fairnewcolor:['রঙের ওস্তাদ','रंगों के उस्ताद','color maestro','রঙের রহস্য','रंगों का राज़','the color mystery'],
 fairnewhand:['হাতসাফাইওয়ালা','हाथों के खिलाड़ी','hand trickster','হাতের চাল','हाथ की चाल','the hand trick'],
 fairnewfruit:['ফলওয়ালা','फलवाला','fruit seller','মিষ্টি ফল','मीठा फल','the sweet fruit'],
 fairnewwhiteball:['বলবাজ','गेंदबाज़','ball wizard','সাদা বল','सफेद गेंद','the white ball'],
 fairnewsmallbig:['সংখ্যার জাদুকর','नंबरों के जादूगर','number wizard','ছোট-বড় হিসাব','छोटा-बड़ा हिसाब','the size puzzle'],
 fairnewdoor:['চাবিওয়ালা','चाबीवाला','key keeper','রহস্যের দরজা','रहस्यमय दरवाज़ा','the mystery door'],
 fairnewpond:['জেলেমশাই','मछुआरे','fisherman','পুকুরের মাছ','तालाब की मछली','the pond fish'],
 fairnewnest:['বাসার পাহারাদার','घोंसले के रखवाले','nest keeper','লুকোনো ডিম','छिपा अंडा','the hidden egg'],
 fairnewstop:['সময়ের দারোগা','समय के दरोगा','time keeper','থামার মুহূর্ত','रुकने का पल','the perfect stop'],
 fairnewsunrise:['সূর্যদাদা','सूरज भैया','sunshine host','ভোরের আলো','सुबह की रोशनी','the sunrise glow'],
 fairnewmoon:['চাঁদের বুড়ি','चाँद वाली दादी','moon granny','জোছনার টুকরো','चाँदनी का टुकड़ा','the moonlight'],
 fairnewbird:['বনবন্ধু','जंगल के दोस्त','forest friend','ডালে বসা পাখি','डाली की चिड़िया','the little bird'],
 fairnewletter:['ডাকপিয়ন কাকু','डाकिया काका','postman','গোপন চিঠি','गुप्त चिट्ठी','the secret letter'],
 fairnewrooster:['মোরগমশাই','मुर्गा महाराज','rooster chief','কুঁকড়ু-কুঁ রহস্য','कुकड़ूँ-कूँ का राज़','the rooster'],
 fairnewboat:['মাঝি ভাই','माँझी भैया','boatman','হারানো ঘাট','खोया घाट','the hidden boat'],
 fairnewrice:['কৃষাণি দিদি','किसान दीदी','farmer','সোনালি ধান','सुनहरी धान','the golden rice'],
 fairnewleaf:['পাতাপরি','पत्ती परी','leaf fairy','পাতার নিচের চমক','पत्ते का सरप्राइज़','the leaf surprise'],
 fairnewrain:['বৃষ্টির মাস্টার','बारिश के उस्ताद','rain master','দুষ্টু ফোঁটা','शरारती बूँद','the cheeky raindrop'],
 fairnewclock:['ঘড়িওয়ালা কাকা','घड़ीसाज़ काका','clockmaker','ঘড়ির কাঁটা','घड़ी की सुई','the clock hands'],
 fairnewkey:['চাবির রক্ষক','चाबी के रखवाले','key guardian','তালার গোপন','ताले का राज़','the lock mystery'],
 fairnewshadow:['ছায়ার জাদুকর','परछाईं के जादूगर','shadow wizard','নাচুনে ছায়া','नाचती परछाईं','the dancing shadow'],
 fairnewrhythm:['তালগুরু','ताल गुरु','rhythm master','ঢুমতানা তাল','ढम-ताना ताल','the secret beat'],
 fairnewmoonlady:['তারার ঠাকুমা','तारों वाली दादी','star granny','তারার ঝিলিক','तारों की चमक','the star sparkle'],
 fairnewflower:['ফুলওয়ালি','फूलवाली','flower seller','ফুলের ঝুড়ি','फूलों की टोकरी','the flower basket'],
 fairnewdoll:['পুতুলকারিগর','गुड़िया बनाने वाले','doll maker','পুতুলের দুষ্টুমি','गुड़िया की शरारत','the runaway doll'],
 fairnewshell:['ঝিনুককন্যা','सीप परी','shell mermaid','ঝিনুকের ভেতর','सीप के अंदर','the secret shell'],
 fairnewcloud:['মেঘশিল্পী','बादल कलाकार','cloud artist','তুলোর মেঘ','रुई जैसे बादल','the fluffy cloud'],
 fairnewpath:['পথপ্রদর্শক','राह दिखाने वाले','pathfinder','গোলকধাঁধার পথ','भूलभुलैया की राह','the maze path'],
 fairnewpeak:['পর্বতারোহী','पर्वतारोही','mountain climber','চূড়ার রহস্য','चोटी का राज़','the summit secret'],
 fairnewcarpet:['জিনমশাই','जिन्न मियाँ','genie','উড়ন্ত কার্পেট','उड़ता कालीन','the flying carpet']
 };
 const dialogueTemplates={
 bn:['আরে দাঁড়াও দাঁড়াও, রহস্যটা তো এখনই ফাঁস করছি!','হি হি! এমন মুখ করো না, একটু পরেই সব জানা যাবে!','চোখ দুটো খোলা রাখো, আজ কিন্তু চালাকি কম নয়!','ও বাবা, কী টানটান উত্তেজনা! দেখি কী হয়!','একটু ধৈর্য ধরো, মজাটা এখনো বাকি!','তোমার আন্দাজ দেখে আমি তো অবাক!','চুপিচুপি খবর নিচ্ছি, গোপনটা কোথায় লুকোল!','এই যে, রহস্যের গিঁট খুলতে শুরু করেছি!','হাসি থামাও, এবার আসল কাণ্ডটা দেখো!','উফ্‌, এমন রহস্য আমিও রোজ পাই না!','একটু অপেক্ষা, আমার জাদু-চোখ কাজ করছে!','তোমার পছন্দটা মনে রাখলাম, এবার দেখি কী বেরোয়!','আহা, কী দারুণ চাল! ফলটা খুলেই বলছি!','কেউ নড়বে না, রহস্যের পর্দা উঠছে!','এই খেলায় ভাগ্য আর বুদ্ধির লড়াই জমে গেছে!','ওই যে, গোপন খবরটা প্রায় হাতে এসে গেছে!','একটু টুকটাক পরীক্ষা করি, তারপর ফয়সালা!','হাসতে হাসতে কাজ করছি, কিন্তু নজর একদম ঠিক জায়গায়!','তোমার চোখকে আজ কঠিন পরীক্ষা দিলাম!','দেখি, তোমার বাছাই আমাকে চমকে দিতে পারে কি না!','আরে বাহ, কী সুন্দর আন্দাজ! এবার সত্যিটা দেখি!','রহস্যটা পালাতে চাইছে, আমি ধরে ফেলছি!','একটু থামো, পর্দার পেছনে কী আছে বুঝে নিই!','এই যে, গোপন বাক্সের খবর নিয়ে ফিরছি!','তোমার ধৈর্যের পরীক্ষা নিচ্ছি না কিন্তু… একটু নিচ্ছি!','চমক আসছে, চোখের পলক ফেলো না!','ওহো, ব্যাপারটা বেশ জমজমাট হয়ে উঠেছে!','আমার কানেও রহস্যের ফিসফাস পৌঁছে গেছে!','শেষ হাসিটা কার হবে, একটু পরেই জানা যাবে!','এই তো, রহস্যের তালায় হাত দিলাম!','দেখি দেখি, ভাগ্য আজ কার সঙ্গে হাত মেলায়!','হুঁম, আমার হিসাব বলছে চমকটা কাছেই!','একটু নাচানাচি হলো, এবার সত্যি কথা বলি!','তোমার বাছা জায়গাটা নিয়ে বেশ কৌতূহল হচ্ছে!','আহা, রহস্যের গন্ধ পাচ্ছি—খুলে দিচ্ছি!','ফলাফল আসছে, ধৈর্য ধরো বীর খেলোয়াড়!'],
 hi:['अरे ठहरिए, राज़ अभी खोलता हूँ!','ही ही! इतना मत घबराइए, मज़ा अभी बाकी है!','आँखें खुली रखिए, आज चाल बड़ी निराली है!','वाह, कितना रोमांच है! देखते हैं क्या निकलता है!','ज़रा सब्र कीजिए, असली तमाशा बाकी है!','आपका अंदाज़ देखकर मैं भी चौंक गया!','चुपके से सुराग ढूँढ रहा हूँ, राज़ कहाँ छिपा है!','लीजिए, रहस्य की गाँठ खुलने लगी!','हँसी रोकिए, अब असली कमाल देखिए!','उफ़, ऐसा रहस्य रोज़ कहाँ मिलता है!','एक पल रुकिए, मेरी जादुई नज़र काम कर रही है!','आपकी पसंद याद रख ली, अब देखते हैं क्या निकलता है!','वाह, क्या चाल चली! नतीजा अभी बताता हूँ!','कोई हिलेगा नहीं, राज़ का पर्दा उठने वाला है!','इस खेल में किस्मत और अक़्ल की भिड़ंत है!','सुराग बस हाथ लगने ही वाला है!','थोड़ी जाँच कर लूँ, फिर फैसला सुनाऊँगा!','मज़ाक अपनी जगह, मेरी नज़र बिल्कुल सही है!','आज आपकी आँखों की कड़ी परीक्षा है!','देखें, आपका चुनाव मुझे चौंकाता है या नहीं!','अरे वाह, बढ़िया अंदाज़ा! अब सच देखते हैं!','राज़ भाग रहा है, मैं पकड़ने वाला हूँ!','एक पल ठहरिए, पर्दे के पीछे झाँक लूँ!','गुप्त डिब्बे की खबर लेकर आता हूँ!','आपका सब्र परख नहीं रहा… बस थोड़ा सा!','सरप्राइज़ आ रहा है, पलक मत झपकाइए!','ओहो, मामला तो बड़ा मज़ेदार हो गया!','मेरे कानों तक भी राज़ की फुसफुसाहट आई!','आख़िरी हँसी किसकी होगी, अभी पता चलेगा!','लीजिए, रहस्य के ताले को छू लिया!','देखें, किस्मत आज किससे हाथ मिलाती है!','हम्म, मेरा हिसाब कहता है चमत्कार पास है!','थोड़ा नाच हुआ, अब सच बताता हूँ!','आपकी चुनी जगह का राज़ जानने की उत्सुकता है!','वाह, राज़ की खुशबू आ रही है—खोलता हूँ!','नतीजा आ रहा है, धीरज रखिए खिलाड़ी!'],
 en:['Hold that thought—the mystery is nearly out!','Hehe, don’t look so worried; the fun is just starting!','Keep those eyes open; I have a cheeky trick today!','What a suspenseful moment—let’s see what turns up!','A little patience, the best part is still coming!','Your guess has even surprised me!','I’m hunting for a tiny clue. Where did the secret hide?','There we go, the mystery knot is coming undone!','Save the giggles; the big reveal is next!','Whew, I don’t get a puzzle like this every day!','One moment, my magic eyes are at work!','I’ve noted your pick. Let’s see what it brings!','What a clever move! I’m checking the result now!','Nobody move—the curtain is about to rise!','Luck and cleverness are having a proper face-off!','The clue is almost in my hands!','Let me do a tiny inspection, then I’ll call it!','I’m joking around, but my eyes are on the prize!','Your eyes are getting a champion-level test today!','Let’s see if your choice can surprise me!','Well played! Now let’s uncover the truth!','The secret is trying to escape; I’m catching it!','Hold on while I peek behind the curtain!','I’m back in a tick with the secret-box news!','I’m not testing your patience… well, maybe a little!','A surprise is coming—don’t blink!','Oho, this is getting delightfully dramatic!','I can hear the mystery whispering already!','We’ll soon know who gets the last laugh!','I’ve got my hand on the mystery lock!','Let’s see who luck decides to high-five today!','Hmm, my calculations say a surprise is nearby!','A little shuffle, and now for the truth!','I’m curious about the spot you picked!','Aha, I can smell a secret. Let’s open it!','The result is on its way, brave player!']
 };
 const lastDialogueIndex={};
 function characterDialogue(key,language){
  const theme=dialogueThemes[key]||dialogueThemes.fairnewcolor,templates=dialogueTemplates[language]||dialogueTemplates.bn;
  let idx=Math.floor(Math.random()*templates.length);if(lastDialogueIndex[key]===idx)idx=(idx+1+Math.floor(Math.random()*(templates.length-1)))%templates.length;lastDialogueIndex[key]=idx;
  const role=theme[language==='bn'?0:language==='hi'?1:2],thing=theme[language==='bn'?3:language==='hi'?4:5];
  const prefixes=language==='bn'?[role+' বলছে, ',role+' মশাই হাজির—',role+' হেসে বলছে, ']:language==='hi'?[role+' कहता है, ',role+' जी आ गए—',role+' हँसकर बोले, ']:[role+' says, ',role+' is here—',role+' grins, '];
  return prefixes[idx%3]+templates[idx]+' '+(language==='bn'?' '+thing+'-এর রহস্যটা খুলছি!':language==='hi'?' '+thing+' का राज़ खोलता हूँ!':' Let’s uncover '+thing+'!');
 }
 async function animateTinCanAlley(d,pick,language){
  const stage=$('#tinAlleyStage'),ball=stage?.querySelector('.tin-alley-ball'),cans=$all('#tinAlleyStage .tin-can');
  if(!stage||!ball)return;
  const hit=Math.max(0,Math.min(2,Number(d.ball_index)||0));
  cans[Number(pick)]?.classList.add('tin-can-predicted');
  stage.classList.add('tin-alley-windup');
  await wait(420);
  const from=ball.getBoundingClientRect(),to=cans[hit].getBoundingClientRect();
  const dx=to.left+to.width/2-from.left-from.width/2,dy=to.top+to.height/2-from.top-from.height/2;
  ball.animate([{transform:'translate(0,0) scale(1)',opacity:1},{transform:'translate('+dx+'px,'+dy+'px) scale(.62)',opacity:1}],{duration:760,easing:'cubic-bezier(.18,.7,.25,1)',fill:'forwards'});
  await wait(760);
  cans[hit].classList.add('tin-can-hit');
  cans[hit].animate([{transform:'translateY(0) rotate(0deg)'},{transform:'translate(12px,-16px) rotate(28deg)',offset:.35},{transform:'translate(32px,40px) rotate(92deg)'}],{duration:620,easing:'cubic-bezier(.2,.7,.3,1)',fill:'forwards'});
  await wait(250);
  if(hit!==Number(pick))cans[Number(pick)]?.classList.add('tin-can-miss-highlight');
  stage.classList.remove('tin-alley-windup');stage.classList.add('tin-alley-impact');
  await wait(450);
 }

 const QUICK_CHALLENGE_MOTION={
 fairnewcolor:['🎨','translate(20px,-8px) rotate(-8deg)','scale(1.18) rotate(-8deg)'],fairnewhand:['✨','translate(8px,-12px) rotate(9deg)','scale(.8) rotate(18deg)'],fairnewfruit:['🧺','translate(26px,0) rotate(-5deg)','translateY(-18px) scale(1.15)'],fairnewwhiteball:['💫','translate(34px,-12px) rotate(-14deg)','translate(20px,10px) rotate(130deg)'],fairnewsmallbig:['📏','translate(15px,-4px) rotate(3deg)','scale(1.22)'],fairnewdoor:['🔓','translate(24px,0) rotate(-8deg)','rotateY(78deg) scale(.94)'],fairnewpond:['💦','translate(24px,12px) rotate(12deg)','translateY(12px) scale(1.1)'],fairnewnest:['🐣','translate(12px,-12px) rotate(-8deg)','translateY(-14px) scale(1.12)'],fairnewstop:['⏱️','translate(18px,0)','scale(1.25)'],fairnewsunrise:['🌞','translate(12px,-18px) rotate(-5deg)','translateY(-15px) scale(1.2)'],fairnewmoon:['🌙','translate(22px,-10px) rotate(8deg)','rotateY(180deg)'],fairnewbird:['🪽','translate(18px,-18px) rotate(-8deg)','translate(22px,-28px) rotate(20deg)'],fairnewletter:['📨','translate(28px,0) rotate(4deg)','translateY(-18px) rotate(12deg)'],fairnewrooster:['🐓','translate(12px,-5px) rotate(5deg)','translateY(-12px) rotate(-10deg)'],fairnewboat:['🌊','translate(18px,6px) rotate(-6deg)','translateX(22px) rotate(5deg)'],fairnewrice:['🌾','translate(20px,0) rotate(-8deg)','rotate(18deg) scale(1.12)'],fairnewleaf:['🍃','translate(12px,-8px) rotate(8deg)','translate(25px,-18px) rotate(140deg)'],fairnewrain:['🌧️','translate(15px,0) rotate(-8deg)','translateY(15px) scale(1.1)'],fairnewclock:['🕰️','translate(15px,-4px) rotate(12deg)','rotate(45deg) scale(1.12)'],fairnewkey:['🔑','translate(20px,0) rotate(-10deg)','rotate(65deg)'],fairnewshadow:['🌘','translate(12px,-8px) rotate(12deg)','scale(1.25) skewX(-12deg)'],fairnewrhythm:['🎵','translateY(-12px) rotate(5deg)','scale(1.15) rotate(-12deg)'],fairnewmoonlady:['🌟','translate(15px,-18px) rotate(-12deg)','scale(1.3) rotate(24deg)'],fairnewflower:['🌺','translate(20px,-5px) rotate(8deg)','scale(1.18) rotate(-12deg)'],fairnewdoll:['🧸','translate(18px,0) rotate(-10deg)','rotate(24deg) scale(1.14)'],fairnewshell:['🫧','translate(18px,12px) rotate(8deg)','translateY(-18px) scale(1.2)'],fairnewcloud:['☁️','translate(18px,-8px) rotate(-6deg)','scale(1.28)'],fairnewpath:['🧭','translate(22px,0) rotate(12deg)','translateX(12px) rotate(18deg)'],fairnewpeak:['🏔️','translate(18px,-20px) rotate(-8deg)','translateY(-12px) scale(1.12)'],fairnewcarpet:['🪄','translate(26px,-24px) rotate(-10deg)','translateY(-18px) rotate(-8deg)']
 };
 async function animateQuickChallenge(d,pick,lang){
  // Use the same full-body actor rig, but let each game's own action definition
  // drive its pose, arm angle, held prop and target reveal.
  await animateFairGameAction(d,pick,lang);
 }

 async function play(pick){
  if(busy||settled||!active)return;
  choice=pick;setBusy(true);statusBox.textContent=characterDialogue(gameKey,lang);
  try{
   const quick=!!QUICK_GAME_DEFS[gameKey];
   const d=await api(FAIR_API_BASE+encodeURIComponent(uid())+(quick?'/game/fair/quick-play':'/game/fair/play'),{match_id:matchId,game:gameKey,choice:pick});
   if(gameKey==='fairpot')await animatePotBreak(d,pick,lang);
   else if(gameKey==='faircups')await animateTinCanAlley(d,pick,lang);
   else if(QUICK_GAME_DEFS[gameKey])await animateQuickChallenge(d,pick,lang);
   else await animateFairGameAction(d,pick,lang);
   const scene=$('#mayaGameBody');scene.classList.add('fair-playing-'+gameKey);
   if(gameKey==='fairring'){const icon=$('#mayaGameBody .fair-hero-icon');if(icon){icon.classList.add('ring-throwing');icon.textContent='🪃';await wait(850);icon.textContent=d.caught?'🎯':'💨';icon.classList.add(d.caught?'scene-success':'scene-miss')}}
   if(gameKey==='fairbamboo'){const b=$all('.fair-pick')[Number(pick)];if(b){b.classList.add('bamboo-shake');await wait(850);b.classList.add('scene-reveal')}}
   if(gameKey==='fairchicken'){const b=$all('.fair-pick')[Number(pick)];if(b){b.classList.add('cage-opening');await wait(750);b.textContent=Number(pick)===Number(d.chicken_cage)?'🐔':'🪹';b.classList.add('scene-reveal')}}
   if(gameKey==='faircowrie'){const b=$all('.fair-pick')[Number(pick)];if(b){b.classList.add('coin-flipping');await wait(750);b.textContent=Number(d.side)===0?'🪙 '+tr('head'):'🪙 '+tr('tail')}}
   if(gameKey==='fairhand'){const icon=$('#mayaGameBody .fair-hero-icon');if(icon){icon.classList.add('hand-drawing');await wait(850);icon.textContent='📜 '+d.ticket_points+' ✨'}}
   if(gameKey==='fairfishing'){const icon=$('#mayaGameBody .fair-hero-icon');if(icon){icon.classList.add('fishing-cast');await wait(1100);icon.textContent=d.fish?'🐟 🎣':'💦 🎣'}}
   if(gameKey==='fairwheel'){const w=$('#fairWheel');w.style.transform='rotate('+(1440+(360-(Number(d.segment)*45+22.5)))+'deg)';await wait(1550)}
   if(gameKey==='fairlucky7'){const w=$('#fairLuckyWheel');w.style.transform='rotate('+(1440+(360-(Number(d.winning)*120+60)))+'deg)';await wait(1550)}
   if(gameKey==='faircups'){$all('.fair-cup').forEach((b,i)=>{if(i===Number(d.ball_index))b.classList.add('cup-reveal')});await wait(300)}
   
   if(gameKey==='faircard'){$('#fairPlayingCard').textContent=d.color===0?'🟥':'⬛';$('#fairPlayingCard').classList.add('flipped');await wait(350)}
   if(gameKey==='fairhorse'){const race=$('#fairHorseRace');race.classList.add('race-running');$all('.fair-horse-lane').forEach((b,i)=>{b.classList.toggle('horse-selected',i===Number(pick));b.classList.toggle('horse-winner',i===Number(d.winner));b.classList.toggle('horse-loser',i!==Number(d.winner));const runner=b.querySelector('.fair-horse-runner');if(runner)runner.style.setProperty('--race-delay',(i*90)+'ms')});await wait(2350);race.classList.remove('race-running')}
   if(gameKey==='fairlottery'){const p=$all('.fair-pick')[pick-1];p.classList.add('lottery-open');await wait(300)}
   showResult(d);
  }catch(e){busy=false;spinner.hidden=true;$('#mayaGameBody').querySelectorAll('button').forEach(b=>b.disabled=false);statusBox.textContent=tr('loadingError');}
 }
 const pickButtons=$all('#mayaGameBody [data-fair-choice]');
 if(QUICK_GAME_DEFS[gameKey])pickButtons.forEach(b=>b.addEventListener('click',()=>play(Number(b.dataset.fairChoice))));
 if(['fairpaan','faircups','fairbox','fairbamboo','fairchicken','fairpot'].includes(gameKey))pickButtons.forEach(b=>b.addEventListener('click',()=>play(Number(b.dataset.fairChoice))));
 if(gameKey==='fairwheel')$('#fairSpin').addEventListener('click',()=>play('spin'));
 if(gameKey==='fairdice'){let v=null;pickButtons.forEach(b=>b.addEventListener('click',()=>{v=Number(b.dataset.fairChoice);pickButtons.forEach(x=>x.classList.toggle('selected',x===b))}));$('#fairRoll').addEventListener('click',()=>{if(v!==null)play(v+1)})}
 if(gameKey==='fairlucky7'){let v=null;pickButtons.forEach(b=>b.addEventListener('click',()=>{v=Number(b.dataset.fairChoice);pickButtons.forEach(x=>x.classList.toggle('selected',x===b))}));$('#fairLuckySpin').addEventListener('click',()=>{if(v!==null)play(v)})}
 if(gameKey==='fairring')$('#fairRing').addEventListener('click',()=>play('throw'));
 if(gameKey==='faircowrie'){let v=null;pickButtons.forEach(b=>b.addEventListener('click',()=>{v=Number(b.dataset.fairChoice);pickButtons.forEach(x=>x.classList.toggle('selected',x===b))}));$('#fairCowriePlay').addEventListener('click',()=>{if(v!==null)play(v)})}
 if(gameKey==='fairhand')$('#fairHand').addEventListener('click',()=>play('draw'));
 if(gameKey==='fairhorse'){let v=null;pickButtons.forEach(b=>b.addEventListener('click',()=>{v=Number(b.dataset.fairChoice);pickButtons.forEach(x=>x.classList.toggle('selected',x===b))}));$('#fairHorsePlay').addEventListener('click',()=>{if(v!==null)play(v)})}
 if(gameKey==='fairfishing')$('#fairFish').addEventListener('click',()=>play('cast'));
 if(gameKey==='faircard'){let v=null;pickButtons.forEach(b=>b.addEventListener('click',()=>{v=Number(b.dataset.fairChoice);pickButtons.forEach(x=>x.classList.toggle('selected',x===b))}));$('#fairCardPlay').addEventListener('click',()=>{if(v!==null)play(v)})}
 if(gameKey==='fairlottery'){let v=null;pickButtons.forEach(b=>b.addEventListener('click',()=>{v=Number(b.dataset.fairChoice);pickButtons.forEach(x=>x.classList.toggle('selected',x===b))}));$('#fairLotteryPlay').addEventListener('click',()=>{if(v!==null)play(v)})}
}
const $all=s=>Array.from(document.querySelectorAll(s));
function localizeFairMenu(){
 const lang=['bn','hi','en'].includes(localStorage.getItem('maya_language'))?localStorage.getItem('maya_language'):'bn';
 const names={bn:{fairwheel:'চরকি',fairpaan:'লাল পান কালো পান',faircups:'টিন ক্যান অ্যালি',fairbox:'লাকি বক্স',fairdice:'পাশা ক্লিক',fairlucky7:'লাল পান · কালো পান · সাত',fairring:'আংটি ছোড়া',fairbamboo:'বাঁশ ধরা',fairchicken:'মুরগির খাঁচা',fairpot:'মাটির হাঁড়ি ভাঙা',faircowrie:'কড়ি খেলা',fairhand:'হাতের ভাগ্য',fairhorse:'ঘোড়দৌড়',fairfishing:'মাছ ধরা',faircard:'তাসের রং ধরা',fairlottery:'নম্বর লটারি'},hi:{fairwheel:'चर्खी',fairpaan:'लाल पान काला पान',faircups:'टिन कैन अली',fairbox:'लकी बॉक्स',fairdice:'पासा क्लिक',fairlucky7:'लाल पान · काला पान · सात',fairring:'अंगूठी फेंक',fairbamboo:'बाँस पकड़ो',fairchicken:'मुर्गी का पिंजरा',fairpot:'मटका फोड़',faircowrie:'कौड़ी खेल',fairhand:'हाथ की किस्मत',fairhorse:'घुड़दौड़',fairfishing:'मछली पकड़ना',faircard:'ताश का रंग',fairlottery:'नंबर लॉटरी'},en:{fairwheel:'Lucky Wheel',fairpaan:'Red Paan / Black Paan',faircups:'Tin Can Alley',fairbox:'Lucky Box',fairdice:'Dice Click',fairlucky7:'Red Paan · Black Paan · Seven',fairring:'Ring Toss',fairbamboo:'Bamboo Pick',fairchicken:'Chicken Cage',fairpot:'Pot Break',faircowrie:'Cowrie Toss',fairhand:'Lucky Hand',fairhorse:'Horse Race',fairfishing:'Fishing',faircard:'Card Color',fairlottery:'Number Lottery'}}[lang];
 Object.entries(QUICK_GAME_DEFS).forEach(([k,d])=>{names[k]=d.title[lang]});
 document.querySelectorAll('[data-maya-game]').forEach(b=>{const k=b.dataset.mayaGame;if(names[k]){const label=b.querySelector('b');if(label)label.textContent=names[k]}});
 const heading=document.querySelector('.quiz-games-heading');
 if(heading){const copy={bn:['GAMES ZONE','মেলার আনন্দে খেলো, আনন্দ ভাগ করো।'],hi:['गेम ज़ोन','मेले के खेलों का आनंद लें और खुशियाँ बाँटें।'],en:['GAMES ZONE','Enjoy the fair games and share the fun.']}[lang];heading.innerHTML='<strong>'+copy[0]+'</strong><small>'+copy[1]+'</small>'}
 const disclaimer=document.querySelector('#mayaFairDisclaimer');
 if(disclaimer){disclaimer.textContent={bn:'MAYABANDHAN টিমের পক্ষ থেকে: এই গেমগুলো শুধুই বিনোদন ও আনন্দের জন্য তৈরি। খেলায় জেতা বা পয়েন্ট পাওয়া সম্পূর্ণ অনিশ্চিত; কোনো জয় বা নির্দিষ্ট ফলের নিশ্চয়তা নেই। সবাই দায়িত্বশীলভাবে খেলুন এবং আনন্দ ভাগ করে নিন।',hi:'MAYABANDHAN टीम की ओर से: ये गेम केवल मनोरंजन और आनंद के लिए हैं। जीत या अंक मिलना पूरी तरह अनिश्चित है; किसी जीत या परिणाम की गारंटी नहीं है। कृपया जिम्मेदारी से खेलें और खुशियाँ बाँटें।',en:'From the MAYABANDHAN Team: These games are for entertainment and fun only. Winning or earning points is uncertain; no win or specific result is guaranteed. Please play responsibly and enjoy the fun.'}[lang]}
}
localizeFairMenu();
document.addEventListener('change',e=>{if(e.target&&e.target.id==='language')setTimeout(localizeFairMenu,0)});
document.addEventListener('click',e=>{const g=e.target.closest('[data-maya-game]');if(g){e.preventDefault();start(g.dataset.mayaGame)}});
window.addEventListener('maya:game-points-updated',()=>{if($('#quizModal')&&!$('#quizModal').classList.contains('hidden')){const b=$('#quizBoardTab');if(b?.classList.contains('active'))b.click()}});
window.mayaGames={start,exit};
})();