(()=>{
'use strict';
const $=s=>document.querySelector(s);
const tierNames=['Starter Member','Light Member','Superstar Member','Silver','Gold','Diamond','Ultra','Premium Ultra','Super Ultra'];
const thresholds=[0,1,3,5,8,12,15,18,20];
const tierNamesByLanguage={bn:['স্টার্টার মেম্বার','লাইট মেম্বার','সুপারস্টার মেম্বার','সিলভার','গোল্ড','ডায়মন্ড','আল্ট্রা','প্রিমিয়াম আল্ট্রা','সুপার আল্ট্রা'],hi:['स्टार्टर मेंबर','लाइट मेंबर','सुपरस्टार मेंबर','सिल्वर','गोल्ड','डायमंड','अल्ट्रा','प्रीमियम अल्ट्रा','सुपर अल्ट्रा'],en:tierNames};
const copy={
 bn:{freeMonthTitle:'ফ্রি সাবস্ক্রিপশন অগ্রগতি',freeMonthProgress:(cycle,left)=>cycle+'/3 সম্পন্ন — আরও '+left+' জন বাকি।',heading:'REFER+',tier:'তোমার মেম্বারশিপ',rank:'র‍্যাঙ্ক',total:'মোট রেফারেল',signups:'সফল সাইনআপ',paid:'পেইড সাবস্ক্রাইবার',months:'ফ্রি মাস অর্জন',linkTitle:'তোমার ব্যক্তিগত রেফারেল লিংক',linkHint:'এই লিংক শেয়ার করো। OTP যাচাই করে নতুন অ্যাকাউন্ট খুললেই রেফারেল ব্যাজ ও র‍্যাঙ্ক বাড়বে। ফ্রি মাসের রিওয়ার্ড পেতে সফল পেইড সাবস্ক্রিপশন লাগবে।',copy:'লিংক কপি',share:'লিংক শেয়ার',shareText:'MAYABANDHAN-এ আমার সঙ্গে যোগ দাও',guide:'কীভাবে কাজ করে',steps:['তোমার ব্যক্তিগত লিংক বন্ধুদের সঙ্গে শেয়ার করো।','শুধু লিংক খুললে রেফারেল গণনা হবে না।','নতুন ব্যবহারকারী OTP যাচাই করে অ্যাকাউন্ট খুললে রেফারেল যুক্ত হবে।','প্রতি নতুন অ্যাকাউন্ট একবারই গণনা হবে; নিজের লিংক নিজে ব্যবহার করলে গণনা হবে না।'],badges:'রেফারেল ব্যাজ',levels:'মেম্বারশিপের ধাপ',board:'শীর্ষ ২০০ লিডারবোর্ড',top:'জিরো রেফারেল থাকলেও লিডারবোর্ডে র‍্যাঙ্ক থাকবে। Top 10-এর Blue Tick পেতে কমপক্ষে ১টি সফল রেফারেল লাগবে।',loading:'লিডারবোর্ড লোড হচ্ছে…',empty:'এখনো কোনো সদস্য লিডারবোর্ডে নেই।',me:'তোমার বর্তমান র‍্যাঙ্ক',ref:'রেফারেল',paidMeta:'পেইড',rankBadge1:'চ্যাম্পিয়ন',rankBadge2:'রানার-আপ',rankBadge3:'তৃতীয় স্থান',copied:'রেফারেল লিংক কপি হয়েছে',error:'রেফারেল তথ্য লোড করা যায়নি। আবার চেষ্টা করো।',close:'বন্ধ করুন',dashboard:'ড্যাশবোর্ড',leaderboard:'লিডারবোর্ড',next:'পরের ব্যাজ পেতে আরও',earned:'অর্জিত',need:'প্রয়োজন',retry:'আবার চেষ্টা করুন',rewardInfo:'প্রতি ৩টি সফল পেইড রেফারেল সম্পন্ন হলেই সঙ্গে সঙ্গে ১ মাসের ফ্রি সাবস্ক্রিপশন স্বয়ংক্রিয়ভাবে যোগ হবে।',planInfo:''},
 hi:{freeMonthTitle:'मुफ़्त सब्सक्रिप्शन की प्रगति',freeMonthProgress:(cycle,left)=>cycle+'/3 पूरे — '+left+' और बाकी।',heading:'REFER+',tier:'आपकी सदस्यता',rank:'रैंक',total:'कुल रेफ़रल',signups:'सफल साइनअप',paid:'पेड सब्सक्राइबर',months:'मुफ़्त महीने',linkTitle:'आपका व्यक्तिगत रेफ़रल लिंक',linkHint:'OTP सत्यापन के बाद नया खाता बनने पर रेफ़रल बैज और रैंक बढ़ेगी। मुफ़्त महीनों का रिवॉर्ड पाने के लिए सफल पेड सब्सक्रिप्शन ज़रूरी है।',copy:'लिंक कॉपी करें',share:'लिंक शेयर करें',shareText:'MAYABANDHAN पर मेरे साथ जुड़ें',guide:'यह कैसे काम करता है',steps:['अपना व्यक्तिगत लिंक दोस्तों के साथ साझा करें।','OTP सत्यापन के बाद नया खाता साइनअप में गिना जाएगा।','बैज, लीडरबोर्ड और मुफ़्त महीनों के लिए सफल पेड सब्सक्रिप्शन ज़रूरी है।','एक ही रेफ़रल अकाउंट केवल एक बार गिना जाएगा; स्वयं को रेफ़र नहीं कर सकते।'],badges:'रेफ़रल बैज',levels:'सदस्यता स्तर',board:'शीर्ष 200 लीडरबोर्ड',top:'शून्य रेफ़रल पर भी लीडरबोर्ड रैंक मिलेगी। Top 10 Blue Tick के लिए कम से कम 1 सफल रेफ़रल ज़रूरी है।',loading:'लीडरबोर्ड लोड हो रहा है…',empty:'अभी लीडरबोर्ड में कोई सदस्य नहीं है।',me:'आपकी वर्तमान रैंक',ref:'रेफ़रल',paidMeta:'पेड',rankBadge1:'विजेता',rankBadge2:'उपविजेता',rankBadge3:'तीसरा स्थान',copied:'रेफ़रल लिंक कॉपी हो गया',error:'रेफ़रल जानकारी लोड नहीं हुई। फिर कोशिश करें।',close:'बंद करें',dashboard:'डैशबोर्ड',leaderboard:'लीडरबोर्ड',next:'अगले बैज के लिए और',earned:'मिल गया',need:'ज़रूरी',retry:'फिर कोशिश करें',rewardInfo:'हर 3 सफल पेड रेफ़रल पूरे होते ही 1 महीने का मुफ़्त सब्सक्रिप्शन अपने-आप जुड़ जाएगा।',planInfo:''},
 en:{freeMonthTitle:'Free subscription progress',freeMonthProgress:(cycle,left)=>cycle+'/3 completed — '+left+' more needed for the next free month.',heading:'REFER+',tier:'Your membership',rank:'Rank',total:'Total referrals',signups:'Successful signups',paid:'Paid subscribers',months:'Free months earned',linkTitle:'Your personal referral link',linkHint:'Share this link. Each new OTP-verified account increases your referral badge and rank. Successful paid subscriptions count separately toward free-month rewards.',copy:'Copy Link',share:'Share Link',shareText:'Join me on MAYABANDHAN',guide:'How it works',steps:['Share your personal referral link with friends.','An OTP-verified new account is recorded as a signup.','Badges, leaderboard rank and free-month rewards require that account to complete a successful paid subscription.','Each referred account counts only once; self-referrals are excluded.'],badges:'Referral badges',levels:'Membership levels',board:'Top 200 leaderboard',top:'Everyone gets a leaderboard rank, even with zero referrals. Top 10 receive the Blue Tick only with at least 1 successful referral.',loading:'Loading leaderboard…',empty:'No members are on the leaderboard yet.',me:'Your current rank',ref:'referrals',paidMeta:'paid',rankBadge1:'CHAMPION',rankBadge2:'RUNNER-UP',rankBadge3:'3RD PLACE',copied:'Referral link copied',error:'Could not load referral details. Please try again.',close:'Close',dashboard:'Dashboard',leaderboard:'Leaderboard',next:'More referrals needed for next badge',earned:'Earned',need:'Need',retry:'Try again',rewardInfo:'Every 3 successful paid referrals immediately add 1 month of free subscription automatically.',planInfo:''}
};
const tr=()=>copy[window.mayaReferralLanguage||'en']||copy.en;
function safe(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function view(which){const dash=which==='dashboard';$('#refDashboardView')?.classList.toggle('hidden',!dash);$('#refLeaderboardView')?.classList.toggle('hidden',dash);$('#refDashboardTab')?.classList.toggle('active',dash);$('#refLeaderboardTab')?.classList.toggle('active',!dash);$('#refDashboardTab')?.setAttribute('aria-selected',String(dash));$('#refLeaderboardTab')?.setAttribute('aria-selected',String(!dash));$('#referralScroll')?.scrollTo?.({top:0,behavior:'instant'});}
function toastMessage(s){if(typeof toast==='function')toast(s);else if(typeof window.showToast==='function')window.showToast(s);else alert(s)}
let referralLiveRefreshTimer=null,referralLoadInProgress=false;
function startReferralLiveRefresh(){if(referralLiveRefreshTimer)clearInterval(referralLiveRefreshTimer);referralLiveRefreshTimer=setInterval(()=>{const modal=$('#referralModal');if(!modal||modal.classList.contains('hidden')||document.hidden||referralLoadInProgress)return;load(true)},10000)}
function showModal(){const m=$('#referralModal');if(!m)return;m.classList.remove('hidden');document.body.style.overflow='hidden';view('dashboard');load();startReferralLiveRefresh()}
function hideModal(){const m=$('#referralModal');m?.classList.add('hidden');document.body.style.overflow='';if(referralLiveRefreshTimer){clearInterval(referralLiveRefreshTimer);referralLiveRefreshTimer=null}}
function localTierName(name){const i=tierNames.indexOf(name);return i<0?(name||tierNames[0]):(tierNamesByLanguage[window.mayaReferralLanguage||'en']||tierNames)[i];}
const badgeColors=['#a8b0bd','#74c8ff','#d58aff','#c0c8d4','#ffd36b','#8edbff','#a88cff','#f0a6dc','#ffcf66'];
const badgeShapes=['<path d="M24 8l3.8 9.1 9.8.8-7.5 6.4 2.3 9.5-8.4-5.1-8.4 5.1 2.3-9.5-7.5-6.4 9.8-.8z"/>','<path d="M24 37S9 28 9 18a8 8 0 0 1 15-4 8 8 0 0 1 15 4c0 10-15 19-15 19z"/>','<path d="M24 7l4.5 11.5L41 24l-12.5 5.5L24 41l-4.5-11.5L7 24l12.5-5.5z"/>','<path d="M12 14h24v20H12z M16 10h16v4H16z M16 34h16v4H16z"/><path d="M18 20h12v8H18z" fill="#fff" fill-opacity=".45"/>','<path d="M9 17l9 5 6-12 6 12 9-5-4 21H13z"/>','<path d="M24 6l14 18-14 18L10 24z"/><path d="M24 6v36M10 24h28" fill="none" stroke="#fff" stroke-width="2"/>','<path d="M27 5L13 26h10l-3 17 15-23H25z"/>','<path d="M24 7l5 7 9 2-6 7 1 10-9-4-9 4 1-10-6-7 9-2z"/>','<path d="M24 5l4 12 12 4-12 4-4 13-4-13-12-4 12-4z"/>'];
function badgeIcon(i){const c=badgeColors[i]||badgeColors[0],shape=badgeShapes[i]||badgeShapes[0];return '<svg class="ref-badge-icon" viewBox="0 0 48 48" role="img" aria-label="'+safe(localTierName(tierNames[i]))+'"><defs><linearGradient id="badgeGrad'+i+'" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="'+c+'"/></linearGradient></defs><circle cx="24" cy="24" r="21" fill="url(#badgeGrad'+i+')" stroke="#fff" stroke-width="1.5"/><circle cx="24" cy="24" r="15" fill="#271b36" stroke="#fff" stroke-opacity=".55"/><g fill="'+c+'" stroke="#fff" stroke-width="1.1" stroke-linejoin="round">'+shape+'</g></svg>';}
function miniBadgeIcon(tier){const i=Math.max(0,tierNames.indexOf(tier||'Starter Member')),c=badgeColors[i],shape=badgeShapes[i];return '<svg class="maya-tier-mini-icon" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="'+c+'" stroke="#fff" stroke-width="1"/><g transform="translate(2 2) scale(.333)" fill="#271b36" stroke="#fff" stroke-width="1.5" stroke-linejoin="round">'+shape+'</g></svg>'}
function renderBadges(data,t){const count=Number(data.successful_signups??data.total_referrals??0);const box=$('#refBadgeProgress');if(!box)return;box.innerHTML=tierNames.map((name,i)=>'<div class="ref-badge-item '+(count>=thresholds[i]?'earned':'')+'">'+badgeIcon(i)+'<div class="ref-badge-copy"><strong>'+safe(localTierName(name))+'</strong><small>'+(thresholds[i]===0?'0':thresholds[i])+' '+safe(t.ref)+' · '+(count>=thresholds[i]?safe(t.earned):safe(t.need)+' '+thresholds[i])+'</small></div></div>').join('');}
function tierKey(tier){return String(tier||'Starter Member').toLowerCase().replace(/[^a-z]+/g,'-').replace(/^-|-$/g,'')||'light-member'}
function tierShort(tier){return miniBadgeIcon(tier)}
function identityMarkup(user,tier){if(user.pro_active)return '<span class="live-verified-badge maya-pro-verified-tick" aria-label="MAYABANDHAN Pro verified">✓</span><span class="maya-member-badge-inline maya-pro-vip-badge" title="MAYABANDHAN Pro VIP"><img class="maya-pro-vip-inline-image" src="/static/mayabandhan-pro-vip-badge.svg?v=2" alt="VIP"></span>';if(user.admin_verified)return '<span class="live-verified-badge referral-tick admin-blue-tick" aria-label="Admin verified">✓</span>';if(user.verified||user.quiz_verified)return '<span class="live-verified-badge '+(user.verified&&user.quiz_verified?'combined-tick':user.verified?'referral-tick':'quiz-tick')+'" aria-label="Verified">✓</span>';return '<span class="maya-member-badge-inline" title="'+safe(localTierName(tier||'Starter Member'))+'">'+miniBadgeIcon(tier||'Starter Member')+'</span>'}
window.mayaReferralTierIcon=miniBadgeIcon;window.mayaReferralTierLabel=localTierName;window.mayaReferralTierKey=tierKey;
const referralAvatarObjectUrls=new Map();
async function hydrateReferralAvatars(root){
 if(!root)return;
 const images=Array.from(root.querySelectorAll('img[data-avatar-url]'));
 let cursor=0;
 async function worker(){
  while(cursor<images.length){
   const img=images[cursor++];
   const url=img.dataset.avatarUrl;
   if(!url){img.classList.add('is-fallback');continue;}
   const cached=referralAvatarObjectUrls.get(url);
   if(cached){if(img.src!==cached)img.src=cached;img.classList.remove('is-fallback');continue;}
   img.onload=()=>img.classList.remove('is-fallback');
   img.onerror=()=>img.classList.add('is-fallback');
   try{
    const headers=new Headers();const remember=localStorage.getItem('maya_remember_token')||'';
    if(remember)headers.set('X-Maya-Remember',remember);
    const response=await fetch(url,{credentials:'same-origin',headers,cache:'force-cache'});
    if(!response.ok)throw new Error('Avatar unavailable ('+response.status+')');
    const blob=await response.blob();
    if(!blob.type.startsWith('image/'))throw new Error('Invalid avatar response');
    const objectUrl=URL.createObjectURL(blob);
    referralAvatarObjectUrls.set(url,objectUrl);
    if(img.isConnected){img.classList.remove('is-fallback');img.src=objectUrl}
   }catch(e){
    img.classList.add('is-fallback');
    console.warn('MAYABANDHAN leaderboard avatar unavailable:',url,e);
   }
  }
 }
 await Promise.all(Array.from({length:Math.min(8,images.length)},()=>worker()));
}
window.mayaHydrateReferralAvatars=hydrateReferralAvatars;
function referralAvatarMarkup(x){
 const avatar=String(x.avatar||'').trim();
 const initials=Array.from(avatar||x.name||'M').slice(0,2).join('')||'M';
 const photo='';
 return '<button type="button" class="ref-leader-avatar-button'+(x.has_status?' has-user-status':'')+'" data-status-user-id="'+safe(x.user_id||'')+'" data-status-user-name="'+safe(x.name||'Member')+'" aria-label="'+safe(x.has_status?'View status of '+(x.name||'Member'):'Avatar of '+(x.name||'Member'))+'"><span class="ref-leader-avatar-wrap maya-referral-avatar-wrap"><span class="ref-leader-avatar-initial">'+safe(initials)+'</span>'+photo+(x.pro_active?'<span class="maya-referral-avatar-badge maya-pro-avatar-vip" title="MAYABANDHAN Pro VIP"><img class="maya-pro-vip-badge-image" src="/static/mayabandhan-pro-vip-badge.svg?v=2" alt="VIP"></span>':'<span class="maya-referral-avatar-badge maya-tier-'+tierKey(x.tier)+'" title="'+safe(localTierName(x.tier||'Starter Member'))+'">'+tierShort(x.tier)+'</span>')+'</span></button>';
}
function referralLeaderRow(x,labels){
 const fullName=String(x.name||'Member'),shortName=fullName.length>14?fullName.slice(0,7)+'…'+fullName.slice(-5):fullName;
 const rank=Number(x.rank),top=rank>=1&&rank<=3,rankClass=top?' ref-leader-rank-top ref-leader-rank-'+rank:'';
 return '<div class="ref-leader-row'+(top?' ref-leader-podium ref-leader-podium-'+rank:'')+'"><span class="ref-leader-rank'+rankClass+'" aria-label="Rank '+safe(x.rank??'—')+'">'+safe(x.rank??'—')+'</span>'+referralAvatarMarkup(x)+'<div class="ref-leader-name"><button type="button" class="ref-leader-profile-link" data-profile-user-id="'+safe(x.user_id||'')+'" data-profile-user-name="'+safe(x.name||'Member')+'" data-profile-avatar-url="'+safe(x.avatar_url||'')+'" title="'+safe(fullName)+'">'+safe(shortName)+identityMarkup(x,x.tier)+'</button><small class="ref-leader-meta">'+safe(x.referrals??x.successful_signups??0)+' '+safe(labels.ref)+(Number(x.paid_subscribers||0)>0?' · '+safe(x.paid_subscribers)+' '+safe(labels.paidMeta):'')+'</small></div>'+(window.mayaLiveActionMarkup?.({id:x.user_id,name:x.name,avatar_url:x.avatar_url})||'')+'</div>';
}
function renderLeaderboard(data,labels){
 const rows=Array.isArray(data.leaderboard)?data.leaderboard:[];
 const own=$('#refOwnRank'),box=$('#refLeaderboard');
 if(own){const me=data.me||{};own.innerHTML='<div class="ref-own-profile">'+referralAvatarMarkup({...me,rank:data.rank})+'<div><strong>'+safe(me.name||'Member')+identityMarkup(me,me.tier||data.tier||'Starter Member')+'</strong><small>#'+safe(data.rank??'—')+' · '+safe(me.successful_signups??data.successful_signups??data.total_referrals??0)+' '+safe(labels.ref)+' · '+safe(me.paid_subscribers??data.paid_subscribers??0)+' '+safe(labels.paidMeta)+'</small></div></div>';}
 if(!box)return;
 box.innerHTML=rows.length?rows.map(x=>referralLeaderRow(x,labels)).join(''):'<p class="ref-loading">'+safe(labels.empty)+'</p>';
 hydrateReferralAvatars(own);hydrateReferralAvatars(box);
}
async function load(silent=false){
 if(referralLoadInProgress)return;
 referralLoadInProgress=true;
 const t=tr(),uid=localStorage.getItem('maya_uid')||'';
 const set=(id,v)=>{const e=$(id);if(e)e.textContent=v};
 set('#referralHeading',t.heading);set('#refTierGuideTitle',t.levels);set('#refLinkTitle',t.linkTitle);set('#refLinkHint',t.linkHint);set('#refGuideTitle',t.guide);set('#refRewardGuideTitle',t.badges);set('#refBoardTitle',t.board);set('#refBoardSubtitle',t.top);set('#refCopy',t.copy);set('#refShare',t.share);$('#referralClose')?.setAttribute('aria-label',t.close);set('#refDashboardTab',t.dashboard);set('#refLeaderboardTab',t.leaderboard);set('#refGuideList','');const guide=$('#refGuideList');if(guide)guide.innerHTML=t.steps.map(x=>'<li>'+safe(x)+'</li>').join('');set('#refTotalLabel',t.total);set('#refSignupLabel',t.signups);set('#refPaidLabel',t.paid);set('#refRewardLabel',t.months);set('#refTierLabel',t.tier);set('#refPaymentNotice',t.rewardInfo+' '+t.planInfo);set('#refFreeMonthTitle',t.freeMonthTitle);
 const board=$('#refLeaderboard');if(!silent&&board)board.innerHTML='<p class="ref-loading">'+safe(t.loading)+'</p>';
 const link=$('#referralLink');if(!silent&&link){link.value='';link.placeholder='Loading referral link…';}
 try{
  if(!uid)throw new Error('Login required');
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000);
  await window.refreshMayaUserAvatars?.();
  let data;try{data=await api('/api/referrals/'+encodeURIComponent(uid)+'?refresh='+Date.now(),{signal:controller.signal,cache:'no-store'});}finally{clearTimeout(timer);}
  if(link){link.value=data.link||'';link.placeholder=data.link?'':'Referral link unavailable';link.title=data.link||'';}
  set('#refTotal',data.total_referrals??0);set('#refSignups',data.successful_signups??0);set('#refPaid',data.paid_subscribers??0);set('#refRewards',data.reward_months??0);set('#referralTier',localTierName(data.tier||'Starter Member'));set('#refRankPill',t.rank+' #'+(data.rank??'—'));
  const paid=Number(data.paid_subscribers||0),cycle=Number(data.paid_referrals_in_current_cycle??(paid%3)),freeLeft=Number(data.referrals_to_next_free_month??(3-cycle));
  const fill=$('#refFreeProgressFill');if(fill)fill.style.width=(Math.min(3,Math.max(0,cycle))/3*100)+'%';
  set('#refFreeProgressText',t.freeMonthProgress(cycle,freeLeft));
  renderBadges(data,t);
  const left=Number(data.referrals_to_next_badge||0);set('#refBadgeNext',data.next_badge_at!==null&&data.next_badge_at!==undefined?t.next+': '+left+' / '+data.next_badge_at+' '+t.ref:(Number(data.paid_subscribers)>=20?'All 9 referral badges earned!':''));
  const tierList=$('#refTierList');if(tierList)tierList.innerHTML=tierNames.map((name,i)=>'<div class="ref-tier-item">'+badgeIcon(i)+'<div><strong>'+safe(localTierName(name))+'</strong><small>'+thresholds[i]+' '+safe(t.paidMeta)+'</small></div></div>').join('');
  renderLeaderboard(data,t);
 }catch(e){
  if(!silent){
   if(link){link.value='';link.placeholder=t.error;}
   if(board)board.innerHTML='<p class="ref-loading">'+safe(t.error)+' <button type="button" id="refRetry">'+safe(t.retry)+'</button></p>';
   $('#refRetry')?.addEventListener('click',load);
   const own=$('#refOwnRank');if(own)own.textContent=t.me+': unavailable';
  }
  console.error('MAYABANDHAN referral load failed:',e);
 }finally{referralLoadInProgress=false}
}
async function copyText(value){if(!value)throw new Error('No referral link');if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(value);return;}const area=document.createElement('textarea');area.value=value;area.readOnly=true;area.style.position='fixed';area.style.opacity='0';area.style.left='-9999px';document.body.appendChild(area);area.focus();area.select();area.setSelectionRange(0,area.value.length);const ok=document.execCommand('copy');area.remove();if(!ok)throw new Error('Copy failed');}
async function copyLink(){const value=$('#referralLink')?.value?.trim();if(!value){toastMessage(tr().error);return;}try{await copyText(value);toastMessage(tr().copied);}catch(e){toastMessage(tr().error);}}
async function shareLink(){const value=$('#referralLink')?.value?.trim();if(!value){toastMessage(tr().error);return;}const payload={title:'MAYABANDHAN',text:tr().shareText+' '+value,url:value};if(typeof navigator.share==='function'){try{await navigator.share(payload);return;}catch(e){if(e?.name==='AbortError')return;}}try{await copyText(value);toastMessage(tr().copied);}catch(e){toastMessage(tr().error);}}
async function openStatusFromLeaderboard(userId,name){try{const data=await api('/api/live/status/'+encodeURIComponent(userId));if(Array.isArray(data.statuses)&&data.statuses.length){await window.openUserStories?.(userId,name,data);return;}toastMessage(window.mayaReferralLanguage==='bn'?'এই সদস্যের কোনো সক্রিয় স্ট্যাটাস নেই':window.mayaReferralLanguage==='hi'?'इस सदस्य की कोई सक्रिय स्टेटस नहीं है':'This member has no active status');}catch(e){toastMessage(e.message||tr().error)}}
/* Capture leaderboard-name clicks before any modal/list handlers can swallow them. */
document.addEventListener('click',e=>{
 const link=e.target?.closest?.('.ref-leader-profile-link');
 if(!link)return;
 e.preventDefault();
 e.stopPropagation();
 const targetId=link.dataset.profileUserId||'';
 if(!targetId)return;
 if(targetId===(localStorage.getItem('maya_uid')||'')){
  $('#profileMenuToggle')?.click();
  return;
 }
 if(typeof window.openLiveUserProfile==='function'){
  window.openLiveUserProfile({id:targetId,name:link.dataset.profileUserName||'Member',avatar_url:link.dataset.profileAvatarUrl||''});
 }
},true);
document.addEventListener('click',e=>{const avatarButton=e.target?.closest?.('.ref-leader-avatar-button');if(avatarButton){e.preventDefault();const targetId=avatarButton.dataset.statusUserId||'';if(!targetId)return;const targetName=avatarButton.dataset.statusUserName||'Member';const hasStatus=avatarButton.classList.contains('has-user-status');if(hasStatus&&typeof window.openUserStories==='function'){window.openUserStories(targetId,targetName);return;}if(targetId===(localStorage.getItem('maya_uid')||'')){$('#profileMenuToggle')?.click();return;}if(typeof window.openLiveUserProfile==='function')window.openLiveUserProfile({id:targetId,name:targetName});return;}const profileLink=e.target?.closest?.('.ref-leader-profile-link');if(profileLink){e.preventDefault();const targetId=profileLink.dataset.profileUserId||'';if(!targetId)return;if(targetId===(localStorage.getItem('maya_uid')||'')){$('#profileMenuToggle')?.click();return}if(typeof window.openLiveUserProfile==='function')window.openLiveUserProfile({id:targetId,name:profileLink.dataset.profileUserName||'Member',avatar_url:profileLink.dataset.profileAvatarUrl||''});return;}const id=e.target?.closest?.('button')?.id;if(id==='shareApp'){e.preventDefault();showModal()}else if(id==='referralClose'){e.preventDefault();hideModal()}else if(id==='refCopy'){e.preventDefault();copyLink()}else if(id==='refShare'){e.preventDefault();shareLink()}else if(id==='refDashboardTab'){e.preventDefault();view('dashboard')}else if(id==='refLeaderboardTab'){e.preventDefault();view('leaderboard')}});
$('#referralModal')?.addEventListener('click',e=>{if(e.target.id==='referralModal')hideModal()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#referralModal')?.classList.contains('hidden'))hideModal()});
async function refreshProfileTier(){const id=localStorage.getItem('maya_uid')||'';if(!id)return;try{const data=await api('/api/referrals/'+encodeURIComponent(id));const tier=$('#userMembershipTier'),badge=$('#userReferralVerified'),me=data.me||{};tier?.classList.add('hidden');badge?.classList.add('hidden');const name=$('#userProfileName');if(name&&window.mayaAppendReferralIdentity){name.replaceChildren(document.createTextNode(me.name||'Member'));window.mayaAppendReferralIdentity(name,{membership_tier:data.tier||'Starter Member',admin_verified:!!me.admin_verified,referral_verified:!!me.referral_verified,quiz_verified:!!me.quiz_verified})}}catch(e){}}
$('#profileMenuToggle')?.addEventListener('click',()=>setTimeout(refreshProfileTier,250));
window.addEventListener('maya:profile-avatar-updated',()=>{if(!$('#referralModal')?.classList.contains('hidden'))load(true)});
window.mayaReferralLanguage=localStorage.getItem('maya_language')||'bn';
$('#language')?.addEventListener('change',()=>{window.mayaReferralLanguage=$('#language').value;if(!$('#referralModal')?.classList.contains('hidden'))load(true);if(!$('#userProfileModal')?.classList.contains('hidden'))refreshProfileTier()});
})();