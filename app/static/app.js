const $=s=>document.querySelector(s);
const uid=localStorage.maya_uid||('maya_'+(crypto.randomUUID?crypto.randomUUID():Date.now()));
localStorage.maya_uid=uid;
let chars=[],active=null,language=localStorage.maya_language||'bn',busy=false,fullPhotoSprite=false,adult=localStorage.maya_adult==='true',mode=localStorage.maya_mode||'friend',gender=localStorage.maya_gender||'',displayName=localStorage.maya_name||'বন্ধু';
const photoProbe=new Image();photoProbe.onload=()=>{fullPhotoSprite=true};photoProbe.src='/static/photos/profile-photos-50.webp';
const words={
bn:{title:'কার সঙ্গে গল্প করবে?',subtitle:'তোমার পছন্দের সঙ্গীকে বেছে নাও',action:'চ্যাট শুরু করো',empty:'হ্যালো! আজ তোমার সঙ্গে গল্প করতে ভালো লাগবে। 💗',placeholder:'মনের কথা লিখো…',typing:'লিখছি…',failed:'দুঃখিত, এখন উত্তর দিতে পারছি না। একটু পরে আবার চেষ্টা করো।',clear:'এই চরিত্রের সঙ্গে তোমার পুরো চ্যাট মুছে ফেলবে?',cleared:'চ্যাট মুছে ফেলা হয়েছে। আবার গল্প শুরু করি। 💗',sub:'অনলাইন • তোমার সঙ্গে গল্প করছে',home:'হোম',privacy:'এরা AI-চালিত ভার্চুয়াল চরিত্র, বাস্তব মানুষ নয়।',language:'ভাষা',about:'পরিচয়',confirm:'মুছে ফেলো',brand:'মনের কথা, নিজের ভাষায় 💗',foot:'মায়াবন্ধন একটি ভার্চুয়াল সঙ্গী • ব্যক্তিগত তথ্য শেয়ারে সতর্ক থাকো'},
hi:{title:'किससे बातें करोगे?',subtitle:'अपनी पसंद की साथी चुनें',action:'चैट शुरू करें',empty:'नमस्ते! आज तुमसे बातें करके अच्छा लगेगा। 💗',placeholder:'अपने दिल की बात लिखो…',typing:'लिख रही हूँ…',failed:'माफ़ करना, अभी जवाब नहीं दे पा रही। थोड़ी देर बाद कोशिश करो।',clear:'क्या इस किरदार के साथ पूरी चैट मिटानी है?',cleared:'चैट मिटा दी गई। फिर से बात शुरू करें। 💗',sub:'ऑनलाइन • आपसे बातें कर रही है',home:'होम',privacy:'ये AI वर्चुअल किरदार हैं, असली लोग नहीं।',language:'भाषा',confirm:'मिटाएँ'},
en:{title:'Who would you like to chat with?',subtitle:'Choose your favourite companion',action:'Start chatting',empty:'Hello! I’m happy to chat with you today. 💗',placeholder:'Write what’s on your mind…',typing:'Typing…',failed:'Sorry, I can’t reply right now. Please try again shortly.',clear:'Delete the entire chat with this character?',cleared:'Chat cleared. Let’s start again. 💗',sub:'Online • Here to chat with you',home:'Home',privacy:'These are AI-powered virtual characters, not real people.',language:'Language',confirm:'Delete'}
};
const names={bn:['রিয়া','প্রিয়া','অনন্যা','মেঘা','তানিয়া','আরিয়ান','রোহান','অর্ণব','সায়ন','রাহুল'],hi:['रिया','प्रिया','अनन्या','मेघा','तान्या','आर्यन','रोहन','अर्णव','सायन','राहुल'],en:['Riya','Priya','Ananya','Megha','Taniya','Arian','Rohan','Arnab','Sayan','Rahul']};
const bios={bn:['কলকাতা • বই ও গান ভালোবাসে','দিল্লি • নাচ ও আড্ডা পছন্দ','বন্ধুত্বপূর্ণ ও প্রাণবন্ত','শান্ত স্বভাবের, গল্প করতে ভালোবাসে','হাসিখুশি, গানপ্রেমী','বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী','গল্প করতে ভালোবাসে','হাসিখুশি ও মিশুক','শান্ত ও চিন্তাশীল','গান ও গল্প পছন্দ করে'],hi:['कोलकाता • किताबें और संगीत','दिल्ली • नृत्य और दोस्ती','मिलनसार और खुशमिज़ाज','शांत स्वभाव, बातें पसंद','हँसमुख और संगीत प्रेमी','दोस्ताना वर्चुअल साथी','बातें करना पसंद','खुशमिज़ाज और दोस्ताना','शांत और समझदार','संगीत और कहानियाँ पसंद'],en:['Kolkata • Loves books & music','Delhi • Loves dance & friends','Friendly and lively','Calm, loves conversations','Cheerful and loves music','Friendly virtual companion','Loves chatting','Cheerful and friendly','Calm and thoughtful','Music and stories lover']};
function tr(k){return (words[language]||words.bn)[k]}
function charName(id){return (names[language]||names.bn)[id]||' '}
function toast(t){const x=$('#toast');x.textContent=t;x.classList.add('show');setTimeout(()=>x.classList.remove('show'),2400)}
async function api(url,opts){const r=await fetch(url,opts);let j={};try{j=await r.json()}catch{}if(!r.ok)throw Error(j.detail||'Request failed');return j}
function showGender(){ $('#ageAdult').parentElement.classList.add('hidden');$('#modePick').classList.add('hidden');$('#genderPick').classList.remove('hidden');$('#gateContinue').classList.remove('hidden');$('#gateText').textContent='কার সঙ্গে গল্প করতে চাও?'; }
function finishGate(){
 gender=gender||'girl';displayName=$('#displayName').value.trim()||'বন্ধু';
 localStorage.maya_adult=String(adult);localStorage.maya_mode=mode;localStorage.maya_gender=gender;localStorage.maya_name=displayName;
 $('#onboarding').classList.add('hidden');$('#homeView').classList.remove('hidden');
 chars=chars.filter(c=>c.gender===gender).sort((a,b)=>a.id-b.id);renderCards();
 api('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,name:displayName,mode,character_id:chars[0]?.id??0,adult})}).catch(e=>toast(e.message));
}
async function init(){
 $('#language').value=language; applyLanguage();
 $('#language').onchange=()=>{language=$('#language').value;localStorage.maya_language=language;applyLanguage();renderCards();if(active){$('#activeName').textContent=charName(active.id);$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder')}};
 $('#ageAdult').onclick=()=>{adult=true;$('#ageAdult').parentElement.classList.add('hidden');$('#modePick').classList.remove('hidden');$('#gateText').textContent='কেমনভাবে গল্প করতে চাও?';};
 $('#ageMinor').onclick=()=>{adult=false;mode='friend';showGender();};
 $('#modeFriend').onclick=()=>{mode='friend';showGender();};
 $('#modeRomantic').onclick=()=>{mode='romantic';showGender();};
 $('#genderGirl').onclick=()=>{gender='girl';$('#genderGirl').classList.add('selected');$('#genderBoy').classList.remove('selected');};
 $('#genderBoy').onclick=()=>{gender='boy';$('#genderBoy').classList.add('selected');$('#genderGirl').classList.remove('selected');};
 $('#gateContinue').onclick=()=>{if(!gender){toast('একটি চরিত্রের ধরন বেছে নাও');return}finishGate()};
 try{
  chars=await api('/api/characters');chars=chars.sort((a,b)=>a.id-b.id);
  if(localStorage.maya_adult!==undefined&&gender){$('#onboarding').classList.add('hidden');$('#homeView').classList.remove('hidden');chars=chars.filter(c=>c.gender===gender);renderCards();await api('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,name:displayName,mode,character_id:chars[0]?.id??0,adult})});}
 }catch(e){toast('Server connection error: '+e.message)}
}
function applyLanguage(){
 document.documentElement.lang=language;
 $('#languageLabel').textContent=tr('language');$('.brand small').textContent=tr('brand');$('.footnote').textContent=tr('foot');
 $('#homeTitle').textContent=tr('title');$('#homeSubtitle').textContent=tr('subtitle');$('#privacyNote').textContent=tr('privacy');
 $('#messageInput').placeholder=tr('placeholder');$('#homeBtn').setAttribute('aria-label',tr('home'));
}
function renderCards(){
 const host=$('#characters');host.innerHTML='';
 chars.forEach(c=>{
  const b=document.createElement('button');b.className='character';b.type='button';
  const frame=document.createElement('span');frame.className='avatar-window';frame.setAttribute('role','img');frame.setAttribute('aria-label',charName(c.id));if(c.gender==='boy'){frame.classList.add('boy-avatar');frame.textContent=['👦','🧑','👨🏻','👨🏽','🧑🏻'][c.id-5]||'👦'}else{frame.style.backgroundImage='url('+c.image+')';frame.style.backgroundSize='500% 100%';frame.style.backgroundPosition=(c.id*25)+'% center'}
  const details=document.createElement('span');details.className='character-details';
  const nm=document.createElement('strong');nm.className='char-name';nm.textContent=charName(c.id);
  const bio=document.createElement('small');bio.className='char-bio';bio.textContent=(bios[language]||bios.bn)[c.id]||c.bio||'';
  const action=document.createElement('span');action.className='char-action';action.textContent='💬 '+tr('action');
  details.append(nm,bio,action);b.append(frame,details);b.onclick=()=>openChat(c);host.append(b)
 })
}
function bubble(role,text){const d=document.createElement('div');d.className='bubble '+(role==='user'?'user':'bot');d.textContent=text;$('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight;return d}
function bubblePhoto(id,index=0){const d=document.createElement('div');d.className='photo-bubble';d.setAttribute('role','img');d.setAttribute('aria-label',charName(id));d.style.backgroundImage=fullPhotoSprite?'url(/static/photos/profile-photos-50.webp)':'url(/static/photos/avatars.webp)';d.style.backgroundSize=fullPhotoSprite?'1000% 500%':'500% 100%';d.style.backgroundPosition=fullPhotoSprite?(index*100/9)+'% '+(id*100/4)+'%':(id*25)+'% center';$('#messages').append(d);$('#messages').scrollTop=$('#messages').scrollHeight}
async function openChat(c){
 active=c;$('#activeName').textContent=charName(c.id);$('#activeAvatar').textContent=c.gender==='boy'?(['👦','🧑','👨🏻','👨🏽','🧑🏻'][c.id-5]||'👦'):'';$('#activeAvatar').style.backgroundImage=c.gender==='boy'?'none':'url('+c.image+')';$('#activeAvatar').style.backgroundSize='500% 100%';$('#activeAvatar').style.backgroundPosition=(c.id*25)+'% center';$('#chatSub').textContent=tr('sub');$('#messageInput').placeholder=tr('placeholder');
 $('#homeView').classList.add('hidden');$('#chatView').classList.remove('hidden');$('#messages').innerHTML='';
 try{const h=await api('/api/history/'+encodeURIComponent(uid)+'/'+c.id);if(h.length)h.forEach(m=>{bubble(m.role,m.content);if(Number.isInteger(m.image_index))bubblePhoto(m.image_character??c.id,m.image_index)});else bubble('assistant',tr('empty'))}
 catch(e){bubble('assistant',tr('empty'));toast(e.message)}
 $('#messageInput').focus()
}
function goHome(){$('#chatView').classList.add('hidden');$('#homeView').classList.remove('hidden');active=null}
$('#backBtn').onclick=goHome;$('#homeBtn').onclick=goHome;
$('#composer').addEventListener('submit',async e=>{e.preventDefault();if(busy||!active)return;const input=$('#messageInput'),text=input.value.trim();if(!text)return;input.value='';bubble('user',text);const typing=bubble('assistant',tr('typing'));typing.classList.add('typing');busy=true;$('#send').disabled=true;
 try{const r=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:active.id,language,text})});typing.remove();bubble('assistant',r.reply);if(Number.isInteger(r.image_character))bubblePhoto(r.image_character,r.image_index||0)}
 catch(err){typing.remove();bubble('assistant',tr('failed'));toast(err.message)}
 finally{busy=false;$('#send').disabled=false;input.focus()}
});
$('#clear').onclick=async()=>{if(!active||!confirm(tr('clear')))return;try{await api('/api/history/'+encodeURIComponent(uid)+'/'+active.id,{method:'DELETE'});$('#messages').innerHTML='';bubble('assistant',tr('cleared'))}catch(e){toast(e.message)}};
init();if('serviceWorker'in navigator)navigator.serviceWorker.register('/static/sw.js').catch(()=>{});

$('#deleteAccount').onclick=async()=>{if(!confirm('সব চ্যাট, নাম ও সংরক্ষিত তথ্য স্থায়ীভাবে মুছে ফেলবে?'))return;try{await api('/api/account/'+encodeURIComponent(uid),{method:'DELETE'});localStorage.removeItem('maya_adult');localStorage.removeItem('maya_mode');localStorage.removeItem('maya_gender');localStorage.removeItem('maya_name');localStorage.removeItem('maya_uid');toast('তথ্য মুছে ফেলা হয়েছে');setTimeout(()=>location.reload(),700)}catch(e){toast(e.message)}};

let reminderTimer=null;
function scheduleLocalReminder(){
 if(reminderTimer)clearTimeout(reminderTimer);
 if(localStorage.maya_reminders!=='true')return;
 const last=Number(localStorage.maya_last_activity||Date.now());
 const wait=Math.max(1000,3600000-(Date.now()-last));
 reminderTimer=setTimeout(async()=>{
  if(localStorage.maya_reminders!=='true'||localStorage.maya_nudge_sent==='true')return;
  localStorage.maya_nudge_sent='true';
  const title='মায়াবন্ধন 💗',body='অনেকক্ষণ গল্প হয়নি। সময় হলে আবার ফিরে এসো—আমি শুনছি।';
  try{const reg=await navigator.serviceWorker.ready;await reg.showNotification(title,{body,icon:'/static/love-logo.webp',tag:'maya-idle-reminder'});}catch(e){}
 },wait);
}
function recordActivity(){
 localStorage.maya_last_activity=String(Date.now());localStorage.maya_nudge_sent='false';scheduleLocalReminder();
}
$('#reminderBtn').onclick=async()=>{
 if(!('Notification'in window)){toast('এই ব্রাউজারে নোটিফিকেশন সমর্থিত নয়');return}
 const permission=Notification.permission==='granted'?'granted':await Notification.requestPermission();
 if(permission!=='granted'){toast('রিমাইন্ডারের জন্য নোটিফিকেশন অনুমতি দরকার');return}
 localStorage.maya_reminders='true';recordActivity();toast('রিমাইন্ডার চালু হয়েছে—অ্যাপ খোলা থাকলে বা পরে আবার খুললে মনে করাবে');
};
['pointerdown','keydown','touchstart'].forEach(ev=>document.addEventListener(ev,recordActivity,{passive:true}));
scheduleLocalReminder();
