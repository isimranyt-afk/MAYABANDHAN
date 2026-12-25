(()=>{
'use strict';
const $=s=>document.querySelector(s);
const tierNames=['Light Member','Superstar Member','Silver','Gold','Diamond','Ultra','Premium Ultra','Super Ultra'];
const thresholds=[1,3,5,8,12,15,18,20];
const copy={
 bn:{heading:'রেফারেল ও পুরস্কার',tier:'তোমার মেম্বারশিপ',rank:'র‍্যাঙ্ক',total:'মোট রেফারেল',signups:'সফল সাইনআপ',paid:'পেইড সাবস্ক্রাইবার',months:'ফ্রি মাস অর্জন',linkTitle:'তোমার ব্যক্তিগত রেফারেল লিংক',linkHint:'এই লিংক শেয়ার করো। নতুন কেউ OTP যাচাই করে অ্যাকাউন্ট খুললেই রেফারেল গণনা হবে।',copy:'লিংক কপি',share:'লিংক শেয়ার',shareText:'MAYABANDHAN-এ আমার সঙ্গে যোগ দাও',guide:'কীভাবে কাজ করে',steps:['তোমার ব্যক্তিগত লিংক বন্ধুদের সঙ্গে শেয়ার করো।','শুধু লিংক খুললে রেফারেল গণনা হবে না।','নতুন ব্যবহারকারী OTP যাচাই করে অ্যাকাউন্ট খুললে রেফারেল যুক্ত হবে।','প্রতি নতুন অ্যাকাউন্ট একবারই গণনা হবে; নিজের লিংক নিজে ব্যবহার করলে গণনা হবে না।'],badges:'রেফারেল ব্যাজ',levels:'মেম্বারশিপের ধাপ',board:'শীর্ষ ২০০ লিডারবোর্ড',top:'কমপক্ষে ১টি সফল রেফারেল লাগবে। Top 10 পাবে Blue Tick।',loading:'লিডারবোর্ড লোড হচ্ছে…',empty:'এখনো কোনো যোগ্য রেফারেল লিডার নেই।',me:'তোমার বর্তমান র‍্যাঙ্ক',ref:'রেফারেল',paidMeta:'পেইড',copied:'রেফারেল লিংক কপি হয়েছে',error:'রেফারেল তথ্য লোড করা যায়নি। আবার চেষ্টা করো।',close:'বন্ধ করুন',dashboard:'ড্যাশবোর্ড',leaderboard:'লিডারবোর্ড',next:'পরের ব্যাজ পেতে আরও',earned:'পেয়েছ',locked:'লাগবে'},
 hi:{heading:'रेफ़रल और पुरस्कार',tier:'आपकी सदस्यता',rank:'रैंक',total:'कुल रेफ़रल',signups:'सफल साइनअप',paid:'पेड सब्सक्राइबर',months:'मुफ़्त महीने',linkTitle:'आपका व्यक्तिगत रेफ़रल लिंक',linkHint:'लिंक साझा करें। OTP सत्यापन के बाद खाता बनने पर ही रेफ़रल गिना जाएगा।',copy:'लिंक कॉपी करें',share:'लिंक शेयर करें',shareText:'MAYABANDHAN पर मेरे साथ जुड़ें',guide:'यह कैसे काम करता है',steps:['अपना लिंक दोस्तों के साथ साझा करें।','सिर्फ लिंक खोलने से रेफ़रल नहीं गिना जाएगा।','OTP सत्यापन के बाद नया खाता बनने पर रेफ़रल जुड़ेगा।','हर नया खाता केवल एक बार गिना जाएगा।'],badges:'रेफ़रल बैज',levels:'सदस्यता स्तर',board:'शीर्ष 200 लीडरबोर्ड',top:'लीडरबोर्ड के लिए कम से कम 1 सफल रेफ़रल। Top 10 को Blue Tick।',loading:'लीडरबोर्ड लोड हो रहा है…',empty:'अभी कोई योग्य रेफ़रल लीडर नहीं है।',me:'आपकी वर्तमान रैंक',ref:'रेफ़रल',paidMeta:'पेड',copied:'रेफ़रल लिंक कॉपी हो गया',error:'रेफ़रल जानकारी लोड नहीं हुई। फिर कोशिश करें।',close:'बंद करें',dashboard:'डैशबोर्ड',leaderboard:'लीडरबोर्ड',next:'अगला बैज पाने के लिए और',earned:'मिल गया',locked:'ज़रूरी'},
 en:{heading:'Referral and Rewards',tier:'Your membership',rank:'Rank',total:'Total referrals',signups:'Successful signups',paid:'Paid subscribers',months:'Free months earned',linkTitle:'Your personal referral link',linkHint:'Share this link. A referral counts only after a new user verifies OTP and creates an account.',copy:'Copy Link',share:'Share Link',shareText:'Join me on MAYABANDHAN',guide:'How it works',steps:['Share your personal link with friends.','Opening the link alone does not count.','A referral is recorded after a new user verifies OTP and registers.','Each new account counts once; self-referrals are not counted.'],badges:'Referral badges',levels:'Membership levels',board:'Top 200 leaderboard',top:'At least 1 successful referral is required. Top 10 receive the Blue Tick.',loading:'Loading leaderboard…',empty:'No eligible referral leaders yet.',me:'Your current rank',ref:'referrals',paidMeta:'paid',copied:'Referral link copied',error:'Could not load referral details. Please try again.',close:'Close',dashboard:'Dashboard',leaderboard:'Leaderboard',next:'More referrals needed for next badge',earned:'Earned',locked:'Need'}
};
const tr=()=>copy[window.mayaReferralLanguage||'en']||copy.en;
function safe(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function view(which){
 const dash=which==='dashboard';
 $('#refDashboardView')?.classList.toggle('hidden',!dash);
 $('#refLeaderboardView')?.classList.toggle('hidden',dash);
 $('#refDashboardTab')?.classList.toggle('active',dash);
 $('#refLeaderboardTab')?.classList.toggle('active',!dash);
 $('#refDashboardTab')?.setAttribute('aria-selected',String(dash));
 $('#refLeaderboardTab')?.setAttribute('aria-selected',String(!dash));
 $('#referralScroll')?.scrollTo?.({top:0,behavior:'instant'});
}
function showModal(){const m=$('#referralModal');if(!m)return;m.classList.remove('hidden');document.body.style.overflow='hidden';view('dashboard');load()}
function hideModal(){const m=$('#referralModal');m?.classList.add('hidden');document.body.style.overflow=''}
function toastMessage(s){if(typeof toast==='function')toast(s);else if(typeof window.showToast==='function')window.showToast(s)}
function renderBadges(data,t){
 const count=Number(data.total_referrals||0);
 $('#refBadgeProgress').innerHTML=thresholds.map((n,i)=>'<div class="ref-badge-item '+(count>=n?'earned':'')+'"><strong>'+safe(tierNames[i])+'</strong><small>'+(count>=n?t.earned:t.locked+' '+n)+' · '+n+'</small></div>').join('');
}
async function load(){
 const t=tr(),uid=localStorage.getItem('maya_uid')||'';
 $('#referralHeading').textContent=t.heading;$('#refTierGuideTitle').textContent=t.levels;
 $('#refLinkTitle').textContent=t.linkTitle;$('#refLinkHint').textContent=t.linkHint;$('#refGuideTitle').textContent=t.guide;
 $('#refRewardGuideTitle').textContent=t.badges;$('#refBoardTitle').textContent=t.board;$('#refBoardSubtitle').textContent=t.top;
 $('#refCopy').textContent=t.copy;$('#refShare').textContent=t.share;$('#referralClose').setAttribute('aria-label',t.close);
 $('#refDashboardTab').textContent=t.dashboard;$('#refLeaderboardTab').textContent=t.leaderboard;
 $('#refGuideList').innerHTML=t.steps.map(x=>'<li>'+safe(x)+'</li>').join('');
 $('#refTotalLabel').textContent=t.total;$('#refSignupLabel').textContent=t.signups;$('#refPaidLabel').textContent=t.paid;$('#refRewardLabel').textContent=t.months;$('#refTierLabel').textContent=t.tier;
 $('#refLeaderboard').innerHTML='<p class="ref-loading">'+safe(t.loading)+'</p>';
 try{
  const data=await api('/api/referrals/'+encodeURIComponent(uid));
  const link=$('#referralLink');link.value=data.link||'';link.setAttribute('value',data.link||'');
  $('#refTotal').textContent=data.total_referrals??0;$('#refSignups').textContent=data.successful_signups??0;$('#refPaid').textContent=data.paid_subscribers??0;$('#refRewards').textContent=data.reward_months??0;
  $('#referralTier').textContent=data.tier||'Light Member';$('#refRankPill').textContent=t.rank+' #'+(data.rank??'—');
  $('#refOwnRank').textContent=t.me+': #'+(data.rank??'—')+' · '+(data.total_referrals??0)+' '+t.ref;
  renderBadges(data,t);
  const left=Number(data.referrals_to_next_badge||0);$('#refBadgeNext').textContent=data.next_badge_at?t.next+': '+left+' / '+data.next_badge_at+' '+t.ref:(data.total_referrals>=20?'All 8 referral badges earned!':'');
  $('#refTierList').innerHTML=tierNames.map((name,i)=>'<div class="ref-tier-item"><strong>'+safe(name)+'</strong><small>'+thresholds[i]+' '+safe(t.ref)+'</small></div>').join('');
  const rows=data.leaderboard||[];
  $('#refLeaderboard').innerHTML=rows.length?rows.map(x=>'<div class="ref-leader-row"><span class="ref-leader-rank">#'+x.rank+'</span><img class="ref-leader-avatar" src="'+safe(x.avatar_url)+'" alt="" onerror="this.style.display=\'none\'"><div class="ref-leader-name">'+safe(x.name)+(x.verified?'<span class="live-verified-badge" aria-label="Verified">✓</span>':'')+'<span class="maya-member-tier">'+safe(x.tier||'Light Member')+'</span><small class="ref-leader-meta">'+x.referrals+' '+safe(t.ref)+' · '+x.paid_subscribers+' '+safe(t.paidMeta)+'</small></div></div>').join(''):'<p class="ref-loading">'+safe(t.empty)+'</p>';
 }catch(e){$('#refLeaderboard').innerHTML='<p class="ref-loading">'+safe(t.error)+'</p>'}
}
async function copyLink(){
 const el=$('#referralLink'),v=el?.value;if(!v){toastMessage(tr().error);return}
 try{
  if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(v);
  else {el.focus();el.select();if(!document.execCommand('copy'))throw new Error('copy failed')}
  toastMessage(tr().copied);
 }catch(e){try{el.focus();el.select();document.execCommand('copy');toastMessage(tr().copied)}catch(_){toastMessage(tr().error)}}
}
async function shareLink(){
 const v=$('#referralLink')?.value;if(!v){toastMessage(tr().error);return}
 const payload={title:'MAYABANDHAN',text:tr().shareText,url:v};
 if(navigator.share){try{await navigator.share(payload);return}catch(e){if(e?.name==='AbortError')return}}
 try{if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(v);else await copyLink();toastMessage(tr().copied)}catch(e){await copyLink()}
}
$('#shareApp')?.addEventListener('click',showModal);
$('#referralClose')?.addEventListener('click',hideModal);
$('#referralModal')?.addEventListener('click',e=>{if(e.target.id==='referralModal')hideModal()});
$('#refCopy')?.addEventListener('click',copyLink);$('#refShare')?.addEventListener('click',shareLink);
$('#refDashboardTab')?.addEventListener('click',()=>view('dashboard'));
$('#refLeaderboardTab')?.addEventListener('click',()=>view('leaderboard'));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#referralModal')?.classList.contains('hidden'))hideModal()});
async function refreshProfileTier(){
 const id=localStorage.getItem('maya_uid')||'';if(!id)return;
 try{const data=await api('/api/referrals/'+encodeURIComponent(id));
  const tier=$('#userMembershipTier'),badge=$('#userReferralVerified');
  if(tier)tier.textContent=data.tier||'Light Member';
  if(badge){badge.classList.toggle('hidden',!data.verified);badge.innerHTML=data.verified?'<span class="live-verified-badge" aria-label="Verified">✓</span>':''}
 }catch(e){}
}
$('#profileMenuToggle')?.addEventListener('click',()=>setTimeout(refreshProfileTier,250));
window.mayaReferralLanguage=localStorage.getItem('maya_language')||'bn';
const langSelect=$('#language');langSelect?.addEventListener('change',()=>{window.mayaReferralLanguage=langSelect.value;if(!$('#referralModal')?.classList.contains('hidden'))load();if(!$('#userProfileModal')?.classList.contains('hidden'))refreshProfileTier()});
})();