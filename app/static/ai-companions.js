(()=>{
'use strict';
const $=s=>document.querySelector(s);
const safe=(v)=>String(v??'');
const cats=[
 {icon:'💕',bn:'গার্লফ্রেন্ড',hi:'गर्लफ्रेंड',en:'Girlfriend',role:['প্রেমিকা','प्रेमिका','Girlfriend']},
 {icon:'🫂',bn:'বেস্ট ফ্রেন্ড',hi:'सबसे अच्छी दोस्त',en:'Best Friend',role:['বন্ধু','दोस्त','Friend']},
 {icon:'💔',bn:'ব্রেকআপ পার্টনার',hi:'ब्रेकअप पार्टनर',en:'Breakup Partner',role:['স্মৃতির সঙ্গী','यादों की साथी','Memory Partner']},
 {icon:'🌹',bn:'রোমান্টিক পার্টনার',hi:'रोमांटिक पार्टनर',en:'Romantic Partner',role:['রোমান্টিক সঙ্গী','रोमांटिक साथी','Romantic Partner']},
 {icon:'😂',bn:'মজার বন্ধু',hi:'मज़ेदार दोस्त',en:'Funny Friend',role:['হাসির সঙ্গী','हँसी की साथी','Fun Friend']},
 {icon:'💍',bn:'স্ত্রী',hi:'पत्नी',en:'Wife',role:['স্ত্রী','पत्नी','Wife']},
 {icon:'🧸',bn:'কিউট বেবি টক',hi:'क्यूट बेबी टॉक',en:'Cute Baby Talk',role:['আদুরে সঙ্গী','प्यारी साथी','Sweet Companion']},
 {icon:'💋',bn:'ডেটিং পার্টনার',hi:'डेटिंग पार्टनर',en:'Dating Partner',role:['ডেটিং সঙ্গী','डेटिंग साथी','Dating Partner']},
 {icon:'🌻',bn:'ছোটবেলার বন্ধু',hi:'बचपन की दोस्त',en:'Childhood Friend',role:['শৈশবের বন্ধু','बचपन की दोस्त','Childhood Friend']},
 {icon:'🥺',bn:'মিসিং ইউ পার্টনার',hi:'मिस यू पार्टनर',en:'Missing You Partner',role:['অপেক্ষার সঙ্গী','याद करने वाली साथी','Missing You Partner']}
];
const first={
 bn:['রিয়া','তৃষা','মেঘলা','ইশিতা','সোহিনী','পায়েল','নন্দিনী','অনন্যা','মৌ','দিশা','পূজা','স্নেহা','তানিয়া','অদিতি','কেয়া','মিমি','শ্রেয়া','প্রিয়া','ঋতু','জুঁই'],
 hi:['रिया','तृषा','मेघा','इशिता','सोहिनी','पायल','नंदिनी','अनन्या','मौ','दिशा','पूजा','स्नेहा','तान्या','अदिति','काया','मिमी','श्रेया','प्रिया','ऋतु','जूही'],
 en:['Riya','Trisha','Megha','Ishita','Sohini','Payel','Nandini','Ananya','Mou','Disha','Puja','Sneha','Tania','Aditi','Keya','Mimi','Shreya','Priya','Ritu','Juhi']
};
const surnames={
 bn:['সেন','দাস','রায়','চৌধুরী','মিত্র','বসু','দত্ত','মজুমদার','ঘোষ','সাহা'],
 hi:['सेन','दास','राय','चौधरी','मित्रा','बोस','दत्ता','मजूमदार','घोष','साहा'],
 en:['Sen','Das','Ray','Chowdhury','Mitra','Bose','Dutta','Majumdar','Ghosh','Saha']
};
const words={
 bn:{choose:'একজনকে বেছে নাও',online:'অনলাইনে গল্পের জন্য প্রস্তুত',chat:'চ্যাট শুরু করো',type:'মেসেজ লিখুন…',send:'পাঠান',back:'ফিরে যাও',close:'বন্ধ করুন',empty:'হ্যালো! তোমার সঙ্গে গল্প করতে ভালো লাগবে। 💗',typing:'লিখছে…',fail:'এখন উত্তর দেওয়া যাচ্ছে না। একটু পরে চেষ্টা করো।',privacy:'এরা AI-চালিত কাল্পনিক চরিত্র, বাস্তব মানুষ নয়।'},
 hi:{choose:'अपनी पसंद की साथी चुनें',online:'बात करने के लिए तैयार',chat:'चैट शुरू करें',type:'मैसेज लिखें…',send:'भेजें',back:'वापस जाएँ',close:'बंद करें',empty:'नमस्ते! तुमसे बातें करके अच्छा लगेगा। 💗',typing:'लिख रही है…',fail:'अभी जवाब नहीं मिल पाया। थोड़ी देर बाद कोशिश करें।',privacy:'ये AI-आधारित काल्पनिक किरदार हैं, असली लोग नहीं।'},
 en:{choose:'Choose someone to chat with',online:'Ready to chat',chat:'Start chatting',type:'Write a message…',send:'Send',back:'Back',close:'Close',empty:'Hello! I’d love to chat with you. 💗',typing:'Typing…',fail:'Could not get a reply. Please try again shortly.',privacy:'These are fictional AI-powered characters, not real people.'}
};
let activeCat=0,activeGirl=null,session='',busy=false;
const lang=()=>{const selected=document.querySelector('#language')?.value||localStorage.getItem('maya_language')||'bn';return ['bn','hi','en'].includes(selected)?selected:'bn';};
const tr=k=>words[lang()][k];
function person(cat,i){const l=lang(),n=first[l][i],s=surnames[l][cat];return {id:20+cat*20+i,name:n+' '+s,cat,i,avatar:'👩🏻',tone:(cat*7+i*3)%12};}
function mount(){
 let host=$('#aiCompanionsHome');
 if(!host){host=document.createElement('section');host.id='aiCompanionsHome';host.innerHTML='<div class="ai-home-title" id="aiHomeTitle"></div><div class="ai-category-orbit" id="aiCategoryOrbit"></div>';const home=$('#homeView'),hero=home?.querySelector('.hero'),target=$('#characters');if(hero)hero.insertAdjacentElement('afterend',host);else if(target)target.insertAdjacentElement('beforebegin',host);else home?.prepend(host);}
 if(!$('#aiCompanionScreen')){
 const modal=document.createElement('section');modal.id='aiCompanionScreen';modal.className='ai-screen hidden';modal.innerHTML='<div class="ai-screen-panel" role="dialog" aria-modal="true" aria-labelledby="aiScreenTitle"><header class="ai-screen-head"><div class="ai-screen-heading"><b id="aiScreenTitle"></b><small id="aiScreenSub"></small></div><button id="aiScreenClose" type="button" aria-label="Close">×</button></header><div id="aiGirlList" class="ai-girl-list"></div><section id="aiChatPane" class="ai-chat-pane hidden"><header class="ai-chat-head"><span id="aiChatPhoto" class="ai-avatar ai-chat-avatar" aria-hidden="true">👩🏻</span><div><b id="aiChatName"></b><small id="aiChatStatus"></small></div><button id="aiChatBack" type="button" aria-label="Back">×</button></header><div id="aiChatMessages" class="ai-chat-messages" aria-live="polite"></div><form id="aiChatForm"><input id="aiChatInput" maxlength="4000" autocomplete="off"><button id="aiChatSend" type="submit" aria-label="Send">➤</button></form></section></div></section>';
 document.body.append(modal);
 $('#aiScreenClose').onclick=closeScreen;$('#aiChatBack').onclick=()=>{$('#aiChatPane').classList.add('hidden');$('#aiGirlList').classList.remove('hidden');};
 modal.addEventListener('click',e=>{if(e.target===modal)closeScreen();});
 $('#aiChatForm').onsubmit=send;
 }
 render();
}
function render(){
 const l=lang(),homeTitle=$('#aiHomeTitle');if(!homeTitle)return;homeTitle.textContent=l==='bn'?'তোমার পছন্দের AI সঙ্গী বেছে নাও':l==='hi'?'अपनी पसंद की AI साथी चुनें':'Choose your AI companion';
 const orbit=$('#aiCategoryOrbit');if(!orbit)return;orbit.replaceChildren();
 cats.forEach((c,i)=>{const b=document.createElement('button');b.type='button';b.className='ai-category-button';b.style.setProperty('--float-delay',(i*.37)+'s');b.innerHTML='<span class="ai-cat-icon">'+c.icon+'</span><span class="ai-cat-woman" aria-hidden="true">👩🏻</span><b></b>';b.setAttribute('data-category',String(i));b.querySelector('b').textContent=c[l];b.setAttribute('aria-label',c[l]);b.onclick=()=>openCategory(i);orbit.append(b);});
 const list=$('#aiGirlList'),screen=$('#aiCompanionScreen');if(list&&screen&&!screen.classList.contains('hidden'))renderGirls();
}
function openCategory(i){activeCat=i;$('#aiCompanionScreen').classList.remove('hidden');$('#aiGirlList').classList.remove('hidden');$('#aiChatPane').classList.add('hidden');$('#aiScreenTitle').textContent=cats[i][lang()];$('#aiScreenSub').textContent='20 '+(lang()==='bn'?'জন চরিত্র':lang()==='hi'?'किरदार':'characters');renderGirls();}
function renderGirls(){
 const list=$('#aiGirlList');if(!list)return;list.replaceChildren();const l=lang();
 const title=document.createElement('div');title.className='ai-list-intro';title.textContent=tr('choose');list.append(title);
 for(let i=0;i<20;i++){const p=person(activeCat,i),row=document.createElement('button');row.type='button';row.className='ai-girl-row';const img=document.createElement('span');img.className='ai-avatar tone-'+p.tone;img.textContent=p.avatar;img.setAttribute('aria-hidden','true');const copy=document.createElement('span');copy.className='ai-girl-copy';const name=document.createElement('b');name.textContent=p.name;const status=document.createElement('small');status.textContent=tr('online');copy.append(name,status);const arrow=document.createElement('span');arrow.className='ai-row-arrow';arrow.textContent='›';row.append(img,copy,arrow);row.onclick=()=>openGirl(p);list.append(row);}
}
async function openGirl(p){
 activeGirl=p;session=crypto.randomUUID?.()||('ai-'+Date.now()+'-'+Math.random().toString(36).slice(2));$('#aiGirlList').classList.add('hidden');$('#aiChatPane').classList.remove('hidden');$('#aiChatPhoto').textContent=p.avatar;$('#aiChatPhoto').className='ai-avatar ai-chat-avatar tone-'+p.tone;$('#aiChatName').textContent=p.name;$('#aiChatStatus').textContent=tr('online');$('#aiChatInput').placeholder=tr('type');$('#aiChatMessages').replaceChildren();
 try{const h=await api('/api/history/'+encodeURIComponent(uid)+'/'+p.id);if(h.length)h.forEach(m=>message(m.role==='user'?'user':'bot',m.content));else message('bot',tr('empty'));}catch(e){message('bot',tr('empty'));}
}
function message(role,text){const box=document.createElement('div');box.className='ai-message '+role;box.textContent=text;$('#aiChatMessages').append(box);$('#aiChatMessages').scrollTop=$('#aiChatMessages').scrollHeight;return box;}
async function send(e){
 e.preventDefault();const input=$('#aiChatInput'),text=input.value.trim();if(!text||busy||!activeGirl)return;input.value='';message('user',text);const wait=message('bot',tr('typing'));wait.classList.add('typing');busy=true;$('#aiChatSend').disabled=true;
 try{const r=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user_id:uid,character_id:activeGirl.id,language:lang(),session_id:session,text})});wait.remove();message('bot',r.reply||tr('fail'));}
 catch(err){wait.remove();message('bot',tr('fail'));}
 finally{busy=false;$('#aiChatSend').disabled=false;input.focus();}
}
function closeScreen(){$('#aiCompanionScreen')?.classList.add('hidden');activeGirl=null;session='';busy=false;}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#aiCompanionScreen')?.classList.contains('hidden'))closeScreen();});
window.addEventListener('storage',e=>{if(e.key==='maya_language'){render();}});
window.addEventListener('pageshow',()=>{if(!$('#aiCompanionsHome'))mount();});
const langSelect=$('#language');langSelect?.addEventListener('change',()=>setTimeout(render,0));
window.mountMayaAICompanions=()=>{mount();};
window.openMayaAICompanionCategory=(index)=>{if(Number.isInteger(index)&&index>=0&&index<cats.length){mount();openCategory(index);}};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>window.mountMayaAICompanions(),{once:true});
window.addEventListener('load',()=>window.mountMayaAICompanions(),{once:true});
setTimeout(()=>window.mountMayaAICompanions(),500);
setTimeout(()=>window.mountMayaAICompanions(),1800);
const home=$('#homeView');
if(home){const observer=new MutationObserver(()=>{if(!home.classList.contains('hidden'))window.mountMayaAICompanions();});observer.observe(home,{attributes:true,attributeFilter:['class']});}
window.mountMayaAICompanions();
})();
