(()=>{
const QR_DATA=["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"];
const $=s=>document.querySelector(s);
let plans=[], busy=false, selectedFile=null, selectedPlanId='', qrIndex=0;
const names=["MAYABANDHAN","IMRAN SHOP","IMRAN SEKH"];
const I18N={
bn:{choose:"আপনার প্ল্যান বেছে নিন",wait:"একটু অপেক্ষা করুন…",qrIntro:"যেকোনো UPI অ্যাপ দিয়ে পেমেন্ট করুন। স্ক্রিনশটে প্রাপকের নাম MAYABANDHAN এবং নির্বাচিত প্ল্যানের সঠিক টাকার পরিমাণ স্পষ্ট দেখা যায়—এমন ছবি আপলোড করুন।",payExact:"ঠিক এই টাকার পরিমাণই পেমেন্ট করুন। বেশি বা কম দেবেন না:",fileTooLarge:"ছবির সাইজ ৮ MB-এর মধ্যে রাখুন",qr:"পেমেন্ট QR",download:"QR ডাউনলোড",swipe:"QR বদলাতে ডানে বা বামে সোয়াইপ করুন",upload:"পেমেন্টের স্ক্রিনশট অবশ্যই আপলোড করতে হবে",camera:"ক্যামেরা",gallery:"গ্যালারি",files:"ফাইলস",preview:"নির্বাচিত ছবি",confirmUpload:"ছবি আপলোড করুন ও যাচাই করুন",changePhoto:"অন্য ছবি বেছে নিন",congrats:"অভিনন্দন!",subscriptionSuccess:"আপনার সাবস্ক্রিপশন সফলভাবে চালু হয়েছে।",closeSuccess:"ঠিক আছে",back:"ফিরে যান",update:"প্ল্যান আপডেট",days:"দিন",remaining:"দিন বাকি",save:"সাশ্রয়",pleaseLogin:"আগে লগইন করুন",readScreenshot:"একটু অপেক্ষা করুন… স্ক্রিনশট পড়া হচ্ছে",verify:"পেমেন্টের তথ্য যাচাই হচ্ছে",uploading:"একটু অপেক্ষা করুন… আপলোড হচ্ছে",done:"সম্পন্ন",activated:"সাবস্ক্রিপশন চালু হয়েছে",retry:"আবার চেষ্টা করুন",uploadFailed:"আপলোড ব্যর্থ হয়েছে",uploadedPending:"স্ক্রিনশট সার্ভারে আপলোড হয়েছে",uploadedPendingMessage:"স্ক্রিনশটের Amount স্বয়ংক্রিয়ভাবে পড়া যায়নি। Amount স্পষ্ট দেখা যায় এমন ছবি দিয়ে আবার চেষ্টা করুন।",plansFailed:"প্ল্যান লোড করা যায়নি",loginAgain:"আবার লগইন করুন",paymentFailed:"পেমেন্ট যাচাই করা যায়নি",ocrFailed:"OCR লোড করা যায়নি",qrLabel:"পেমেন্ট QR",paymentNotice:"QR কোডের স্ক্রিনশট নিন অথবা QR ডাউনলোড করে পেমেন্ট করুন। পেমেন্ট করার পর স্ক্রিনশটটি আপলোড করুন। স্ক্রিনশট আপলোড করা অবশ্যই বাধ্যতামূলক। স্ক্রিনশট আপলোড না করলে বা পেমেন্ট ব্যর্থ হলে MAYABANDHAN কর্তৃপক্ষ দায়ী থাকবে না। আপনাদের মূল্যবান সময় আমাদের কাছে গুরুত্বপূর্ণ। ধন্যবাদ।",processing:"প্রসেস হচ্ছে · অনুগ্রহ করে পেছনে যাবেন না"},
hi:{choose:"अपना प्लान चुनें",wait:"कृपया प्रतीक्षा करें…",qrIntro:"किसी भी UPI ऐप से भुगतान करें। स्क्रीनशॉट में प्राप्तकर्ता का नाम MAYABANDHAN और चुने गए प्लान की सही राशि साफ़ दिखनी चाहिए।",payExact:"ठीक इसी राशि का भुगतान करें। न ज़्यादा, न कम:",fileTooLarge:"तस्वीर का आकार 8 MB से कम रखें",qr:"पेमेंट QR",download:"QR डाउनलोड करें",swipe:"QR बदलने के लिए दाएँ या बाएँ स्वाइप करें",upload:"भुगतान का स्क्रीनशॉट अपलोड करना अनिवार्य है",camera:"कैमरा",gallery:"गैलरी",files:"फ़ाइलें",preview:"चुनी गई तस्वीर",confirmUpload:"तस्वीर अपलोड करें और जाँचें",changePhoto:"दूसरी तस्वीर चुनें",congrats:"बधाई हो!",subscriptionSuccess:"आपका सब्सक्रिप्शन सफलतापूर्वक सक्रिय हो गया है।",closeSuccess:"ठीक है",back:"वापस जाएँ",update:"प्लान अपडेट करें",days:"दिन",remaining:"दिन बाकी",save:"बचत",pleaseLogin:"कृपया पहले लॉगिन करें",readScreenshot:"कृपया प्रतीक्षा करें… स्क्रीनशॉट पढ़ा जा रहा है",verify:"भुगतान की जानकारी जाँची जा रही है",uploading:"कृपया प्रतीक्षा करें… अपलोड हो रहा है",done:"पूरा हुआ",activated:"सब्सक्रिप्शन सक्रिय हो गया है",retry:"फिर से कोशिश करें",uploadFailed:"अपलोड विफल हुआ",uploadedPending:"स्क्रीनशॉट सर्वर पर अपलोड हो गया",uploadedPendingMessage:"स्क्रीनशॉट का Amount अपने आप नहीं पढ़ा जा सका। सही Amount साफ़ दिखने वाली तस्वीर से फिर कोशिश करें।",plansFailed:"प्लान लोड नहीं हो सके",loginAgain:"कृपया फिर से लॉगिन करें",paymentFailed:"भुगतान सत्यापित नहीं हो सका",ocrFailed:"OCR लोड नहीं हो सका",qrLabel:"पेमेंट QR",paymentNotice:"QR कोड का स्क्रीनशॉट लें या QR डाउनलोड करके भुगतान करें। भुगतान करने के बाद उसका स्क्रीनशॉट अपलोड करें। स्क्रीनशॉट अपलोड करना अनिवार्य है। स्क्रीनशॉट अपलोड न करने या भुगतान विफल होने पर MAYABANDHAN प्रबंधन जिम्मेदार नहीं होगा। आपका कीमती समय हमारे लिए महत्वपूर्ण है। धन्यवाद।",processing:"प्रोसेस हो रहा है · कृपया वापस न जाएँ"},
en:{choose:"Choose your plan",wait:"Please wait…",qrIntro:"Pay using any UPI app. Upload a clear screenshot showing MAYABANDHAN as the recipient and the exact price of your selected plan.",payExact:"Pay this exact amount. Do not pay more or less:",fileTooLarge:"Keep the image size under 8 MB",qr:"Payment QR",download:"Download QR",swipe:"Swipe left or right to change the QR code",upload:"Payment screenshot is required. Please upload it.",camera:"Camera",gallery:"Gallery",files:"Files",preview:"Selected image",confirmUpload:"Upload image and verify",changePhoto:"Choose another image",congrats:"Congratulations!",subscriptionSuccess:"Your subscription has been activated successfully.",closeSuccess:"OK",back:"Back",update:"Update Plan",days:"days",remaining:"days left",save:"Save",pleaseLogin:"Please log in first",readScreenshot:"Please wait… Reading screenshot",verify:"Verifying payment details",uploading:"Please wait… Uploading",done:"Done",activated:"Subscription activated",retry:"Please try again",uploadFailed:"Upload failed",uploadedPending:"Screenshot uploaded to server",uploadedPendingMessage:"The amount could not be read automatically. Please retry with a clear screenshot showing the exact selected-plan amount.",plansFailed:"Could not load plans",loginAgain:"Please log in again",paymentFailed:"Payment could not be verified",ocrFailed:"OCR could not be loaded",qrLabel:"Payment QR",paymentNotice:"Take a screenshot of the QR code or download it to make the payment. After paying, upload the payment screenshot. Uploading the screenshot is mandatory. MAYABANDHAN authorities will not be responsible if you do not upload the screenshot or if the payment fails. Your valuable time is important to us. Thank you.",processing:"Processing · Please do not back"}};
const LANG=()=>{const v=localStorage.getItem("maya_language")||"bn";return I18N[v]?v:"en"};
const T=k=>I18N[LANG()][k]||I18N.en[k]||k;
const numberText=n=>new Intl.NumberFormat(LANG()==="bn"?"bn-IN":LANG()==="hi"?"hi-IN":"en-IN").format(Number(n)||0);
const PLAN_NAMES={
bn:{monthly:"১ মাস",two_months:"২ মাস",three_months:"৩ মাস",six_months:"৬ মাস",yearly:"১ বছর",pro_monthly:"Pro · ১ মাস",pro_two_months:"Pro · ২ মাস",pro_three_months:"Pro · ৩ মাস",pro_six_months:"Pro · ৬ মাস",pro_yearly:"Pro · ১ বছর"},
hi:{monthly:"1 महीना",two_months:"2 महीने",three_months:"3 महीने",six_months:"6 महीने",yearly:"1 साल",pro_monthly:"Pro · 1 महीना",pro_two_months:"Pro · 2 महीने",pro_three_months:"Pro · 3 महीने",pro_six_months:"Pro · 6 महीने",pro_yearly:"Pro · 1 साल"},
en:{monthly:"1 Month",two_months:"2 Months",three_months:"3 Months",six_months:"6 Months",yearly:"1 Year",pro_monthly:"Pro · 1 Month",pro_two_months:"Pro · 2 Months",pro_three_months:"Pro · 3 Months",pro_six_months:"Pro · 6 Months",pro_yearly:"Pro · 1 Year"}};
const planName=p=>PLAN_NAMES[LANG()][p.id]||p.label;
const API_ERRORS={
"শুধু পেমেন্টের ছবি আপলোড করুন":["শুধু পেমেন্টের ছবি আপলোড করুন","केवल भुगतान की तस्वीर अपलोड करें","Upload a payment image only"],
"ছবির সাইজ ৮ MB-এর মধ্যে রাখুন":["ছবির সাইজ ৮ MB-এর মধ্যে রাখুন","इमेज का आकार 8 MB से कम रखें","Keep the image size under 8 MB"],
"পেমেন্টের তথ্য পড়া যায়নি":["পেমেন্টের তথ্য পড়া যায়নি","भुगतान की जानकारी पढ़ी नहीं जा सकी","Payment details could not be read"],
"প্রাপকের নাম মেলেনি":["প্রাপকের নাম মেলেনি","प्राप्तकर्ता का नाम मेल नहीं खाता","Recipient name does not match"],
"পেমেন্ট SUCCESS দেখাচ্ছে না":["পেমেন্টে SUCCESS দেখাচ্ছে না","भुगतान में SUCCESS नहीं दिख रहा है","Payment does not show SUCCESS"],
"পেমেন্টের Amount পড়া যায়নি":["পেমেন্টের Amount পড়া যায়নি","भुगतान की राशि पढ़ी नहीं जा सकी","Payment amount could not be read"],
"Amount কোনো Subscription Plan-এর সঙ্গে মেলেনি":["Amount কোনো Subscription Plan-এর সঙ্গে মেলেনি","राशि किसी सब्सक्रिप्शन प्लान से मेल नहीं खाती","Amount does not match a subscription plan"],
"UTR Number পড়া যায়নি":["UTR Number পড়া যায়নি","UTR नंबर पढ़ा नहीं जा सका","UTR number could not be read"],
"Subscription পেজের ২ ঘণ্টার সময় শেষ হয়েছে":["Subscription পেজের ২ ঘণ্টার সময় শেষ হয়েছে","सब्सक्रिप्शन पेज की 2 घंटे की समय-सीमा समाप्त हो गई","The 2-hour subscription page window has expired"],
"এই UTR বা Screenshot আগে ব্যবহার করা হয়েছে":["এই UTR বা Screenshot আগে ব্যবহার করা হয়েছে","यह UTR या स्क्रीनशॉट पहले इस्तेमाल हो चुका है","This UTR or screenshot has already been used"],
"Plans could not be loaded":["প্ল্যান লোড করা যায়নি","प्लान लोड नहीं हो सके","Plans could not be loaded"],
"Please log in again":["আবার লগইন করুন","कृपया फिर से लॉगिन करें","Please log in again"],
"Payment যাচাই করা যায়নি":["পেমেন্ট যাচাই করা যায়নি","भुगतान सत्यापित नहीं हो सका","Payment could not be verified"],
"Upload failed":["আপলোড ব্যর্থ হয়েছে","अपलोड विफल हुआ","Upload failed"],
"Subscription চালু হয়েছে":["সাবস্ক্রিপশন চালু হয়েছে","सब्सक्रिप्शन सक्रिय हो गया है","Subscription activated"]};
function localError(message){const key=String(message||"").trim();const row=API_ERRORS[key];return row?row[LANG()==="bn"?0:LANG()==="hi"?1:2]:T("retry")}
function applyPaymentLanguage(){
 const modal=$("#mayaSubscriptionModal");if(!modal)return;
 $("#mayaSubTitle").textContent=T("choose");
 $("#mayaSubQrIntro").textContent=T("qrIntro");
 const paymentNotice=$("#mayaSubPaymentNotice");if(paymentNotice){paymentNotice.textContent=T("paymentNotice");paymentNotice.style.whiteSpace="pre-line";}
 const amountLabel=$("#mayaSubAmountLabel");if(amountLabel)amountLabel.textContent=T("payExact");
 const hint=modal.querySelector(".maya-sub-qr-hint");if(hint)hint.textContent=T("swipe");
 const caption=$("#mayaSubQrCaption");if(caption)caption.textContent=T("qrLabel")+" "+numberText(qrIndex+1)+" / "+numberText(QR_DATA.length);
 $("#mayaSubQrDownload").textContent=T("download");
 const upload=$("#mayaSubPickerActions");if(upload){const setPickerLabel=(id,icon,label)=>{const el=upload.querySelector(id);if(el&&el.firstChild)el.firstChild.nodeValue=icon+" "+label;};setPickerLabel("#mayaSubCameraLabel","📷",T("camera"));setPickerLabel("#mayaSubGalleryLabel","🖼️",T("gallery"));setPickerLabel("#mayaSubFilesLabel","📁",T("files"));}
 $("#mayaSubBack").textContent=T("back");
  const previewTitle=$("#mayaSubPreviewTitle");if(previewTitle)previewTitle.textContent=T("preview");
  const confirmUpload=$("#mayaSubConfirmUpload");if(confirmUpload)confirmUpload.textContent=T("confirmUpload");
 $("#mayaSubClose").setAttribute("aria-label",T("back"));
 $("#mayaSubQrSlider").setAttribute("aria-label",T("qrLabel"));const dots=$("#mayaSubQrDots");if(dots){dots.setAttribute("aria-label",T("qrLabel"));dots.querySelectorAll("button").forEach((b,i)=>b.setAttribute("aria-label",T("qrLabel")+" "+numberText(i+1)));}
 $("#mayaSubQrImage").setAttribute("alt",T("qrLabel"));
 $("#mayaSubQrPrev").setAttribute("aria-label",T("back"));
 $("#mayaSubQrNext").setAttribute("aria-label",T("download"));
 refreshSubscriptionCountdown();
}

function authHeaders(){const h={};const token=localStorage.getItem("maya_remember_token");if(token)h["X-Maya-Remember"]=token;return h;}
function ensureModal(){
 if($("#mayaSubscriptionModal")) return;
 const box=document.createElement("div");box.id="mayaSubscriptionModal";box.className="maya-sub-modal hidden";box.innerHTML=`
 <section class="maya-sub-panel" role="dialog" aria-modal="true" aria-labelledby="mayaSubTitle">
  <button class="maya-sub-close" id="mayaSubClose" aria-label="Close">×</button>
  <header><small>MAYABANDHAN</small><h2 id="mayaSubTitle">${T("choose")}</h2><div class="maya-sub-language" id="mayaSubLanguage" role="group" aria-label="Choose language"><button type="button" data-lang="bn">বাংলা</button><button type="button" data-lang="hi">हिन्दी</button><button type="button" data-lang="en">English</button></div></header>
  <div id="mayaSubPlans" class="maya-sub-plans"><p>${T("wait")}</p></div>
  <section id="mayaSubPayment" class="maya-sub-payment hidden">
   <h3 id="mayaSubSelected"></h3>
   <div class="maya-sub-amount-highlight"><span id="mayaSubAmountLabel">${T("payExact")}</span><strong id="mayaSubAmountValue">₹0</strong></div>
   <p id="mayaSubQrIntro">${T("qrIntro")}</p>
   <p id="mayaSubPaymentNotice">${T("paymentNotice")}</p>
   <div class="maya-sub-qr-slider" id="mayaSubQrSlider" aria-label="Payment QR codes">
    <button type="button" class="maya-sub-qr-arrow" id="mayaSubQrPrev" aria-label="Previous QR">‹</button>
    <figure class="maya-sub-qr-card"><img id="mayaSubQrImage" alt="Payment QR code"><figcaption id="mayaSubQrCaption">${T("qr")} 1 / 3</figcaption><a id="mayaSubQrDownload" download="MAYABANDHAN-Payment-QR-1.png">${T("download")}</a></figure>
    <button type="button" class="maya-sub-qr-arrow" id="mayaSubQrNext" aria-label="Next QR">›</button>
   </div>
   <div class="maya-sub-qr-dots" id="mayaSubQrDots" aria-label="Select QR code"><button type="button" aria-label="QR 1"></button><button type="button" aria-label="QR 2"></button><button type="button" aria-label="QR 3"></button></div>
   <p class="maya-sub-qr-hint">${T("swipe")}</p>
   <div class="maya-sub-picker-actions" id="mayaSubPickerActions"><label id="mayaSubCameraLabel" class="maya-sub-picker-btn">📷 ${T("camera")}<input id="mayaSubCamera" type="file" accept="image/*" capture="environment"></label><label id="mayaSubGalleryLabel" class="maya-sub-picker-btn">🖼️ ${T("gallery")}<input id="mayaSubGallery" type="file" accept="image/*"></label><label id="mayaSubFilesLabel" class="maya-sub-picker-btn">📁 ${T("files")}<input id="mayaSubFiles" type="file"></label></div>
   <section id="mayaSubPreview" class="maya-sub-preview hidden"><p id="mayaSubPreviewTitle">${T("preview")}</p><img id="mayaSubPreviewImage" alt="${T("preview")}"><p id="mayaSubFileName"></p><button id="mayaSubConfirmUpload" type="button" class="maya-sub-confirm">${T("confirmUpload")}</button></section>
   <div id="mayaSubProgress" class="maya-sub-progress hidden"><span id="mayaSubProgressText">${T("wait")}</span><div><i id="mayaSubProgressBar"></i></div></div>
   <p id="mayaSubMessage" role="status"></p>
   <button id="mayaSubBack" type="button" class="maya-sub-secondary">${T("back")}</button>
  </section>
 </section>`;
 document.documentElement.appendChild(box);
 $("#mayaSubLanguage").querySelectorAll("button[data-lang]").forEach(button=>{
  button.addEventListener("click",()=>{
   const next=button.dataset.lang;if(!I18N[next]||next===LANG())return;
   localStorage.setItem("maya_language",next);
   $("#mayaSubLanguage").querySelectorAll("button[data-lang]").forEach(b=>{const active=b.dataset.lang===next;b.classList.toggle("active",active);b.setAttribute("aria-pressed",String(active));});
   applyPaymentLanguage();
   if(!$("#mayaSubPlans").classList.contains("hidden"))loadPlans().catch(e=>{$("#mayaSubPlans").textContent=localError(e.message)||T("wait");});
   else {const selected=plans.find(p=>p.id===selectedPlanId);if(selected)$("#mayaSubSelected").textContent=planName(selected);}
  });
 });
 $("#mayaSubLanguage").querySelectorAll("button[data-lang]").forEach(b=>{const active=b.dataset.lang===LANG();b.classList.toggle("active",active);b.setAttribute("aria-pressed",String(active));});
 
 const brandedQrCache=[];
 let mayaLogoPromise=null;
 const loadQrImage=src=>new Promise((resolve,reject)=>{const image=new Image();image.crossOrigin="anonymous";image.onload=()=>resolve(image);image.onerror=reject;image.src=src;});
 const getBrandedQr=async index=>{
  if(brandedQrCache[index])return brandedQrCache[index];
  const qr=await loadQrImage("data:image/png;base64,"+QR_DATA[index]);
  if(!mayaLogoPromise)mayaLogoPromise=loadQrImage("https://d2ol7oe51mr4n9.cloudfront.net/user_3OFggsSo3w4IeJQSLNP0sDoY8a5/32f91ac0-7c77-4a98-9ac6-c7d571f96b5f.png");
  let logo=null;try{logo=await mayaLogoPromise;}catch(_){brandedQrCache[index]=qr.src;return qr.src;}
  const canvas=document.createElement("canvas"),width=qr.naturalWidth,height=qr.naturalHeight;
  canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext("2d");ctx.drawImage(qr,0,0,width,height);
  const cx=Math.round(width/2),cy=Math.round(height/2),unit=Math.min(width,height);
  // Match the original PhonePe center badge: white outer ring with the
  // MAYABANDHAN mark fitted inside the same circular footprint.
  const badgeRadius=unit*.066,logoSize=unit*.10;
  ctx.save();
  ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality="high";
  ctx.beginPath();ctx.arc(cx,cy,badgeRadius,0,Math.PI*2);
  ctx.fillStyle="#fff";ctx.fill();
  ctx.beginPath();ctx.arc(cx,cy,logoSize/2,0,Math.PI*2);ctx.clip();
  const sw=logo.naturalWidth||logo.width,sh=logo.naturalHeight||logo.height;
  const side=Math.min(sw,sh),sx=(sw-side)/2,sy=(sh-side)/2;
  ctx.drawImage(logo,sx,sy,side,side,cx-logoSize/2,cy-logoSize/2,logoSize,logoSize);
  ctx.restore();
  try{brandedQrCache[index]=canvas.toDataURL("image/png");}catch(_){brandedQrCache[index]=qr.src;}
  return brandedQrCache[index];
 };
 const showQr=(index)=>{
  qrIndex=(index+QR_DATA.length)%QR_DATA.length;
  const current=qrIndex,image=$("#mayaSubQrImage"),download=$("#mayaSubQrDownload");
  $("#mayaSubQrCaption").textContent=T("qrLabel")+" "+numberText(current+1)+" / "+numberText(QR_DATA.length);
  download.download="MAYABANDHAN-Payment-QR-"+(current+1)+".png";
  $("#mayaSubQrDots").querySelectorAll("button").forEach((b,i)=>{b.classList.toggle("active",i===current);b.setAttribute("aria-current",i===current?"true":"false")});
  getBrandedQr(current).then(src=>{if(qrIndex!==current)return;image.src=src;download.href=src;}).catch(()=>{
   if(qrIndex!==current)return;
   const fallback="data:image/png;base64,"+QR_DATA[current];image.src=fallback;download.href=fallback;
  });
 };
 $("#mayaSubQrPrev").onclick=()=>showQr(qrIndex-1);$("#mayaSubQrNext").onclick=()=>showQr(qrIndex+1);
 $("#mayaSubQrDots").querySelectorAll("button").forEach((b,i)=>b.onclick=()=>showQr(i));
 const slider=$("#mayaSubQrSlider");let touchX=null;
 slider.addEventListener("touchstart",e=>{touchX=e.changedTouches[0].clientX},{passive:true});
 slider.addEventListener("touchend",e=>{if(touchX===null)return;const dx=e.changedTouches[0].clientX-touchX;if(Math.abs(dx)>35)showQr(qrIndex+(dx<0?1:-1));touchX=null},{passive:true});
 showQr(0);
 const closeSubscription=()=>{if(busy)return;box.classList.add("hidden");};
 const backSubscription=()=>{if(busy)return;const payment=$("#mayaSubPayment"),plansBox=$("#mayaSubPlans");if(payment&&!payment.classList.contains("hidden")){payment.classList.add("hidden");plansBox.classList.remove("hidden");selectedFile=null;selectedPlanId="";$("#mayaSubMessage").textContent="";return;}closeSubscription();};
 $("#mayaSubClose").onclick=e=>{e.preventDefault();e.stopPropagation();backSubscription();};
 $("#mayaSubBack").onclick=e=>{e.preventDefault();e.stopPropagation();backSubscription();};
 box.addEventListener("click",e=>{if(e.target===box)closeSubscription()});
 document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!box.classList.contains("hidden")){if(busy){e.preventDefault();return;}closeSubscription()}});
}
async function loadPlans(){
 const r=await fetch("/api/subscription/plans",{credentials:"same-origin",cache:"no-store"});if(!r.ok)throw new Error("Plans could not be loaded");
 const d=await r.json();plans=d.plans||[];
 const host=$("#mayaSubPlans");host.replaceChildren();
 const style=document.createElement("style");style.textContent=`
 .maya-sub-columns{display:grid;grid-template-columns:1fr;gap:12px;align-items:start}
 .maya-sub-paid-columns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;align-items:stretch}
 .maya-sub-language{display:flex;justify-content:center;gap:7px;margin:12px auto 2px}
 .maya-sub-language button{min-width:72px;padding:8px 12px;border:1px solid #d9b4d966;border-radius:999px;background:#ffffff0c;color:#f3e8f5;font:700 12px inherit;cursor:pointer}
 .maya-sub-language button.active{border-color:#f0c3df;background:linear-gradient(120deg,#f4c4e1,#dba9df);color:#321b37;box-shadow:0 3px 12px #e9a9d544}
 .maya-sub-column{min-width:0;padding:9px;border:1px solid #ffffff24;border-radius:16px;background:linear-gradient(160deg,#30243b,#1e1828)}
 .maya-sub-column h3{margin:4px 0 10px;text-align:center;font-size:16px}
 .maya-sub-normal{border-color:#a99bc755;background:linear-gradient(160deg,#393047,#211b2b)}
 .maya-sub-pro{border:1px solid #d9ad53;background:linear-gradient(155deg,#46351f,#211a25);box-shadow:0 0 18px #d8aa4b20}
 .maya-sub-plan{display:flex;flex-direction:column;gap:5px;align-items:flex-start;width:100%;margin:0 0 9px;min-width:0;padding:12px 10px;border:1px solid #e6b3df66;border-radius:13px;background:linear-gradient(135deg,#57345f,#30203f);color:#fff;text-align:left}
 .maya-sub-plan strong{font-size:22px;color:#ffe0a8}.maya-sub-plan small{color:#e5cce5}
 .maya-sub-normal .maya-sub-plan{border-color:#bcb0d477;background:linear-gradient(135deg,#494054,#30283c)}
 .maya-sub-normal .maya-sub-plan strong{color:#e8dff6}
 .maya-sub-pro .maya-sub-plan{border-color:#d9ad53;background:linear-gradient(145deg,#5b4322,#30241b)}
 .maya-sub-pro .maya-sub-plan strong,.maya-sub-pro .maya-sub-plan>span{color:#ffdc83}
 .maya-sub-free-card{padding:12px 10px;border:1px solid #a99bc755;border-radius:13px;background:#ffffff09;color:#eee8f5;font-size:11px;line-height:1.55}
 .maya-sub-free-card strong{display:block;margin-bottom:7px;color:#e6dff0;font-size:14px}
 .maya-benefit-list{margin:7px 0 0;padding:0 0 0 14px;text-align:left;color:#eee8f5;font-size:10px;line-height:1.5}
 .maya-benefit-list li{margin:3px 0}
 .maya-sub-pro .maya-benefit-list{color:#ffdf91}
 .maya-sub-normal .maya-benefit-list{color:#eee8f5}
 .maya-benefit-heading{margin:9px 0 3px;color:#d9c9e8;font-size:10px;font-weight:900;text-align:left}
 .maya-sub-pro .maya-benefit-heading{color:#f4ce70}
 .maya-pro-example{margin-top:10px;padding:10px 6px;border:1px solid #d6b15c66;border-radius:15px;background:linear-gradient(145deg,#2a2030,#191323);text-align:center;overflow:hidden}
 .maya-pro-photo-wrap{position:relative;width:46px;height:46px;margin:0 auto 5px}
 .maya-pro-example img{width:46px;height:46px;border-radius:50%;object-fit:cover;border:2px solid #e4c26d}
 .maya-pro-name{display:flex;justify-content:center;align-items:center;gap:4px;flex-wrap:nowrap;white-space:nowrap;font-size:12px;font-weight:900;line-height:1.2}
 .maya-blue-tick{display:inline-grid;place-items:center;width:15px;height:15px;border-radius:50%;background:#238cff;color:white;font:900 10px Arial;flex:0 0 15px}
 .maya-vip-mini{position:absolute;right:-3px;bottom:-3px;display:flex;width:16px;height:16px;box-sizing:border-box;flex-direction:column;align-items:center;justify-content:center;gap:0;padding:0;border:1px solid #e4c26d;border-radius:50%;background:#211728;color:#f4d477;font:900 5px/.8 Arial;text-shadow:0 1px 2px #000}
 .maya-vip-mini .maya-vip-crown{font-size:6px;line-height:5px}.maya-vip-mini small{font-size:3.2px;line-height:3px;letter-spacing:0}
 .maya-pro-example .maya-season{font-size:9px;color:#c9b7df;margin:5px 0}
 .maya-pro-example .maya-points{font-size:11px;font-weight:900;color:#f5cd62;white-space:nowrap}
 @media(max-width:520px){.maya-sub-columns{grid-template-columns:1fr;gap:9px}.maya-sub-paid-columns{grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}.maya-sub-column{padding:7px}.maya-sub-column h3{font-size:14px}.maya-sub-plan{padding:8px 7px;gap:4px}.maya-sub-plan strong{font-size:19px}.maya-benefit-list{font-size:9px;line-height:1.45;padding-left:12px}.maya-benefit-heading{font-size:9px}.maya-sub-language{gap:5px}.maya-sub-language button{min-width:0;padding:8px 11px;font-size:11px}}
 `;host.appendChild(style);
 const normal=plans.filter(p=>p.tier!=="pro"),pro=plans.filter(p=>p.tier==="pro");
 const columns=document.createElement("div");columns.className="maya-sub-columns";
 const benefitCopy={
 bn:{
  free:["প্রতিদিন ৫টি Character Chat","প্রতিদিন ৩টি Game","প্রতিদিন ২টি Quiz উত্তর","প্রোফাইল, স্টোরি, স্ট্যাটাস ও কমিউনিটি দেখা যাবে","বন্ধু অনুরোধ পাঠানো যাবে","Live Chat-এ মেসেজ পাঠানো যাবে না","ভয়েস, ভিডিও ও অন্যান্য কল ব্যবহার করা যাবে না","দৈনিক সীমা ভারতীয় সময় রাত ১২টায় রিসেট হবে"],
  normal:["প্রতিদিন ৫০টি Character Chat (সব চরিত্র মিলিয়ে)","প্রতিদিন ৩০টি Game (সব গেম মিলিয়ে)","প্রতিদিন ৩০টি Quiz উত্তর","Live Chat-এ মেসেজ আদান-প্রদান","ভয়েস, ভিডিও ও অন্যান্য কল","স্টোরি, স্ট্যাটাস, বন্ধু, প্রোফাইল ও কমিউনিটির সুবিধা","দৈনিক সীমা ভারতীয় সময় রাত ১২টায় রিসেট হবে"],
  pro:["সব Character Chat Unlimited","সব Game Unlimited","সব Quiz উত্তর Unlimited","Live Chat-এ মেসেজ আদান-প্রদান Unlimited","ভয়েস, ভিডিও ও অন্যান্য কল Unlimited","স্টোরি, স্ট্যাটাস, বন্ধু, প্রোফাইল ও কমিউনিটির সব সুবিধা","নামের পাশে নীল যাচাইকরণ চিহ্ন","প্রোফাইল ছবিতে VIP ব্যাজ (♛ VIP)","Pro সক্রিয় থাকা মাসে অর্জিত পয়েন্ট স্থায়ীভাবে সোনালি রঙে থাকবে"],
  freeTitle:"Free",normalTitle:"Normal",benefitsTitle:"এই প্ল্যানে যা যা পাবেন",season:"🏅 সিজন এলিট · র‍্যাঙ্ক #০৮",points:"✦ ১,২৫০ গোল্ডেন পয়েন্ট"
 },
 hi:{
  free:["रोज़ ५ Character Chat","रोज़ ३ Game","रोज़ २ Quiz जवाब","प्रोफ़ाइल, स्टोरी, स्टेटस और कम्युनिटी देख सकते हैं","दोस्ती का अनुरोध भेज सकते हैं","Live Chat में संदेश नहीं भेज सकते","वॉइस, वीडियो और अन्य कॉल इस्तेमाल नहीं कर सकते","दैनिक सीमा भारतीय समय रात १२ बजे रीसेट होगी"],
  normal:["रोज़ ५० Character Chat (सभी किरदार मिलाकर)","रोज़ ३० Game (सभी गेम मिलाकर)","रोज़ ३० Quiz जवाब","Live Chat में संदेश भेजना और पाना","वॉइस, वीडियो और अन्य कॉल","स्टोरी, स्टेटस, दोस्त, प्रोफ़ाइल और कम्युनिटी सुविधाएँ","दैनिक सीमा भारतीय समय रात १२ बजे रीसेट होगी"],
  pro:["सभी Character Chat Unlimited","सभी Game Unlimited","सभी Quiz जवाब Unlimited","Live Chat में संदेश भेजना और पाना Unlimited","वॉइस, वीडियो और अन्य कॉल Unlimited","स्टोरी, स्टेटस, दोस्त, प्रोफ़ाइल और कम्युनिटी की सभी सुविधाएँ","नाम के साथ नीला सत्यापन चिह्न","प्रोफ़ाइल फोटो पर VIP बैज (♛ VIP)","Pro सक्रिय रहने वाले महीने में कमाए गए पॉइंट हमेशा सुनहरे रंग में रहेंगे"],
  freeTitle:"Free",normalTitle:"Normal",benefitsTitle:"इस प्लान में मिलने वाली सुविधाएँ",season:"🏅 सीज़न एलिट · रैंक #०८",points:"✦ १,२५० गोल्डन पॉइंट"
 },
 en:{
  free:["5 Character Chat messages per day","3 Games per day","2 Quiz answers per day","Browse profiles, Stories, Status and Community","Send friend requests","Live Chat messaging is not available","Voice, video and other calls are not available","Daily limits reset at 12:00 AM India time"],
  normal:["50 Character Chat messages per day (all characters combined)","30 Games per day (all games combined)","30 Quiz answers per day","Live Chat messaging","Voice, video and other calls","Stories, status, Friend, Profile and Community features","Daily limits reset at 12:00 AM India time"],
  pro:["Unlimited Character Chat","Unlimited Games","Unlimited Quiz answers","Unlimited Live Chat messaging","Unlimited voice, video and other calls","All Stories, Status, Friend, Profile and Community features","Blue verification tick beside your name","VIP badge on your profile photo (♛ VIP)","Points earned during active Pro months stay gold permanently"],
  freeTitle:"Free",normalTitle:"Normal",benefitsTitle:"What this plan includes",season:"🏅 Season Elite · Rank #08",points:"✦ 1,250 GOLDEN POINTS"
 }
 }[LANG()];
 const makeBenefits=(items)=>{
  const ul=document.createElement("ul");ul.className="maya-benefit-list";
  items.forEach(t=>{const li=document.createElement("li");li.textContent=t;ul.appendChild(li);});
  return ul;
 };
 const makeColumn=(title,items,isPro)=>{
  const col=document.createElement("section");col.className="maya-sub-column"+(isPro?" maya-sub-pro":" maya-sub-normal");
  const h=document.createElement("h3");h.textContent=title;col.appendChild(h);
  items.forEach(p=>{
   const b=document.createElement("button");b.type="button";b.className="maya-sub-plan";
   const label=document.createElement("span");label.textContent=planName(p);
   const price=document.createElement("strong");price.textContent="₹"+p.amount;
   const meta=document.createElement("small");meta.textContent=numberText(p.days)+" "+T("days");
   const bh=document.createElement("div");bh.className="maya-benefit-heading";bh.textContent=benefitCopy.benefitsTitle;
   b.append(label,price,meta,bh,makeBenefits(isPro?benefitCopy.pro:benefitCopy.normal));
   b.onclick=()=>selectPlan(p);col.appendChild(b);
  });
  if(isPro){
   const demo=document.createElement("div");demo.className="maya-pro-example";
   const photoWrap=document.createElement("div");photoWrap.className="maya-pro-photo-wrap";
   const photo=document.createElement("img");photo.src="https://d2ol7oe51mr4n9.cloudfront.net/user_3OFggsSo3w4IeJQSLNP0sDoY8a5/32f91ac0-7c77-4a98-9ac6-c7d571f96b5f.png";photo.alt="Profile photo example";
   const vip=document.createElement("span");vip.className="maya-vip-mini";vip.innerHTML='<span class="maya-vip-crown">♛</span>VIP<small>MAYA</small>';
   photoWrap.append(photo,vip);
   const name=document.createElement("div");name.className="maya-pro-name";name.append(document.createTextNode("Imran"));
   const tick=document.createElement("span");tick.className="maya-blue-tick";tick.textContent="✓";name.appendChild(tick);
   const season=document.createElement("div");season.className="maya-season";season.textContent=benefitCopy.season;
   const points=document.createElement("div");points.className="maya-points";points.textContent=benefitCopy.points;
   demo.append(photoWrap,name,season,points);col.appendChild(demo);
  }
  return col;
 };
 const freeCol=document.createElement("section");freeCol.className="maya-sub-column maya-sub-free";
  const freeTitle=document.createElement("h3");freeTitle.textContent=benefitCopy.freeTitle;freeCol.appendChild(freeTitle);
  const freeCard=document.createElement("div");freeCard.className="maya-sub-free-card";
  const freeLabel=document.createElement("strong");freeLabel.textContent=benefitCopy.benefitsTitle;freeCard.append(freeLabel,makeBenefits(benefitCopy.free));freeCol.appendChild(freeCard);
  const paidColumns=document.createElement("div");paidColumns.className="maya-sub-paid-columns";paidColumns.append(makeColumn(benefitCopy.normalTitle,normal,false),makeColumn("MAYA PRO",pro,true));columns.append(freeCol,paidColumns);host.appendChild(columns);
}
async function selectPlan(p){
 selectedPlanId=p.id;
 $("#mayaSubPlans").classList.add("hidden");$("#mayaSubPayment").classList.remove("hidden");
 $("#mayaSubSelected").textContent=planName(p);
 $("#mayaSubAmountLabel").textContent=T("payExact");
 $("#mayaSubAmountValue").textContent="₹"+Number(p.amount).toLocaleString("en-IN");
 $("#mayaSubMessage").textContent="";selectedFile=null;["#mayaSubCamera","#mayaSubGallery","#mayaSubFiles"].forEach(s=>{const el=$(s);el.value="";el.disabled=false;});$("#mayaSubPreview").classList.add("hidden");$("#mayaSubProgress").classList.add("hidden");$("#mayaSubPickerActions").classList.remove("hidden");$("#mayaSubBack").classList.remove("hidden");const ok=$("#mayaSubConfirmUpload");ok.textContent=T("confirmUpload");ok.onclick=()=>submit(selectedFile);ok.disabled=false;
 try{const uid=localStorage.getItem("maya_uid")||"";const r=await fetch("/api/subscription/session/"+encodeURIComponent(uid),{method:"POST",credentials:"same-origin",headers:authHeaders()});if(!r.ok)throw new Error("Please log in again");}
 catch(e){$("#mayaSubMessage").textContent=localError(e.message);}
}
async function open(){
 const uid=localStorage.getItem("maya_uid")||"";if(!uid){alert(T("pleaseLogin"));return;}
 ensureModal();applyPaymentLanguage();$("#mayaSubscriptionModal").classList.remove("hidden");
 $("#mayaSubPlans").classList.remove("hidden");$("#mayaSubPayment").classList.add("hidden");
 try{await fetch("/api/subscription/session/"+encodeURIComponent(uid),{method:"POST",credentials:"same-origin",headers:authHeaders()});await loadPlans();}
 catch(e){$("#mayaSubPlans").textContent=localError(e.message)||T("wait");}
}
async function loadTesseract(){
 if(window.Tesseract)return;
 const sources=["https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js","https://unpkg.com/tesseract.js@5/dist/tesseract.min.js"];
 let lastError;
 for(const src of sources){
  try{await new Promise((resolve,reject)=>{const s=document.createElement("script");const timer=setTimeout(()=>{s.remove();reject(new Error("OCR CDN timeout"))},18000);s.src=src;s.onload=()=>{clearTimeout(timer);resolve()};s.onerror=()=>{clearTimeout(timer);s.remove();reject(new Error("OCR CDN unavailable"))};document.head.appendChild(s)});if(window.Tesseract)return;}
  catch(e){lastError=e}
 }
 throw lastError||new Error(T("ocrFailed"));
}
function makeOcrCanvases(file){
 return new Promise((resolve,reject)=>{
  const load=async()=>{
   let source=null,ownedUrl="";
   try{
    if(window.createImageBitmap) source=await createImageBitmap(file);
    else {
     const img=new Image();ownedUrl=URL.createObjectURL(file);
     await new Promise((ok,no)=>{img.onload=ok;img.onerror=no;img.src=ownedUrl;});
     source=img;
    }
    const width=source.width||source.naturalWidth,height=source.height||source.naturalHeight;
    if(!width||!height)throw new Error("Image dimensions unavailable");
    const scale=Math.min(1.8,Math.max(0.5,1800/Math.max(width,height)));
    const canvas=document.createElement("canvas");canvas.width=Math.round(width*scale);canvas.height=Math.round(height*scale);
    const ctx=canvas.getContext("2d",{willReadFrequently:true});ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.drawImage(source,0,0,canvas.width,canvas.height);
    const pixels=ctx.getImageData(0,0,canvas.width,canvas.height),data=pixels.data;
    const histogram=new Uint32Array(256);let count=0;
    for(let i=0;i<data.length;i+=4){const gray=Math.round(.299*data[i]+.587*data[i+1]+.114*data[i+2]);histogram[gray]++;count++;}
    let low=0,high=255,seen=0;
    for(let i=0;i<256;i++){seen+=histogram[i];if(seen>=count*.02){low=i;break;}}
    seen=0;for(let i=255;i>=0;i--){seen+=histogram[i];if(seen>=count*.02){high=i;break;}}
    const range=Math.max(80,high-low);
    const threshold=new Uint8ClampedArray(data.length);
    for(let i=0;i<data.length;i+=4){
     const gray=Math.round(.299*data[i]+.587*data[i+1]+.114*data[i+2]);
     const adjusted=Math.max(0,Math.min(255,((gray-low)*255/range-128)*1.35+128));
     data[i]=data[i+1]=data[i+2]=adjusted;data[i+3]=255;
     const bw=adjusted>170?255:adjusted<105?0:adjusted>137?255:0;
     threshold[i]=threshold[i+1]=threshold[i+2]=bw;threshold[i+3]=255;
    }
    ctx.putImageData(pixels,0,0);
    const clean=document.createElement("canvas");clean.width=canvas.width;clean.height=canvas.height;
    clean.getContext("2d").putImageData(new ImageData(threshold,canvas.width,canvas.height),0,0);
    if(source.close)source.close();if(ownedUrl)URL.revokeObjectURL(ownedUrl);
    resolve([file,canvas,clean]);
   }catch(e){if(source&&source.close)source.close();if(ownedUrl)URL.revokeObjectURL(ownedUrl);reject(e);}
  };
  load().catch(reject);
 });
}
function amountFromOcrResult(result,canvas){
 const words=(result?.data?.words||[]).filter(w=>String(w.text||"").trim()&&w.bbox);
 if(!words.length)return null;
 const ctx=canvas.getContext("2d",{willReadFrequently:true});
 const candidates=[];
 const numeric=/^([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]{1,2}))?$/;
 const currency=/₹|rs\.?|inr|rupees?/i;
 const labels=/amount|paid|total/i;
 const boxCenter=w=>(w.bbox.x0+w.bbox.x1)/2;
 for(let i=0;i<words.length;i++){
  const w=words[i],raw=String(w.text||"").trim(),clean=raw.replace(/[₹,]/g,"").replace(/^(?:rs\.?|inr)/i,"").replace(/(?:rs\.?|inr)$/i,"");
  const m=clean.match(numeric);if(!m)continue;
  const value=Number(clean.replace(/,/g,""));if(!Number.isFinite(value)||value<=0||value>10000000)continue;
  const cy=(w.bbox.y0+w.bbox.y1)/2,h=Math.max(1,w.bbox.y1-w.bbox.y0);
  let hasCurrency=currency.test(raw),hasLabel=false,nearCurrency=false;
  for(let k=0;k<words.length;k++){
   if(k===i)continue;
   const other=words[k],oy=(other.bbox.y0+other.bbox.y1)/2;
   if(Math.abs(oy-cy)>Math.max(h,other.bbox.y1-other.bbox.y0)*.8)continue;
   const ot=String(other.text||"").trim();
   if(labels.test(ot)&&Math.abs(boxCenter(other)-boxCenter(w))<h*12)hasLabel=true;
   if(currency.test(ot)&&Math.abs(boxCenter(other)-boxCenter(w))<h*2.5)nearCurrency=true;
  }
  hasCurrency=hasCurrency||nearCurrency;
  if(!hasCurrency&&!hasLabel)continue;
  const x0=Math.max(0,Math.floor(w.bbox.x0)),y0=Math.max(0,Math.floor(w.bbox.y0));
  const x1=Math.min(canvas.width,Math.ceil(w.bbox.x1)),y1=Math.min(canvas.height,Math.ceil(w.bbox.y1));
  let dark=0,total=0;
  if(x1>x0&&y1>y0){
   const data=ctx.getImageData(x0,y0,x1-x0,y1-y0).data;
   for(let p=0;p<data.length;p+=4){if((data[p]+data[p+1]+data[p+2])/3<145)dark++;total++;}
  }
  const density=total?dark/total:0,confidence=Math.max(0,Number(w.confidence)||0);
  const score=(hasCurrency?10000:0)+(hasLabel?2500:0)+h*18+density*2200+confidence*2;
  candidates.push({value,score,raw});
 }
 candidates.sort((a,b)=>b.score-a.score);
 return candidates[0]||null;
}
function extractReceiptFields(rawText){
 const text=String(rawText||"").replace(/\r/g,"\n");
 const provider=/phone\s*pe/i.test(text)?"PhonePe":/(google\s*pay|g\s*pay|gpay)/i.test(text)?"Google Pay":"";
 const lines=text.split(/\n+/).map(x=>x.trim()).filter(Boolean);
 let name="";
 const patterns=[/(?:paid\s+to|sent\s+to|received\s+from|paid\s+by|from|to)\s*[:：-]?\s*(.{2,70})/i,/(?:contact|recipient|beneficiary)\s*[:：-]?\s*(.{2,70})/i];
 for(const line of lines){for(const pattern of patterns){const m=line.match(pattern);if(m){const value=m[1].replace(/\b(upi|\w+@\w+)\b.*$/i,"").replace(/[|•·].*$/,"").trim();if(/[a-zA-Z]{2,}/.test(value)&&!/(success|successful|transaction|details|payment|history)/i.test(value)){name=value;break;}}}if(name)break;}
 const timeMatch=text.match(/\b(?:[01]?\d|2[0-3]):[0-5]\d\s*(?:AM|PM)?\b|\b(?:0?[1-9]|[12]\d|3[01])[\/-](?:0?[1-9]|1[0-2])[\/-](?:20)?\d{2}\b/i);
 return {provider,name,time:timeMatch?timeMatch[0].trim():""};
}
let mayaOcrWorkerPromise=null;
async function getFastOcrWorker(){
 if(mayaOcrWorkerPromise)return mayaOcrWorkerPromise;
 mayaOcrWorkerPromise=(async()=>{
  await loadTesseract();
  const hosts=["https://cdn.jsdelivr.net/npm","https://unpkg.com"];
  let lastError;
  for(const host of hosts){
   try{
    const worker=await Tesseract.createWorker("eng",1,{
     workerPath:host+"/tesseract.js@5/dist/worker.min.js",
     corePath:host+"/tesseract.js-core@5",
     langPath:"https://tessdata.projectnaptha.com/4.0.0"
    });
    await worker.setParameters({tessedit_pageseg_mode:"6",preserve_interword_spaces:"1"});
    return worker;
   }catch(e){lastError=e}
  }
  throw lastError||new Error(T("ocrFailed"));
 })().catch(e=>{mayaOcrWorkerPromise=null;throw e});
 return mayaOcrWorkerPromise;
}
async function ocr(file){
 let lastError;
 try{
  const worker=await getFastOcrWorker();
  // Reset page segmentation for every receipt; a previous recovery pass may have left PSM 11 active.
  await worker.setParameters({tessedit_pageseg_mode:"6",preserve_interword_spaces:"1"});
  const images=await makeOcrCanvases(file);
  const canvases=images.filter(x=>x instanceof HTMLCanvasElement);
  if(!canvases.length)throw new Error("Image preprocessing failed");
  const recognized=[],candidates=[];
  // Fast path: one OCR pass on a bounded-resolution enhanced image; the core directory lets Tesseract select SIMD WASM where supported.
  const first=await worker.recognize(canvases[0]);
  if(first?.data?.text)recognized.push(first.data.text);
  const firstAmount=amountFromOcrResult(first,canvases[0]);
  if(firstAmount)candidates.push(firstAmount);
  let fields=extractReceiptFields(recognized.join("\n"));
  // Only run slower recovery passes when the first read missed the required
  // merchant text or exact amount. Keep the worker alive for the next upload.
  if(!candidates.length||!recognized.join("\n").includes("MAYABANDHAN")){
   for(let i=1;i<canvases.length;i++){
    for(const psm of ["6","11"]){
     await worker.setParameters({tessedit_pageseg_mode:psm,preserve_interword_spaces:"1"});
     const result=await worker.recognize(canvases[i]);
     if(result?.data?.text)recognized.push(result.data.text);
     const candidate=amountFromOcrResult(result,canvases[i]);
     if(candidate)candidates.push(candidate);
     const allText=recognized.join("\n");
     if(candidates.length&&allText.includes("MAYABANDHAN"))break;
    }
    if(candidates.length&&recognized.join("\n").includes("MAYABANDHAN"))break;
   }
  }
  candidates.sort((a,b)=>b.score-a.score);
  if(!candidates.length)throw new Error("Payment amount could not be identified");
  fields=extractReceiptFields(recognized.join("\n"));
  return "PAYMENT_PROVIDER="+fields.provider+"\nPAYMENT_NAME="+fields.name+"\nPAYMENT_TIME="+fields.time+"\nAMOUNT=₹"+String(candidates[0].value)+"\n"+recognized.join("\n").slice(0,10000);
 }catch(e){lastError=e}
 throw new Error(T("ocrFailed"));
}
function progress(p,label){
 const value=Math.max(0,Math.min(100,Math.round(Number(p)||0)));
 $("#mayaSubProgress").classList.remove("hidden");
 $("#mayaSubProgress").classList.add("maya-sub-processing");
 $("#mayaSubProgressText").textContent=label+" · "+numberText(value)+"%";
 $("#mayaSubProgressBar").style.width=value+"%";
}
async function submit(file){
 if(busy||!file)return;
 busy=true;
 const uid=localStorage.getItem("maya_uid")||"";
 const confirm=$("#mayaSubConfirmUpload"),pickers=["#mayaSubCamera","#mayaSubGallery","#mayaSubFiles"].map(s=>$(s));
 const back=$("#mayaSubBack");
 const modal=$("#mayaSubscriptionModal");
 let processingState=false;
 const holdBack=()=>{
  if(!busy)return;
  try{history.pushState({mayaSubscriptionProcessing:true},"",location.href)}catch(e){}
 };
 try{
  if(!uid)throw new Error(T("pleaseLogin"));
  if((file.type&&!file.type.startsWith("image/"))||(!file.type&&!/\.(jpe?g|png|webp|gif|bmp)$/i.test(file.name||"")))throw new Error(T("uploadFailed"));
  if(file.size>8*1024*1024)throw new Error(T("fileTooLarge"));
  confirm.disabled=true;pickers.forEach(p=>p.disabled=true);
  $("#mayaSubPickerActions").classList.add("hidden");
  back.classList.add("hidden");
  $("#mayaSubMessage").textContent="";
  let currentProgress=0;
  progress(0,T("processing"));
  processingState=true;
  const progressTimer=setInterval(()=>{
   if(currentProgress<95){
    currentProgress=Math.min(95,currentProgress+(currentProgress<60?2:1));
    progress(currentProgress,T("processing"));
   }
  },650);
  try{history.pushState({mayaSubscriptionProcessing:true},"",location.href)}catch(e){}
  const form=new FormData();
  form.append("screenshot",file,file.name||"payment-screenshot.jpg");
  form.append("plan_id",selectedPlanId);
  const response=await new Promise((resolve,reject)=>{
   const xhr=new XMLHttpRequest();
   xhr.open("POST","/api/subscription/process-receipt/"+encodeURIComponent(uid));
   xhr.withCredentials=true;
   xhr.timeout=180000;
   const remember=localStorage.getItem("maya_remember_token");
   if(remember)xhr.setRequestHeader("X-Maya-Remember",remember);
   xhr.upload.onprogress=event=>{
    if(event.lengthComputable){
     currentProgress=Math.max(currentProgress,Math.min(35,Math.round(event.loaded/event.total*35)));
     progress(currentProgress,T("uploading"));
    }
   };
   xhr.onload=()=>{
    clearInterval(progressTimer);
    let data={};try{data=JSON.parse(xhr.responseText)}catch(e){}
    if(xhr.status>=200&&xhr.status<300)resolve(data);
    else reject(new Error(localError(data.detail||T("paymentFailed"))));
   };
   xhr.onerror=()=>{clearInterval(progressTimer);reject(new Error(T("uploadFailed")))};
   xhr.onabort=()=>{clearInterval(progressTimer);reject(new Error(T("uploadFailed")))};
   xhr.ontimeout=()=>{clearInterval(progressTimer);reject(new Error(T("uploadFailed")))};
   xhr.send(form);
  });
  progress(100,T("done"));
  if(response.expires_at)setSubscriptionCountdown(response.expires_at);
  else await refreshSubscriptionCountdown();
  window.mayaRefreshNotifications?.();
  $("#mayaSubMessage").textContent=T("congrats");
  $("#mayaSubPreviewTitle").textContent=T("congrats");
  $("#mayaSubProgress").classList.remove("maya-sub-processing");
  $("#mayaSubPickerActions").classList.add("hidden");
  back.classList.add("hidden");
  confirm.textContent=T("closeSuccess");confirm.disabled=false;
  confirm.onclick=()=>modal.classList.add("hidden");
  setTimeout(()=>{window.location.assign("/")},2000);
 }catch(e){
  $("#mayaSubProgress").classList.add("hidden");
  $("#mayaSubProgress").classList.remove("maya-sub-processing");
  $("#mayaSubMessage").textContent=T("retry");
  $("#mayaSubPickerActions").classList.remove("hidden");
  back.classList.remove("hidden");
  confirm.disabled=false;pickers.forEach(p=>p.disabled=false);
  confirm.textContent=T("confirmUpload");confirm.onclick=()=>submit(selectedFile);
 }finally{
  busy=false;
 }
}
window.addEventListener("popstate",()=>{if(busy)holdBack()});
window.addEventListener("beforeunload",e=>{if(busy){e.preventDefault();e.returnValue=""}});
function previewSelectedFile(file){
 selectedFile=file||null;
 const preview=$("#mayaSubPreview"),img=$("#mayaSubPreviewImage"),name=$("#mayaSubFileName"),confirm=$("#mayaSubConfirmUpload");
 if(!file){preview.classList.add("hidden");return}
 $("#mayaSubMessage").textContent="";$("#mayaSubProgress").classList.add("hidden");$("#mayaSubProgressBar").style.width="0%";
 confirm.disabled=false;confirm.textContent=T("confirmUpload");confirm.onclick=()=>submit(selectedFile);
 if((file.type&&!file.type.startsWith("image/"))||(!file.type&&!/\.(jpe?g|png|webp|gif|bmp)$/i.test(file.name||""))){$("#mayaSubMessage").textContent=T("uploadFailed");preview.classList.add("hidden");return}
 if(file.size>8*1024*1024){$("#mayaSubMessage").textContent=T("fileTooLarge");preview.classList.add("hidden");return}
 if(img.dataset.objectUrl)URL.revokeObjectURL(img.dataset.objectUrl);
 const url=URL.createObjectURL(file);img.src=url;img.dataset.objectUrl=url;name.textContent=file.name+" · "+numberText((file.size/1024/1024).toFixed(2))+" MB";preview.classList.remove("hidden");
}
document.addEventListener("change",e=>{if(["mayaSubCamera","mayaSubGallery","mayaSubFiles"].includes(e.target?.id)){const file=e.target.files?.[0];if(file){["#mayaSubCamera","#mayaSubGallery","#mayaSubFiles"].forEach(s=>{const el=$(s);if(el!==e.target)el.value="";});previewSelectedFile(file);}}});
window.mayaRequireActiveSubscription=async function(){
 const uid=localStorage.getItem("maya_uid")||"";
 if(!uid)return false;
 try{
  const response=await fetch("/api/subscription/me/"+encodeURIComponent(uid),{credentials:"same-origin",headers:authHeaders()});
  const data=await response.json();
  if(response.ok&&data.active===true)return true;
 }catch(e){}
 await open();
 return false;
};
window.mayaRequireChatAllowance=async function(){
 const uid=localStorage.getItem("maya_uid")||"";
 if(!uid)return false;
 try{
  const response=await fetch("/api/chat/usage/"+encodeURIComponent(uid),{credentials:"same-origin",headers:authHeaders(),cache:"no-store"});
  const data=await response.json();
  if(response.ok&&data.allowed===true)return true;
  await open();
  return false;
 }catch(e){
  // Fail closed: without a confirmed allowance, do not render or send the message.
  if(typeof window.toast==='function')window.toast(T("retry"));
  return false;
 }
};
window.openMayaSubscription=open;
window.addEventListener("maya-language-changed",()=>{
 if(!$("#mayaSubscriptionModal"))return;
 applyPaymentLanguage();
 if(selectedPlanId){const selected=plans.find(p=>p.id===selectedPlanId);if(selected&&$("#mayaSubSelected"))$("#mayaSubSelected").textContent=planName(selected);}
 loadPlans().catch(e=>{const host=$("#mayaSubPlans");if(host)host.textContent=localError(e.message)||T("plansFailed");});
 refreshSubscriptionCountdown();
});
const nativeFetch=window.fetch.bind(window);
window.fetch=async(...args)=>{const response=await nativeFetch(...args);if(response.status===402){setTimeout(()=>open().catch(()=>{}),0)}return response};
function setSubscriptionCountdown(expiresAt){
 const button=$("#userUpdatePlan");if(!button)return;
 const seconds=Math.max(0,Number(expiresAt)-Date.now()/1000);
 const days=Math.ceil(seconds/86400);
 if(days>0){
  const locale=LANG()==="bn"?"bn-IN":LANG()==="hi"?"hi-IN":"en-IN";
  button.textContent=new Intl.NumberFormat(locale).format(days)+" "+T("remaining");
  button.dataset.subscriptionActive="1";button.disabled=true;button.onclick=null;
 }else{
  button.textContent=T("update");button.dataset.subscriptionActive="0";button.disabled=false;button.onclick=open;
 }
}
async function refreshSubscriptionCountdown(){
 const button=$("#userUpdatePlan");if(!button)return;
 const uid=localStorage.getItem("maya_uid")||"";
 if(!uid){setSubscriptionCountdown(0);return}
 try{
  const response=await fetch("/api/subscription/me/"+encodeURIComponent(uid),{credentials:"same-origin",headers:authHeaders(),cache:"no-store"});
  const data=await response.json();
  setSubscriptionCountdown(response.ok&&data.active&&data.subscription?data.subscription.expires_at:0);
 }catch(e){if(button.dataset.subscriptionActive!=="1")setSubscriptionCountdown(0)}
}
window.mayaRefreshSubscriptionCountdown=refreshSubscriptionCountdown;
window.addEventListener("maya:open-subscription",open);
document.addEventListener("DOMContentLoaded",()=>{
 ensureModal();
 const add=$("#userAddStatus");
 if(add&&!$("#userUpdatePlan")){const b=document.createElement("button");b.id="userUpdatePlan";b.type="button";b.className="user-add-status maya-update-plan";b.textContent=T("update");b.onclick=open;add.parentElement?.appendChild(b)}
 refreshSubscriptionCountdown();
 setInterval(refreshSubscriptionCountdown,60000);
 document.addEventListener("visibilitychange",()=>{if(!document.hidden)refreshSubscriptionCountdown()});
});
})();
