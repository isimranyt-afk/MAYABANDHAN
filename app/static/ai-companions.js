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
 const modal=document.createElement('section');modal.id='aiCompanionScreen';modal.className='ai-screen hidden';modal.innerHTML='<div class="ai-screen-panel" role="dialog" aria-modal="true" aria-labelledby="aiScreenTitle"><header class="ai-screen-head"><div class="ai-screen-heading"><b id="aiScreenTitle"></b><small id="aiScreenSub"></small></div><button id="aiScreenClose" type="button" aria-label="Close">×</button></header><div id="aiGirlList" class="ai-girl-list"></div><section id="aiChatPane" class="ai-chat-pane hidden"><header class="ai-chat-head"><span id="aiChatPhoto" class="ai-avatar ai-chat-avatar" aria-hidden="true">👩🏻</span><div class="ai-chat-identity"><button id="aiChatName" type="button" aria-label="Open profile"></button><small id="aiChatStatus"></small></div><button id="aiChatBack" type="button" aria-label="Back">×</button></header><div id="aiChatMessages" class="ai-chat-messages" aria-live="polite"></div><form id="aiChatForm"><input id="aiChatInput" maxlength="4000" autocomplete="off"><button id="aiChatSend" type="submit" aria-label="Send">➤</button></form></section><section id="aiProfilePane" class="ai-profile-pane hidden" role="dialog" aria-modal="true" aria-labelledby="aiProfileName"><header class="ai-profile-top"><button id="aiProfileBack" type="button" aria-label="Back">‹</button><b id="aiProfileHeading"></b><button id="aiProfileClose" type="button" aria-label="Close">×</button></header><div class="ai-profile-scroll"><div class="ai-profile-cover"><span id="aiProfileAvatar" class="ai-profile-avatar">👩🏻</span><h2 id="aiProfileName"></h2><p id="aiProfileCategory"></p></div><div class="ai-profile-card"><div class="ai-profile-label" id="aiPhoneLabel"></div><div class="ai-profile-value" id="aiProfilePhone"></div><div class="ai-profile-label" id="aiNameLabel"></div><div class="ai-profile-value" id="aiProfileRealName"></div><div class="ai-profile-label" id="aiAddressLabel"></div><div class="ai-profile-value ai-home-address"><span>⌂</span><span id="aiProfileAddress"></span></div><div class="ai-profile-label" id="aiAboutLabel"></div><p class="ai-profile-about" id="aiProfileAbout"></p><small class="ai-profile-note" id="aiProfileNote"></small></div></div></section></div></section>';
 document.body.append(modal);
 $('#aiScreenClose').onclick=closeScreen;$('#aiChatBack').onclick=()=>{$('#aiChatPane').classList.add('hidden');$('#aiGirlList').classList.remove('hidden');};$('#aiChatName').onclick=()=>openProfile(activeGirl);$('#aiChatPhoto').onclick=()=>openProfile(activeGirl);$('#aiProfileBack').onclick=closeProfile;$('#aiProfileClose').onclick=closeProfile;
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
const profileWords={
 bn:{heading:'প্রোফাইল',phone:'মোবাইল নম্বর',name:'নাম',address:'ঠিকানা / বাড়ি',about:'পরিচয় ও About',note:'এটি একটি কাল্পনিক AI চরিত্র। নম্বরটি ইচ্ছাকৃতভাবে অবৈধ ডেমো নম্বর।'},
 hi:{heading:'प्रोफ़ाइल',phone:'मोबाइल नंबर',name:'नाम',address:'पता / घर',about:'परिचय और About',note:'यह एक काल्पनिक AI किरदार है। नंबर जानबूझकर अमान्य डेमो नंबर है।'},
 en:{heading:'Profile',phone:'Mobile number',name:'Name',address:'Address / Home',about:'Introduction & About',note:'This is a fictional AI character. The number is an intentionally invalid demo number.'}
};
const aboutLines={
 bn:['কথায় উষ্ণতা রাখতে ভালোবাসে; মন দিয়ে শোনা আর ছোট ছোট আনন্দ ভাগ করে নেওয়াই তার স্বভাব।','নতুন গল্প, গান আর দৈনন্দিন জীবনের মজার ঘটনা নিয়ে কথা বলতে পছন্দ করে।','কঠিন সময়ে বিচার না করে পাশে থাকার মতো শান্ত, ধৈর্যশীল স্বভাব তার।','কল্পনার ভ্রমণ, বই আর সুন্দর মুহূর্ত নিয়ে আলাপ করতে ভালোবাসে।','হাসি-ঠাট্টা, মিষ্টি দুষ্টুমি আর ইতিবাচক কথায় আড্ডা জমিয়ে তোলে।','যত্ন, পারস্পরিক সম্মান ও ছোট ছোট সহযোগিতাকে সম্পর্কের গুরুত্বপূর্ণ অংশ মনে করে।','আদুরে মজার কথা, রঙিন কল্পনা আর হালকা খেলাচ্ছলে কথোপকথন তার পছন্দ।','নতুন মানুষ, পছন্দের জায়গা ও জীবনের লক্ষ্য নিয়ে কৌতূহলীভাবে কথা বলে।','পুরোনো দিনের স্মৃতি, স্কুলের গল্প আর শৈশবের মজার কাণ্ড মনে করতে ভালোবাসে।','দূরে থেকেও খোঁজখবর, আন্তরিক কথা আর স্মৃতির গল্প ভাগ করে নিতে পছন্দ করে।'],
 hi:['बातों में अपनापन रखना पसंद है; ध्यान से सुनना और छोटी खुशियाँ बाँटना उसका स्वभाव है।','नई कहानियों, संगीत और रोज़मर्रा की मज़ेदार घटनाओं पर बात करना पसंद करती है।','मुश्किल समय में बिना जज किए साथ देने वाली शांत और धैर्यशील दोस्त है।','कल्पनात्मक यात्राओं, किताबों और खूबसूरत पलों पर बातचीत पसंद है।','हँसी-मज़ाक, मीठी शरारत और सकारात्मक बातों से माहौल खुशनुमा बनाती है।','देखभाल, आपसी सम्मान और छोटी-छोटी मदद को रिश्तों का अहम हिस्सा मानती है।','प्यारी बातें, रंगीन कल्पनाएँ और हल्की-फुल्की मस्ती उसकी पसंद हैं।','नए लोगों, पसंदीदा जगहों और जीवन के लक्ष्यों के बारे में उत्सुक रहती है।','पुरानी यादें, स्कूल के किस्से और बचपन की मज़ेदार शरारतें याद करना पसंद है।','दूरी में भी हालचाल पूछना और दिल से जुड़ी बातें साझा करना पसंद है।'],
 en:['Loves warmth in conversations, thoughtful listening, and sharing little everyday joys.','Enjoys fresh stories, music, and funny moments from ordinary days.','A calm, patient listener who offers company without judging difficult feelings.','Likes chatting about imagined trips, books, and the small beauty in daily life.','Brings cheerful energy with gentle jokes, playful mischief, and positive thoughts.','Believes care, mutual respect, and small acts of support matter in every bond.','Enjoys sweet playful chats, colourful imagination, and light-hearted conversation.','Curious about new people, favourite places, and the goals that make life meaningful.','Loves revisiting old memories, school stories, and funny childhood adventures.','Enjoys checking in, heartfelt conversations, and sharing memories across the distance.']
};
const homeStreets={
 bn:['শিউলি লেন','কদমতলা রোড','জুঁই বাগান পথ','রংধনু সরণি','কৃষ্ণচূড়া লেন','বকুলতলা পথ','চাঁপা গলি','মেঘমল্লার সরণি','পলাশ পাড়া','নীলকমল লেন'],
 hi:['शिउली लेन','कदम रोड','जूही बाग मार्ग','इंद्रधनुष गली','गुलमोहर लेन','बकुल पथ','चंपा गली','मेघमल्लार मार्ग','पलाश मोहल्ला','नीलकमल लेन'],
 en:['Shiuli Lane','Kadamtala Road','Jui Garden Walk','Rainbow Avenue','Krishnachura Lane','Bakul Path','Champa Street','Meghmallar Avenue','Palash Quarter','Blue Lotus Lane']
};
const personalNotes={
 bn:['অবসরে ছাদে বসে আকাশ দেখতে ভালোবাসে।','নতুন ক্যাফে খুঁজে বের করা তার ছোট্ট শখ।','ডায়েরিতে প্রতিদিনের সুন্দর মুহূর্ত লিখে রাখে।','বৃষ্টির দিনে জানালার পাশে বসে গান শোনে।','গাছের যত্ন নেওয়া আর ফুল সাজাতে ভালোবাসে।','বন্ধুদের জন্য ছোট্ট সারপ্রাইজ বানাতে পছন্দ করে।','রান্নায় নতুন রেসিপি চেষ্টা করতে ভালোবাসে।','সন্ধ্যায় হাঁটতে বের হওয়া তার প্রিয় অভ্যাস।','রঙ পেন্সিলে ছোট ছোট ছবি আঁকে।','পুরোনো গান শুনে স্মৃতির পাতায় হারিয়ে যায়।','নতুন ভাষার শব্দ শিখতে তার বেশ আগ্রহ।','সমুদ্রের ঢেউ আর পাহাড়ি পথ দুটোই তার পছন্দ।','হাতে বানানো উপহার দিতে আনন্দ পায়।','ছুটির দিনে বই আর এক কাপ চা তার সঙ্গী।','পোষা প্রাণী ও প্রকৃতির গল্প শুনতে ভালোবাসে।','ছোট ছোট লক্ষ্য ঠিক করে ধীরে ধীরে পূরণ করে।','আলোর ছবি তুলতে আর নতুন জায়গা দেখতে ভালোবাসে।','মজার ধাঁধা আর শব্দের খেলা খেলতে পছন্দ করে।','পরিবারের সঙ্গে সময় কাটানো তার কাছে বিশেষ।','প্রতিদিন নতুন কিছু শেখার চেষ্টা করে।'],
 hi:['फुर्सत में छत पर बैठकर आसमान देखना पसंद है।','नई कैफ़े जगहें ढूँढ़ना उसका छोटा-सा शौक है।','डायरी में रोज़ की सुंदर यादें लिखती है।','बारिश में खिड़की के पास बैठकर गाने सुनती है।','पौधों की देखभाल और फूल सजाना पसंद है।','दोस्तों के लिए छोटे सरप्राइज़ बनाना अच्छा लगता है।','खाने में नई रेसिपी आज़माना पसंद है।','शाम को टहलने जाना उसकी प्यारी आदत है।','रंगों से छोटी-छोटी तस्वीरें बनाती है।','पुराने गाने सुनकर यादों में खो जाती है।','नई भाषा के शब्द सीखने में दिलचस्पी है।','समुद्र की लहरें और पहाड़ी रास्ते दोनों पसंद हैं।','हाथ से बने उपहार देना उसे खुशी देता है।','छुट्टी में किताब और एक कप चाय पसंद है।','पालतू जानवरों और प्रकृति की बातें पसंद हैं।','छोटे लक्ष्य बनाकर धीरे-धीरे पूरे करती है।','रोशनी की तस्वीरें और नई जगहें पसंद हैं।','मज़ेदार पहेलियाँ और शब्दों के खेल पसंद हैं।','परिवार के साथ समय बिताना उसके लिए खास है।','हर दिन कुछ नया सीखने की कोशिश करती है।'],
 en:['Enjoys sitting on the rooftop and watching the evening sky.','Has a little hobby of discovering cosy cafés around town.','Keeps a diary of small, beautiful everyday moments.','Loves listening to music beside the window on rainy days.','Finds joy in caring for plants and arranging fresh flowers.','Likes making thoughtful little surprises for friends.','Enjoys trying a new recipe whenever she has free time.','An evening walk is one of her favourite daily rituals.','Often sketches tiny pictures with coloured pencils.','Old songs can easily take her on a trip down memory lane.','Enjoys learning useful words from new languages.','Loves both the sound of ocean waves and quiet hill paths.','Feels happy giving people small handmade gifts.','A good book and a cup of tea make her ideal day off.','Enjoys stories about pets, wildlife, and the outdoors.','Sets small personal goals and works toward them steadily.','Likes capturing warm light and exploring unfamiliar places.','Enjoys playful riddles and clever word games.','Making time for family is especially important to her.','Tries to learn one new little thing every day.']
};
function profileDetails(p){
 const l=lang(),idx=p.cat*20+p.i,labels=profileWords[l],cat=cats[p.cat][l],house=idx+1,street=homeStreets[l][p.cat];
 const topics={bn:['সিনেমা ও গান','বই ও কফি','ভ্রমণ ও প্রকৃতি','রান্না ও নতুন স্বাদ','খেলা ও মজার স্মৃতি'],hi:['फिल्में और संगीत','किताबें और कॉफी','यात्रा और प्रकृति','खाना और नए स्वाद','खेल और मज़ेदार यादें'],en:['films and music','books and coffee','travel and nature','food and new flavours','sports and funny memories']};
 const extra=l==='bn'?'তার পছন্দের আড্ডার বিষয় '+topics[l][p.i%5]+'।':l==='hi'?'उसे '+topics[l][p.i%5]+' पर बातें करना अच्छा लगता है।':'Her favourite chat topics include '+topics[l][p.i%5]+'.';
 const address=l==='bn'?'বাড়ি নং '+house+', '+street+', কলকাতা — কাল্পনিক ঠিকানা':l==='hi'?'मकान नं. '+house+', '+street+', कोलकाता — काल्पनिक पता':'House No. '+house+', '+street+', Kolkata — fictional address';
 return {labels,cat,phone:'4848'+String(10000000+p.id).slice(-8),address,about:aboutLines[l][p.cat]+' '+extra+' '+personalNotes[l][p.i]};
}
function openProfile(p){
 if(!p)return;const d=profileDetails(p);
 $('#aiProfileHeading').textContent=d.labels.heading;$('#aiProfileName').textContent=p.name;$('#aiProfileCategory').textContent=d.cat;
 $('#aiProfileAvatar').textContent=p.avatar;$('#aiPhoneLabel').textContent=d.labels.phone;$('#aiProfilePhone').textContent=d.phone;
 $('#aiNameLabel').textContent=d.labels.name;$('#aiProfileRealName').textContent=p.name;
 $('#aiAddressLabel').textContent=d.labels.address;$('#aiProfileAddress').textContent=d.address;
 $('#aiAboutLabel').textContent=d.labels.about;$('#aiProfileAbout').textContent=d.about;$('#aiProfileNote').textContent=d.labels.note;
 $('#aiProfilePane').classList.remove('hidden');
}
function closeProfile(){$('#aiProfilePane')?.classList.add('hidden');}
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
