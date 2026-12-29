(()=>{
'use strict';
const $=s=>document.querySelector(s);
const words={
en:{open:'MAYA ELITE',play:'MAYA ELITE',board:'Leaderboard',points:'Your points',next:'Next questions in',same:'Same questions for everyone',q:'Question',rules:'Answer any 2 questions free each day across all categories. Your 2 free answers reset at 12:00 AM India time. After that, get a Subscription for unlimited quiz answers. Browsing and viewing all quiz categories remains free.',top:'Top 200 Quiz Leaderboard',hint:'The top 10 members with at least 5 points receive a green verification tick. Points reset at 12:00 AM India time on the 1st of each month.',loading:'Loading…',correct:'Correct! +5 points',wrong:'Wrong answer. Correct answer:',empty:'No quiz questions are available.',me:'Your current rank',pts:'points',season:(n,d)=>'Season '+n+' · '+d+' days remaining',close:'Close',error:'Could not load quiz. Try again.',roundEnded:'This quiz round has ended. New questions are ready.',alreadyAnswered:'You have already answered this question.',shortage:'The question bank is not large enough for this round. New questions are being prepared.',complete:'You have completed all five questions in this round.'},
bn:{open:'MAYA ELITE',play:'MAYA ELITE',board:'লিডারবোর্ড',points:'তোমার পয়েন্ট',next:'নতুন প্রশ্ন আসবে',same:'সবার জন্য একই প্রশ্ন',q:'প্রশ্ন',rules:'প্রতিদিন সব ক্যাটাগরি মিলিয়ে যেকোনো ২টি প্রশ্নের উত্তর ফ্রি। ভারতীয় সময় রাত ১২টায় আবার ২টি ফ্রি উত্তর পাবেন। এরপর আনলিমিটেড খেলতে Subscription নিন। কুইজ দেখা ও ক্যাটাগরি ব্রাউজ করা ফ্রি।',top:'শীর্ষ ২০০ কুইজ লিডারবোর্ড',hint:'কমপক্ষে ৫ পয়েন্ট পাওয়া শীর্ষ ১০ জন সবুজ যাচাইকরণ টিক পাবেন। প্রতি মাসের ১ তারিখ ভারতীয় সময় রাত ১২টায় পয়েন্ট রিসেট হবে।',loading:'লোড হচ্ছে…',correct:'সঠিক! +৫ পয়েন্ট',wrong:'ভুল উত্তর। সঠিক উত্তর:',empty:'এখন কোনো প্রশ্ন নেই।',me:'তোমার বর্তমান র‍্যাঙ্ক',pts:'পয়েন্ট',season:(n,d)=>'সিজন '+n+' · আর '+d+' দিন বাকি',close:'বন্ধ করুন',error:'কুইজ লোড হয়নি। আবার চেষ্টা করো।',roundEnded:'এই কুইজ রাউন্ড শেষ হয়েছে। নতুন প্রশ্ন তৈরি হয়েছে।',alreadyAnswered:'এই প্রশ্নের উত্তর তুমি আগেই দিয়েছ।',shortage:'এই রাউন্ডের জন্য পর্যাপ্ত নতুন প্রশ্ন নেই। নতুন প্রশ্ন প্রস্তুত করা হচ্ছে।',complete:'এই রাউন্ডের পাঁচটি প্রশ্নই শেষ হয়েছে।'},
hi:{open:'MAYA ELITE',play:'MAYA ELITE',board:'लीडरबोर्ड',points:'आपके पॉइंट',next:'अगले सवाल',same:'सभी के लिए वही सवाल',q:'प्रश्न',rules:'सभी श्रेणियों को मिलाकर हर दिन कोई भी 2 सवालों के जवाब मुफ़्त। भारतीय समय रात 12 बजे फिर 2 मुफ़्त जवाब मिलेंगे। इसके बाद अनलिमिटेड खेलने के लिए Subscription लें। क्विज़ देखना और श्रेणियाँ ब्राउज़ करना मुफ़्त है।',top:'शीर्ष 200 क्विज़ लीडरबोर्ड',hint:'कम से कम 5 पॉइंट पाने वाले शीर्ष 10 सदस्यों को हरा सत्यापन टिक मिलेगा। हर महीने की 1 तारीख को भारतीय समय रात 12 बजे पॉइंट रीसेट होंगे।',loading:'लोड हो रहा है…',correct:'सही! +5 पॉइंट',wrong:'गलत जवाब। सही जवाब:',empty:'अभी कोई सवाल नहीं है।',me:'आपकी वर्तमान रैंक',pts:'पॉइंट',season:(n,d)=>'सीज़न '+n+' · '+d+' दिन बाकी',close:'बंद करें',error:'क्विज़ लोड नहीं हुआ। फिर कोशिश करें.',roundEnded:'यह क्विज़ राउंड समाप्त हो गया है। नए सवाल तैयार हैं।',alreadyAnswered:'आप इस सवाल का जवाब पहले ही दे चुके हैं।',shortage:'इस राउंड के लिए पर्याप्त नए सवाल नहीं हैं। नए सवाल तैयार किए जा रहे हैं।',complete:'इस राउंड के सभी पाँच सवाल पूरे हो गए हैं।'}
};
let lang='bn',data=null,view='play',busy=false,loading=false,refresh=null,clock=null,advance=null,reloadCycle=false,boardRequest=0,reloadAfterAnswer=false,roundRetryAt=0,seasonTick=0,questionRetryCount=0;
const activityItems=[
 ['logic_lab','🧠','যুক্তি ও বিশ্লেষণ','Logic & Analysis','तर्क और विश्लेषण'],
 ['science_frontier','🔬','বিজ্ঞান ও আবিষ্কার','Science & Discovery','विज्ञान और खोज'],
 ['world_history','🏛️','ইতিহাস ও সভ্যতা','History & Civilizations','इतिहास और सभ्यताएँ'],
 ['world_geography','🌍','ভূগোল ও বিশ্ব','Geography & World','भूगोल और विश्व'],
 ['math_challenge','➗','গণিত ও সংখ্যা','Mathematics & Numbers','गणित और संख्याएँ'],
 ['space_quest','🪐','মহাকাশ ও জ্যোতির্বিজ্ঞান','Space & Astronomy','अंतरिक्ष और खगोल'],
 ['life_science','🧬','জীববিজ্ঞান ও প্রকৃতি','Biology & Nature','जीवविज्ञान और प्रकृति'],
 ['language_literature','📚','সাহিত্য ও ভাষা','Literature & Language','साहित्य और भाषा'],
 ['technology_cyber','💻','প্রযুক্তি ও কম্পিউটার','Technology & Computing','तकनीक और कंप्यूटिंग'],
 ['mystery_reasoning','🕵️','রহস্য ও কঠিন ধাঁধা','Mystery & Riddles','रहस्य और कठिन पहेलियाँ']
];
let activityCompleted=new Set(),activityBusy=new Set();
function activityText(item){return item[lang==='bn'?2:lang==='hi'?4:3]}
function renderActivities(){
 const grid=$('#quizActivitiesGrid');if(!grid)return;grid.replaceChildren();
 activityItems.forEach(item=>{
  const b=document.createElement('button');
  b.type='button';b.className='quiz-activity-card';b.disabled=activityBusy.has(item[0]);
  const title=document.createElement('strong');title.textContent=item[1]+' '+activityText(item);
  const reward=document.createElement('span');reward.textContent=lang==='bn'?'৫ প্রশ্ন':lang==='hi'?'५ सवाल':'5 questions';
  b.append(title,reward);b.dataset.quizCategory=item[0];b.setAttribute('data-quiz-category',item[0]);b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();openActivityGame(item)});grid.appendChild(b);
 });
}
let currentGame=null,currentAnswer='',categoryRoundTimer=null,categoryNextRoundAt=0,categoryBusy=false,categoryData=null,categoryRequestToken=0;
function closeCategoryGame(){const modal=$('#quizGameModal');if(modal)modal.classList.add('hidden');clearInterval(categoryRoundTimer);categoryRoundTimer=null;categoryBusy=false}
window.mayaCloseQuizCategoryGame=closeCategoryGame;
function openActivityGame(item){
 currentGame=item[0];
 const bn=lang==='bn',hi=lang==='hi';
 const copy=bn?{loading:'লোড হচ্ছে…',done:'এই ১০ মিনিটের রাউন্ডের পাঁচটি প্রশ্ন শেষ। নতুন প্রশ্নের জন্য অপেক্ষা করুন।',error:'প্রশ্ন লোড হয়নি। আবার চেষ্টা করুন',retry:'আবার চেষ্টা করুন'}:hi?{loading:'लोड हो रहा है…',done:'इस 10 मिनट के राउंड के पाँचों सवाल पूरे हुए। नए सवालों की प्रतीक्षा करें।',error:'सवाल लोड नहीं हुए। फिर कोशिश करें',retry:'फिर कोशिश करें'}:{loading:'Loading questions…',done:'All five questions in this 10-minute round are complete. Wait for the next round.',error:'Questions could not load. Try again',retry:'Try again'};
 let modal=$('#quizGameModal');
 if(!modal){
  modal=document.createElement('div');modal.id='quizGameModal';modal.className='quiz-game-modal hidden';
  modal.innerHTML='<section class="quiz-game-panel" role="dialog" aria-modal="true" aria-labelledby="quizGameTitle"><header><b id="quizGameTitle"></b><button id="quizGameClose" type="button" aria-label="Close">×</button></header><div id="quizGameBody" aria-live="polite"></div></section>';
  document.documentElement.appendChild(modal);
  modal.addEventListener('click',e=>{if(e.target===modal)closeCategoryGame()});
  modal.querySelector('#quizGameClose').addEventListener('click',closeCategoryGame);
 }
 const title=modal.querySelector('#quizGameTitle'),body=modal.querySelector('#quizGameBody');
 title.textContent=activityText(item);
 // Open synchronously on the tap; network loading starts only after the overlay is visible.
 modal.classList.remove('hidden');body.textContent=copy.loading;
 clearInterval(categoryRoundTimer);
 const requestToken=++categoryRequestToken;
 async function loadCategoryRound(){
  body.textContent=copy.loading;
  try{
   const result=await api('/api/quiz/'+encodeURIComponent(uid())+'/category/'+encodeURIComponent(item[0])+'?language='+lang,{cache:'no-store'});
   if(modal.classList.contains('hidden')||currentGame!==item[0]||requestToken!==categoryRequestToken)return;
   categoryData=result;
   const scoreNode=$('#quizPoints');
   if(scoreNode)scoreNode.textContent=Number(categoryData.points||0);
   if(data){data.points=Number(categoryData.points||0);data.normal_points=Number(categoryData.normal_points??categoryData.points??0);data.gold_points=Number(categoryData.gold_points||0);}
   renderPointBreakdown(categoryData);
   categoryNextRoundAt=Date.now()+Math.max(1,Number(categoryData?.seconds_remaining||600))*1000;
   showQuestion();
  }catch(e){
   if(modal.classList.contains('hidden'))return;
   body.replaceChildren();const msg=document.createElement('p');msg.className='quiz-game-error';msg.textContent=e.message||copy.error;
   const retry=document.createElement('button');retry.type='button';retry.className='quiz-game-choice';retry.textContent=copy.retry;retry.onclick=loadCategoryRound;
   body.append(msg,retry);categoryNextRoundAt=Date.now()+15000;
  }
 }
 function showQuestion(){
  const qs=categoryData?.questions||[],idx=Number(categoryData?.next_index||0),question=qs[idx];
  if(!question){body.textContent=copy.done;return}
  body.replaceChildren();
  const count=document.createElement('small');count.className='quiz-game-count';count.textContent=(lang==='bn'?'প্রশ্ন ':lang==='hi'?'प्रश्न ':'Question ')+(idx+1)+' / 5';body.appendChild(count);
  const prompt=document.createElement('p');prompt.className='quiz-category-question';prompt.textContent=question.text;body.appendChild(prompt);
  const options=document.createElement('div');options.className='quiz-game-controls';
  question.options.forEach((label,n)=>{
   const b=document.createElement('button');b.type='button';b.className='quiz-game-choice';b.textContent=label;
   b.onclick=async()=>{
    if(categoryBusy||question.answered)return;
    categoryBusy=true;options.querySelectorAll('button').forEach(x=>x.disabled=true);
    try{
     const result=await api('/api/quiz/'+encodeURIComponent(uid())+'/category/'+encodeURIComponent(item[0])+'/answer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question_id:question.id,choice:n,cycle_id:categoryData.cycle_id,language:lang})});
     b.classList.add(result.correct?'correct':'wrong');if(!result.correct)options.querySelectorAll('button')[result.correct_index]?.classList.add('correct');
     question.answered=true;categoryData.next_index++;categoryData.points=Number(result.points??categoryData.points??0);
     categoryData.normal_points=Number(result.normal_points??categoryData.points);
     categoryData.gold_points=Number(result.gold_points||0);
     if(data){data.points=categoryData.points;data.normal_points=categoryData.normal_points;data.gold_points=categoryData.gold_points;}
     const scoreNode=$('#quizPoints');if(scoreNode)scoreNode.textContent=categoryData.points;
     renderPointBreakdown(categoryData);
     setTimeout(()=>{if(!modal.classList.contains('hidden'))showQuestion()},650);
    }catch(e){
     options.querySelectorAll('button').forEach(x=>x.disabled=false);
     const err=document.createElement('p');err.className='quiz-game-error';err.textContent=e.message||copy.error;body.appendChild(err);
    }finally{categoryBusy=false}
   };
   options.appendChild(b);
  });
  body.appendChild(options);
 }
 loadCategoryRound();
 categoryRoundTimer=setInterval(()=>{
  if(modal.classList.contains('hidden')){clearInterval(categoryRoundTimer);categoryRoundTimer=null;return}
  if(Date.now()>=categoryNextRoundAt&&!categoryBusy)loadCategoryRound();
 },1000);
}
async function loadActivities(){
 try{const result=await api('/api/quiz/'+encodeURIComponent(uid())+'/activities',{cache:'no-store'});activityCompleted=new Set(result.completed||[]);renderActivities()}
 catch(e){console.warn('Quiz activities unavailable',e)}
}
async function claimActivity(feature){
 if(activityBusy.has(feature)||activityCompleted.has(feature))return;
 activityBusy.add(feature);renderActivities();
 try{
  const result=await api('/api/quiz/'+encodeURIComponent(uid())+'/activity',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({feature})});
  activityCompleted.add(feature);if(data)data.points=result.points;
  $('#quizPoints').textContent=result.points;
  renderActivities();
  if(view==='board')leaderboard();
  $('#quizFeedback').textContent=result.already_claimed?(lang==='bn'?'আজকের পয়েন্ট আগেই নেওয়া হয়েছে।':lang==='hi'?'आज का पॉइंट पहले ही लिया जा चुका है।':'Today’s point was already claimed.'):(lang==='bn'?'অভিনন্দন! +১ পয়েন্ট যোগ হয়েছে।':lang==='hi'?'बधाई! +1 पॉइंट जुड़ गया।':'Great! +1 point added.');
 }catch(e){$('#quizFeedback').textContent=e.message||tr().error}
 finally{activityBusy.delete(feature);renderActivities()}
}

const tr=()=>words[lang]||words.en;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>localStorage.getItem('maya_uid')||'';
async function api(url,opt={}){const h=new Headers(opt.headers||{}),token=localStorage.getItem('maya_remember_token');if(token)h.set('X-Maya-Remember',token);const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),18000);let r;try{r=await fetch(url,{credentials:'same-origin',...opt,headers:h,signal:controller.signal})}catch(e){if(e.name==='AbortError')throw Error(tr().error);throw e}finally{clearTimeout(timeout)}let j={};try{j=await r.json()}catch{}if(!r.ok){const detail=String(j.detail||'');if(r.status===402)throw Error(detail.includes('আজকের ২টি')?(lang==='bn'?'আজকের ২টি ফ্রি উত্তর শেষ। আনলিমিটেড কুইজ খেলতে Subscription নিন।':lang==='hi'?'आज के 2 मुफ़्त जवाब पूरे हुए। अनलिमिटेड क्विज़ के लिए Subscription लें।':'Your 2 free answers for today are used. Subscribe for unlimited quiz answers.'):(lang==='bn'?'এই ফিচার ব্যবহার করতে সক্রিয় সাবস্ক্রিপশন দরকার।':lang==='hi'?'इस सुविधा के लिए सक्रिय सब्सक्रिप्शन ज़रूरी है।':'An active subscription is required for this feature.'));if(detail.includes('quiz round has ended'))throw Error(tr().roundEnded);if(detail.includes('already answered'))throw Error(tr().alreadyAnswered);throw Error(tr().error)}return j}
function applyLang(){const selected=$('#language')?.value||localStorage.getItem('maya_language')||window.mayaReferralLanguage||document.documentElement.lang||'bn';lang=['bn','hi','en'].includes(selected)?selected:'en';window.mayaReferralLanguage=lang;const t=tr();const quizOpen=$('#quizOpen');if(quizOpen){quizOpen.innerHTML='<span class="maya-elite-sticker" aria-hidden="true">🏆</span><span class="maya-elite-label">MAYA ELITE</span>';quizOpen.setAttribute('aria-label','MAYA ELITE')}$('#quizHeading').textContent=t.play;$('#quizPlayTab').textContent=t.play;$('#quizBoardTab').textContent=t.board;$('#quizPointsLabel').textContent=t.points;$('#quizCycleLabel').textContent=t.same;$('#quizRules').textContent=t.rules;$('#quizActivitiesTitle').textContent=lang==='bn'?'কুইজ ক্যাটাগরি':lang==='hi'?'क्विज़ श्रेणियाँ':'Quiz Categories';$('#quizActivitiesHint').textContent=lang==='bn'?'সব ক্যাটাগরি থেকে প্রতিদিন ২টি উত্তর ফ্রি · রাত ১২টায় রিসেট · এরপর Subscription-এ আনলিমিটেড':lang==='hi'?'सभी श्रेणियों से रोज़ 2 जवाब मुफ़्त · रात 12 बजे रीसेट · फिर Subscription पर अनलिमिटेड':'2 free answers daily across all categories · reset at midnight · then unlimited with Subscription';renderActivities();$('#quizBoardTitle').textContent=t.top;$('#quizBoardHint').textContent=t.hint;$('#quizClose').setAttribute('aria-label',t.close);$('#quizModal')?.setAttribute('aria-label',lang==='bn'?'কুইজ':lang==='hi'?'क्विज़':'Quiz');if(data)render()}
function renderSeason(){
 const box=$('#quizSeasonInfo');if(!box)return;
 const parts=new Intl.DateTimeFormat('en-US',{timeZone:'Asia/Kolkata',year:'numeric',month:'numeric'}).formatToParts(new Date());
 const year=Number(parts.find(x=>x.type==='year')?.value||2026),month=Number(parts.find(x=>x.type==='month')?.value||12);
 const nextUtc=Date.UTC(year+(month===12?1:0),month===12?0:month,1)-330*60000;
 const end=nextUtc;
 const n=Math.max(1,(year*12+month)-(2026*12+12)+1);
 let ms=Math.max(0,end-Date.now()),d=Math.floor(ms/86400000);ms%=86400000;
 const h=Math.floor(ms/3600000);ms%=3600000;const m=Math.floor(ms/60000);ms%=60000;const s=Math.floor(ms/1000);
 const label=lang==='bn'?'সিজন':lang==='hi'?'सीज़न':'Season';
 const day=lang==='bn'?'দিন':lang==='hi'?'दिन':'d';
 box.textContent=label+' '+Math.max(n,Number(data?.season_number||n))+' · '+d+day+' '+String(h).padStart(2,'0')+':'+String(m).padStart(2,'0')+':'+String(s).padStart(2,'0');
}
function open(){if(!uid())return;$('#quizModal').classList.remove('hidden');document.body.classList.add('modal-open');renderSeason();load();timers()}
function close(){ $('#quizModal').classList.add('hidden');document.body.classList.remove('modal-open');clearInterval(refresh);clearInterval(clock);clearTimeout(advance)}
async function loadGameUsage(){
 const box=$('#quizGameLimit');if(!box||!uid())return;
 box.textContent=lang==='bn'?'গেমের সীমা দেখা হচ্ছে…':lang==='hi'?'गेम सीमा देखी जा रही है…':'Checking game limit…';
 try{
  const usage=await api('/api/quiz/'+encodeURIComponent(uid())+'/game/usage',{cache:'no-store'});
  if(usage.unlimited){box.textContent=lang==='bn'?'আপনার Subscription সক্রিয় · আনলিমিটেড গেম':lang==='hi'?'आपका Subscription सक्रिय है · अनलिमिटेड गेम':'Subscription active · Unlimited games';}
  else{
   const played=Number(usage.played_today||0),remaining=Number(usage.remaining||0);
   box.textContent=lang==='bn'?'আজকের ফ্রি গেম: '+played+'/3 · বাকি '+remaining+' বার':lang==='hi'?'आज के मुफ़्त गेम: '+played+'/3 · '+remaining+' बाकी':'Free games today: '+played+'/3 · '+remaining+' left';
  }
 }catch(e){box.textContent='';}
}
function selectView(v){view=v;$('#quizPlayView').classList.toggle('hidden',v!=='play');$('#quizGamesView')?.classList.toggle('hidden',v!=='games');$('#quizLeaderboardView').classList.toggle('hidden',v!=='board');$('#quizPlayTab').classList.toggle('active',v==='play');$('#quizGamesTab')?.classList.toggle('active',v==='games');$('#quizBoardTab')?.classList.toggle('active',v==='board');$('#quizPlayTab').setAttribute('aria-selected',String(v==='play'));$('#quizGamesTab')?.setAttribute('aria-selected',String(v==='games'));$('#quizBoardTab').setAttribute('aria-selected',String(v==='board'));if(v==='board')leaderboard();if(v==='games')loadGameUsage();}
function renderPointBreakdown(source){const el=$('#quizPointsBreakdown');const normal=Number(source?.normal_points??source?.points??0),gold=Number(source?.gold_points||0);const score=$('#quizPoints');if(score)score.classList.toggle('maya-gold-points',gold>0);if(!el)return;const normalLabel=lang==='bn'?'সাধারণ':lang==='hi'?'सामान्य':'Normal';el.textContent=normalLabel+' '+normal+(gold>0?'  +'+gold+' GOLD':'');}
function render(){const t=tr(),qs=data.questions||[],i=data.next_index||0,q=qs[i];$('#quizPoints').textContent=data.points||0;renderPointBreakdown(data);$('#quizQuestionCount').textContent=t.q+' '+Math.min(i+1,5)+' / 5';if(!q){$('#quizQuestionText').textContent=data.bank_shortage?t.shortage:(i>=5?t.complete:t.empty);$('#quizOptions').replaceChildren();$('#quizFeedback').textContent='';return}$('#quizQuestionText').textContent=q.text;const box=$('#quizOptions');box.replaceChildren();q.options.forEach((label,n)=>{const b=document.createElement('button');b.className='quiz-option';b.type='button';b.textContent=label;b.disabled=!!q.answered;b.onclick=()=>submit(q.id,n,b);box.appendChild(b)});$('#quizFeedback').textContent=''}
async function load(){if(!uid())return;if(busy){reloadAfterAnswer=true;return}if(loading)return;loading=true;const requestedLang=lang;try{if(!data)$('#quizQuestionText').textContent=tr().loading;const result=await api('/api/quiz/'+encodeURIComponent(uid())+'?language='+requestedLang,{cache:'no-store'});if(requestedLang!==lang){reloadAfterAnswer=true;return}data=result;reloadCycle=false;roundRetryAt=0;questionRetryCount=0;render();renderSeason();loadActivities();if(view==='board')leaderboard()}catch(e){reloadCycle=false;const host=$('#quizQuestionText');host.textContent=e.message||tr().error;if(e.message===tr().error&&questionRetryCount===0){questionRetryCount=1;host.textContent=lang==='bn'?'আবার লোড হচ্ছে…':lang==='hi'?'फिर से लोड हो रहा है…':'Retrying…';setTimeout(()=>{if(!$('#quizModal')?.classList.contains('hidden'))load()},700)}else{const retry=document.createElement('button');retry.type='button';retry.className='quiz-load-retry';retry.textContent=lang==='bn'?'আবার চেষ্টা করুন':lang==='hi'?'फिर कोशिश करें':'Try again';retry.onclick=()=>{questionRetryCount=0;data=null;load()};host.append(' ',retry)}console.error(e)}finally{loading=false;if(reloadAfterAnswer&&!busy){reloadAfterAnswer=false;load()}}}
async function submit(id,choice,button){if(busy||!data)return;busy=true;$('#quizOptions').querySelectorAll('button').forEach(b=>b.disabled=true);try{const r=await api('/api/quiz/'+encodeURIComponent(uid())+'/answer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question_id:id,choice,cycle_id:data.cycle_id,language:lang})});if(r.correct){button.classList.add('correct');$('#quizFeedback').textContent=tr().correct}else{button.classList.add('wrong');const b=$('#quizOptions').querySelectorAll('button')[r.correct_index];b?.classList.add('correct');$('#quizFeedback').textContent=tr().wrong+' '+r.correct_answer}$('#quizPoints').textContent=r.points;data.points=r.points;data.normal_points=r.normal_points??r.points;data.gold_points=r.gold_points??0;renderPointBreakdown(r);data.questions[data.next_index].answered=true;data.next_index++;advance=setTimeout(()=>{busy=false;if(reloadAfterAnswer){reloadAfterAnswer=false;load()}else if(data.next_index>=5)load();else render()},900)}catch(e){$('#quizFeedback').textContent=e.message||tr().error;$('#quizOptions').querySelectorAll('button').forEach(b=>b.disabled=false);busy=false;if(e.message===tr().roundEnded||e.message===tr().alreadyAnswered){load();return}if(reloadAfterAnswer){reloadAfterAnswer=false;load()}}}
async function leaderboard(retry=0){if(!uid())return;const request=++boardRequest,requestedLang=lang,box=$('#quizLeaderboard');if(!box.children.length)box.innerHTML='<p class="ref-loading">'+esc(tr().loading)+'</p>';box.setAttribute('aria-busy','true');try{const d=await api('/api/quiz/'+encodeURIComponent(uid())+'/leaderboard?language='+requestedLang,{cache:'no-store'});if(request!==boardRequest||requestedLang!==lang)return;const ownNormal=Number(d.me.normal_points??d.me.points??0),ownGold=Number(d.me.gold_points||0),ownTotal=Number(d.me.points||0);$('#quizOwnRank').innerHTML=esc(tr().me)+': #'+esc(d.me.rank||'—')+' · <span class="'+(ownGold>0?'maya-gold-points':'maya-normal-points')+'">'+ownTotal+'</span> '+esc(tr().pts)+' ('+ownNormal+(ownGold>0?' <span class="maya-gold-points">+'+ownGold+' GOLD</span>':'')+')';box.replaceChildren();(d.leaderboard||[]).forEach(u=>{const row=document.createElement('div');row.className='ref-leader-row quiz-board-row'+(Number(u.rank)>=1&&Number(u.rank)<=3?' ref-leader-podium ref-leader-podium-'+Number(u.rank):'');const tier=u.membership_tier||'Starter Member',tierKey=window.mayaReferralTierKey?window.mayaReferralTierKey(tier):'starter-member',tierIcon=window.mayaReferralTierIcon?window.mayaReferralTierIcon(tier):'',tierLabel=window.mayaReferralTierLabel?window.mayaReferralTierLabel(tier):tier;const fullName=String(u.name||'Member'),shortName=fullName.length>14?fullName.slice(0,7)+'…'+fullName.slice(-5):fullName;const initials=String(u.name||'M').trim().split(/\s+/).slice(0,2).map(x=>x[0]||'').join('').toUpperCase()||'M';const avatarFallback=String(u.avatar||'').trim()||initials;const photo=u.avatar_url?'<span class="ref-leader-avatar-initial">'+esc(avatarFallback)+'</span><img class="ref-leader-avatar" data-avatar-url="'+esc(u.avatar_url)+'" alt="'+esc(u.name)+'" loading="lazy">':'<span class="ref-leader-avatar-initial">'+esc(avatarFallback)+'</span>';const hasTick=!!(u.admin_verified||u.quiz_verified||u.referral_verified),tick=u.pro_active?'<span class="live-verified-badge maya-pro-verified-tick" aria-label="MAYABANDHAN Pro verified">✓</span>':hasTick?'<span class="live-verified-badge '+(u.admin_verified?'referral-tick admin-blue-tick':u.quiz_verified&&u.referral_verified?'combined-tick':u.referral_verified?'referral-tick':'quiz-tick')+'" aria-label="Verified">✓</span>':'',identity=u.pro_active?tick+'<span class="maya-member-badge-inline maya-pro-vip-badge" title="MAYABANDHAN Pro VIP"><img class="maya-pro-vip-inline-image" src="/static/mayabandhan-pro-vip-badge.svg?v=1" alt="VIP"></span>':tick||('<span class="maya-member-badge-inline" title="'+esc(tierLabel)+'">'+tierIcon+'</span>');row.innerHTML='<span class="ref-leader-rank'+(u.rank<=3?' ref-leader-rank-top ref-leader-rank-'+u.rank:'')+'">'+u.rank+'</span><button type="button" class="ref-leader-avatar-button'+(u.has_status?' has-user-status':'')+'" data-status-user-id="'+esc(u.user_id)+'" data-status-user-name="'+esc(u.name)+'" aria-label="'+esc('View '+u.name+' profile photo or status')+'"><span class="ref-leader-avatar-wrap maya-referral-avatar-wrap">'+photo+''+(u.pro_active?'<span class="maya-referral-avatar-badge maya-pro-avatar-vip" title="MAYABANDHAN Pro VIP"><img class="maya-pro-vip-badge-image" src="/static/mayabandhan-pro-vip-badge.svg?v=1" alt="VIP"></span>':'<span class="maya-referral-avatar-badge maya-tier-'+esc(tierKey)+'" title="'+esc(tierLabel)+'">'+tierIcon+'</span>')+'</span></button><div class="ref-leader-name"><button type="button" class="ref-leader-profile-link" data-profile-user-id="'+esc(u.user_id)+'" data-profile-user-name="'+esc(u.name)+'" data-profile-avatar-url="'+esc(u.avatar_url||'')+'" title="'+esc(fullName)+'">'+esc(shortName)+identity+'</button><small class="ref-leader-meta"><span class="maya-normal-points">'+Number(u.normal_points??u.points??0)+'</span>'+(Number(u.gold_points||0)>0?' <span class="maya-gold-points">+'+Number(u.gold_points)+' GOLD</span>':'')+' '+esc(tr().pts)+'</small></div>';row.insertAdjacentHTML('beforeend',window.mayaLiveActionMarkup?.({id:u.user_id,name:u.name,avatar_url:u.avatar_url})||'');box.appendChild(row)});window.mayaHydrateReferralAvatars?.(box)}catch(e){if(request===boardRequest){if(retry===0){setTimeout(()=>{if(!$('#quizModal')?.classList.contains('hidden')&&view==='board')leaderboard(1)},500);return;}box.innerHTML='<p class="ref-loading">'+esc(tr().error)+' <button type="button" id="quizBoardRetry">'+esc(lang==='bn'?'আবার চেষ্টা করুন':lang==='hi'?'फिर कोशिश करें':'Try again')+'</button></p>';$('#quizBoardRetry')?.addEventListener('click',()=>leaderboard(0))}console.error(e)}finally{if(request===boardRequest)box.removeAttribute('aria-busy')}}
function indiaMonthKey(){const parts=new Intl.DateTimeFormat('en-US',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit'}).formatToParts(new Date());return parts.find(x=>x.type==='year').value+'-'+parts.find(x=>x.type==='month').value}
function timers(){clearInterval(refresh);clearInterval(clock);let activeMonth=indiaMonthKey();clock=setInterval(()=>{seasonTick=Date.now();renderSeason();const currentMonth=indiaMonthKey();if(currentMonth!==activeMonth){activeMonth=currentMonth;if(busy||loading){reloadAfterAnswer=true}else{data=null;load()}if(view==='board')leaderboard()}let n=Math.max(0,data?.seconds_remaining??600);$('#quizCycleTimer').textContent=tr().next+' '+String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');if(data)data.seconds_remaining=Math.max(0,n-1);if(n===0&&!reloadCycle&&!busy&&!loading&&Date.now()>=roundRetryAt){reloadCycle=true;roundRetryAt=Date.now()+15000;load()}},1000)}
document.addEventListener('click',e=>{const id=e.target?.closest?.('button')?.id;if(id==='quizOpen'){e.preventDefault();open()}else if(id==='quizClose'){e.preventDefault();close()}else if(id==='quizPlayTab')selectView('play');else if(id==='quizBoardTab')selectView('board');else if(id==='quizGamesTab')selectView('games')});
$('#quizModal')?.addEventListener('click',e=>{if(e.target.id==='quizModal')close()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#quizModal')?.classList.contains('hidden'))close()});
$('#language')?.addEventListener('change',()=>{applyLang();if(!$('#quizModal')?.classList.contains('hidden')){if(busy)reloadAfterAnswer=true;else load();if(view==='board')leaderboard()}});
window.addEventListener('maya:profile-avatar-updated',()=>{if(!$('#quizModal')?.classList.contains('hidden')&&view==='board')leaderboard()});
window.addEventListener('maya:game-points-updated',()=>{
 if($('#quizModal')?.classList.contains('hidden'))return;
 if(view==='games')loadGameUsage();
 if(busy||loading){reloadAfterAnswer=true;return}
 load();
});
window.addEventListener('maya:game-usage-updated',()=>{if(view==='games'&&!$('#quizModal')?.classList.contains('hidden'))loadGameUsage()});
applyLang();
})();