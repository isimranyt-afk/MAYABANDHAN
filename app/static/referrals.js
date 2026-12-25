(()=>{
'use strict';
const $=s=>document.querySelector(s);
const copy={
 bn:{heading:'রেফারেল ও পুরস্কার',tier:'তোমার মেম্বারশিপ',rank:'র‍্যাঙ্ক',total:'মোট রেফারেল',signups:'সফল সাইনআপ',paid:'পেইড সাবস্ক্রাইবার',months:'ফ্রি মাস অর্জন',linkTitle:'তোমার ব্যক্তিগত রেফারেল লিংক',linkHint:'এই লিংক শেয়ার করো। নতুন কেউ সফলভাবে অ্যাকাউন্ট খুললেই রেফারেল গণনা হবে।',copy:'লিংক কপি',share:'লিংক শেয়ার',shareText:'MAYABANDHAN-এ আমার সঙ্গে যোগ দাও',guide:'কীভাবে কাজ করে',steps:['তোমার ব্যক্তিগত লিংক বন্ধুদের সঙ্গে শেয়ার করো।','লিংকে ঢুকলেই রেফারেল গণনা হবে না।','নতুন ব্যবহারকারী OTP যাচাই করে অ্যাকাউন্ট খুললে তবেই রেফারেল যুক্ত হবে।','একজন নতুন ব্যবহারকারী একবারই গণনা হবে; নিজের লিংক নিজে ব্যবহার করলে গণনা হবে না।'],rewardTitle:'সাবস্ক্রিপশন রিওয়ার্ড',reward:'প্রতি ৫ জন আলাদা রেফার করা ব্যবহারকারী পেইড সাবস্ক্রিপশন নিলে ১ মাস ফ্রি সাবস্ক্রিপশন। ১০ জনে ২ মাস, ১৫ জনে ৩ মাস—এভাবে চলবে।',notice:'পেইড পেমেন্ট যাচাই ব্যবস্থা এখনো যুক্ত হয়নি। তাই পেইড কাউন্ট ও ফ্রি মাস আপাতত ০ থাকবে; যাচাই ছাড়া কোনো রিওয়ার্ড দেওয়া হবে না।',board:'শীর্ষ ২০০ লিডারবোর্ড',top:'শীর্ষ ১০ জন নীল ভেরিফিকেশন ব্যাজ পাবেন',loading:'লিডারবোর্ড লোড হচ্ছে…',empty:'এখনো কোনো রেফারেল নেই।',me:'তোমার বর্তমান র‍্যাঙ্ক',ref:'রেফারেল',paidMeta:'পেইড',copied:'রেফারেল লিংক কপি হয়েছে',error:'রেফারেল তথ্য লোড করা যায়নি। আবার চেষ্টা করো।',close:'বন্ধ করুন',tierNames:{'Light Member':'লাইট মেম্বার','Superstar Member':'সুপারস্টার মেম্বার','Silver':'সিলভার','Gold':'গোল্ড','Diamond':'ডায়মন্ড','Ultra':'আল্ট্রা','Premium Ultra':'প্রিমিয়াম আল্ট্রা','Super Ultra':'সুপার আল্ট্রা'}},
 hi:{heading:'रेफ़रल और पुरस्कार',tier:'आपकी सदस्यता',tierNames:{'Light Member':'लाइट मेंबर','Superstar Member':'सुपरस्टार मेंबर','Silver':'सिल्वर','Gold':'गोल्ड','Diamond':'डायमंड','Ultra':'अल्ट्रा','Premium Ultra':'प्रीमियम अल्ट्रा','Super Ultra':'सुपर अल्ट्रा'},rank:'रैंक',total:'कुल रेफ़रल',signups:'सफल साइनअप',paid:'पेड सब्सक्राइबर',months:'मुफ़्त महीने',linkTitle:'आपका व्यक्तिगत रेफ़रल लिंक',linkHint:'इस लिंक को साझा करें। नया उपयोगकर्ता सफलतापूर्वक अकाउंट बनाने के बाद ही रेफ़रल गिना जाएगा।',copy:'लिंक कॉपी करें',share:'लिंक शेयर करें',shareText:'MAYABANDHAN पर मेरे साथ जुड़ें',guide:'यह कैसे काम करता है',steps:['अपना व्यक्तिगत लिंक दोस्तों के साथ साझा करें।','केवल लिंक खोलने से रेफ़रल नहीं गिना जाएगा।','नया उपयोगकर्ता OTP सत्यापित करके अकाउंट बनाएगा, तभी रेफ़रल जुड़ेगा।','एक नया उपयोगकर्ता केवल एक बार गिना जाएगा; खुद का लिंक इस्तेमाल करने पर गिनती नहीं होगी।'],rewardTitle:'सब्सक्रिप्शन रिवॉर्ड',reward:'हर 5 अलग-अलग रेफ़रल किए गए उपयोगकर्ताओं के पेड सब्सक्रिप्शन पर 1 महीना मुफ़्त। 10 पर 2 महीने, 15 पर 3 महीने—इसी तरह।',notice:'पेड भुगतान सत्यापन अभी जुड़ा नहीं है। इसलिए पेड काउंट और मुफ़्त महीने अभी 0 रहेंगे; सत्यापन के बिना कोई रिवॉर्ड नहीं मिलेगा।',board:'शीर्ष 200 लीडरबोर्ड',top:'शीर्ष 10 को नीला वेरिफ़िकेशन बैज मिलेगा',loading:'लीडरबोर्ड लोड हो रहा है…',empty:'अभी कोई रेफ़रल नहीं है।',me:'आपकी वर्तमान रैंक',ref:'रेफ़रल',paidMeta:'पेड',copied:'रेफ़रल लिंक कॉपी हो गया',error:'रेफ़रल जानकारी लोड नहीं हुई। फिर कोशिश करें।',close:'बंद करें'},
 en:{heading:'Referral and Rewards',tier:'Your membership',rank:'Rank',total:'Total referrals',signups:'Successful signups',paid:'Paid subscribers',months:'Free months earned',linkTitle:'Your personal referral link',linkHint:'Share this link. A referral counts only after a new user successfully registers an account.',copy:'Copy Link',share:'Share Link',shareText:'Join me on MAYABANDHAN',guide:'How it works',steps:['Share your personal link with friends.','Opening the link alone does not count as a referral.','The referral is recorded only after a new user verifies OTP and creates an account.','Each new account counts once; using your own link does not count.'],rewardTitle:'Subscription rewards',reward:'Earn 1 free month for every 5 distinct referred users who become paid subscribers. 10 paid subscribers earn 2 months, 15 earn 3 months, and so on.',notice:'Payment verification is not connected yet. Paid counts and free months will remain 0 until verified payments are integrated; no reward is granted without verification.',board:'Top 200 leaderboard',top:'Only the Top 10 receive the blue verification badge',loading:'Loading leaderboard…',empty:'No referrals yet.',me:'Your current rank',ref:'referrals',paidMeta:'paid',copied:'Referral link copied',error:'Could not load referral details. Please try again.',close:'Close'}
};
const tr=()=>copy[window.mayaReferralLanguage||'en']||copy.en;
function safe(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function showModal(){const m=$('#referralModal');if(!m)return;m.classList.remove('hidden');document.body.style.overflow='hidden';load()}
function hideModal(){const m=$('#referralModal');m?.classList.add('hidden');document.body.style.overflow=''}
async function load(){
 const t=tr(),uid=localStorage.getItem('maya_uid')||'';
 $('#referralHeading').textContent=t.heading||'Referral and Rewards';$('#refLinkTitle').textContent=t.linkTitle;$('#refLinkHint').textContent=t.linkHint;$('#refGuideTitle').textContent=t.guide;$('#refRewardGuideTitle').textContent=t.rewardTitle;$('#refRewardGuide').textContent=t.reward;$('#refPaymentNotice').textContent=t.notice;$('#refBoardTitle').textContent=t.board;$('#refBoardSubtitle').textContent=t.top;$('#refCopy').textContent=t.copy;$('#refShare').textContent=t.share;$('#referralClose').setAttribute('aria-label',t.close);
 $('#refGuideList').innerHTML=t.steps.map(x=>'<li>'+safe(x)+'</li>').join('');
 $('#refTotalLabel').textContent=t.total;$('#refSignupLabel').textContent=t.signups;$('#refPaidLabel').textContent=t.paid;$('#refRewardLabel').textContent=t.months;$('#refTierLabel').textContent=t.tier;
 $('#refLeaderboard').innerHTML='<p class="ref-loading">'+safe(t.loading)+'</p>';
 try{
  const data=await api('/api/referrals/'+encodeURIComponent(uid));
  $('#referralLink').value=data.link||'';
  $('#refTotal').textContent=data.total_referrals??0;$('#refSignups').textContent=data.successful_signups??0;$('#refPaid').textContent=data.paid_subscribers??0;$('#refRewards').textContent=data.reward_months??0;
  $('#referralTier').textContent=(t.tierNames&&t.tierNames[data.tier])||data.tier||'Light Member';$('#refRankPill').textContent=t.rank+' '+(data.rank||'—');
  const own=$('#refOwnRank');if(data.rank>200){own.classList.remove('hidden');own.textContent=t.me+': #'+data.rank}else own.classList.add('hidden');
  const rows=data.leaderboard||[];$('#refLeaderboard').innerHTML=rows.length?rows.map(x=>'<div class="ref-leader-row"><span class="ref-leader-rank">#'+x.rank+'</span><img class="ref-leader-avatar" src="'+safe(x.avatar_url)+'" alt="" onerror="this.style.display=\'none\'"><div class="ref-leader-name">'+safe(x.name)+(x.verified?'<span class="live-verified-badge" aria-label="Verified">✓</span>':'')+'<small class="ref-leader-meta">'+x.referrals+' '+safe(t.ref)+' · '+x.paid_subscribers+' '+safe(t.paidMeta)+'</small></div></div>').join(''):'<p class="ref-loading">'+safe(t.empty)+'</p>';
 }catch(e){$('#refLeaderboard').innerHTML='<p class="ref-loading">'+safe(t.error)+'</p>'}
}
async function copyLink(){const v=$('#referralLink')?.value;if(!v)return;try{await navigator.clipboard.writeText(v)}catch(e){const el=$('#referralLink');el.select();document.execCommand('copy')}if(typeof toast==='function')toast(tr().copied)}
async function shareLink(){const v=$('#referralLink')?.value;if(!v)return;if(navigator.share){try{await navigator.share({title:'MAYABANDHAN',text:tr().shareText,url:v})}catch(e){}}else copyLink()}
$('#shareApp')?.addEventListener('click',showModal);$('#referralClose')?.addEventListener('click',hideModal);$('#referralModal')?.addEventListener('click',e=>{if(e.target.id==='referralModal')hideModal()});$('#refCopy')?.addEventListener('click',copyLink);$('#refShare')?.addEventListener('click',shareLink);
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#referralModal')?.classList.contains('hidden'))hideModal()});

async function refreshProfileTier(){
 const id=localStorage.getItem('maya_uid')||'';if(!id)return;
 try{
  const data=await api('/api/referrals/'+encodeURIComponent(id));
  const tier=$('#userMembershipTier'),badge=$('#userReferralVerified');
  const t=tr();if(tier)tier.textContent=(t.tierNames&&t.tierNames[data.tier])||data.tier||'Light Member';
  if(badge){badge.classList.toggle('hidden',!data.verified);badge.innerHTML=data.verified?'<span class="live-verified-badge" aria-label="Verified">✓</span>':''}
 }catch(e){}
}
$('#profileMenuToggle')?.addEventListener('click',()=>setTimeout(refreshProfileTier,250));

window.mayaReferralLanguage=localStorage.getItem('maya_language')||'bn';
const langSelect=$('#language');langSelect?.addEventListener('change',()=>{window.mayaReferralLanguage=langSelect.value;if(!$('#referralModal')?.classList.contains('hidden'))load()});
})();
