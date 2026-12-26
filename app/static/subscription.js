(()=>{
const QR_DATA=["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"];
const $=s=>document.querySelector(s);
let plans=[], busy=false;
const names=["MAYABANDHAN","IMRAN SHOP","IMRAN SEKH"];
function authHeaders(){const h={};const token=localStorage.getItem("maya_remember_token");if(token)h["X-Maya-Remember"]=token;return h;}
function ensureModal(){
 if($("#mayaSubscriptionModal")) return;
 const box=document.createElement("div");box.id="mayaSubscriptionModal";box.className="maya-sub-modal hidden";box.innerHTML=`
 <section class="maya-sub-panel" role="dialog" aria-modal="true" aria-labelledby="mayaSubTitle">
  <button class="maya-sub-close" id="mayaSubClose" aria-label="Close">×</button>
  <header><small>MAYABANDHAN</small><h2 id="mayaSubTitle">Choose your plan</h2></header>
  <div id="mayaSubPlans" class="maya-sub-plans"><p>Please wait…</p></div>
  <section id="mayaSubPayment" class="maya-sub-payment hidden">
   <h3 id="mayaSubSelected"></h3>
   <p>QR Code স্ক্যান করে যেকোনো UPI অ্যাপ থেকে পেমেন্ট করুন। তারপর Payment Screenshot আপলোড করুন। Screenshot-এ প্রাপকের নাম, Amount, SUCCESS Status এবং UTR Number স্পষ্ট থাকতে হবে।</p>
   <div class="maya-sub-qr-slider" id="mayaSubQrSlider" aria-label="Payment QR codes">
    <button type="button" class="maya-sub-qr-arrow" id="mayaSubQrPrev" aria-label="Previous QR">‹</button>
    <figure class="maya-sub-qr-card"><img id="mayaSubQrImage" alt="Payment QR code"><figcaption id="mayaSubQrCaption">Payment QR 1 of 3</figcaption><a id="mayaSubQrDownload" download="MAYABANDHAN-Payment-QR-1.png">Download QR</a></figure>
    <button type="button" class="maya-sub-qr-arrow" id="mayaSubQrNext" aria-label="Next QR">›</button>
   </div>
   <div class="maya-sub-qr-dots" id="mayaSubQrDots" aria-label="Select QR code"><button type="button" aria-label="QR 1"></button><button type="button" aria-label="QR 2"></button><button type="button" aria-label="QR 3"></button></div>
   <p class="maya-sub-qr-hint">QR বদলাতে ডানে বা বামে স্লাইপ করুন</p>
   <label class="maya-sub-upload">ফাইল / গ্যালারি থেকে Payment Screenshot নির্বাচন করুন<input id="mayaSubFile" type="file" accept="image/*"></label>
   <div id="mayaSubProgress" class="maya-sub-progress hidden"><span id="mayaSubProgressText">Please wait…</span><div><i id="mayaSubProgressBar"></i></div></div>
   <p id="mayaSubMessage" role="status"></p>
   <button id="mayaSubBack" type="button" class="maya-sub-secondary">Back</button>
  </section>
 </section>`;
 document.body.appendChild(box);
 let qrIndex=0;
 const showQr=(index)=>{qrIndex=(index+QR_DATA.length)%QR_DATA.length;const src="data:image/png;base64,"+QR_DATA[qrIndex];$("#mayaSubQrImage").src=src;$("#mayaSubQrCaption").textContent="Payment QR "+(qrIndex+1)+" of "+QR_DATA.length;$("#mayaSubQrDownload").href=src;$("#mayaSubQrDownload").download="MAYABANDHAN-Payment-QR-"+(qrIndex+1)+".png";$("#mayaSubQrDots").querySelectorAll("button").forEach((b,i)=>{b.classList.toggle("active",i===qrIndex);b.setAttribute("aria-current",i===qrIndex?"true":"false")})};
 $("#mayaSubQrPrev").onclick=()=>showQr(qrIndex-1);$("#mayaSubQrNext").onclick=()=>showQr(qrIndex+1);
 $("#mayaSubQrDots").querySelectorAll("button").forEach((b,i)=>b.onclick=()=>showQr(i));
 const slider=$("#mayaSubQrSlider");let touchX=null;
 slider.addEventListener("touchstart",e=>{touchX=e.changedTouches[0].clientX},{passive:true});
 slider.addEventListener("touchend",e=>{if(touchX===null)return;const dx=e.changedTouches[0].clientX-touchX;if(Math.abs(dx)>35)showQr(qrIndex+(dx<0?1:-1));touchX=null},{passive:true});
 showQr(0);
 $("#mayaSubClose").onclick=()=>box.classList.add("hidden");
 $("#mayaSubBack").onclick=()=>{$("#mayaSubPayment").classList.add("hidden");$("#mayaSubPlans").classList.remove("hidden");};
 box.addEventListener("click",e=>{if(e.target===box)box.classList.add("hidden")});
}
async function loadPlans(){
 const r=await fetch("/api/subscription/plans",{credentials:"same-origin",cache:"no-store"});if(!r.ok)throw new Error("Plans could not be loaded");
 const d=await r.json();plans=d.plans||[];
 const host=$("#mayaSubPlans");host.replaceChildren();
 plans.forEach(p=>{
  const b=document.createElement("button");b.type="button";b.className="maya-sub-plan";
  b.innerHTML='<span></span><strong></strong><small></small>';
  b.querySelector("span").textContent=p.label;b.querySelector("strong").textContent="₹"+p.amount;
  const months=p.id==="yearly"?12:p.days/30;const saving=Math.max(0,Math.round((99*months-p.amount)/(99*months)*100));b.querySelector("small").textContent=p.days+" days"+(saving?" · Save "+saving+"%":"");
  b.onclick=()=>selectPlan(p);host.appendChild(b);
 });
}
async function selectPlan(p){
 $("#mayaSubPlans").classList.add("hidden");$("#mayaSubPayment").classList.remove("hidden");
 $("#mayaSubSelected").textContent=p.label+" — ₹"+p.amount;
 $("#mayaSubMessage").textContent="";$("#mayaSubFile").value="";
 try{const uid=localStorage.getItem("maya_uid")||"";const r=await fetch("/api/subscription/session/"+encodeURIComponent(uid),{method:"POST",credentials:"same-origin",headers:authHeaders()});if(!r.ok)throw new Error("Please log in again");}
 catch(e){$("#mayaSubMessage").textContent=e.message;}
}
async function open(){
 const uid=localStorage.getItem("maya_uid")||"";if(!uid){alert("Please log in first");return;}
 ensureModal();$("#mayaSubscriptionModal").classList.remove("hidden");
 $("#mayaSubPlans").classList.remove("hidden");$("#mayaSubPayment").classList.add("hidden");
 try{await fetch("/api/subscription/session/"+encodeURIComponent(uid),{method:"POST",credentials:"same-origin",headers:authHeaders()});await loadPlans();}
 catch(e){$("#mayaSubPlans").textContent=e.message||"Please wait…";}
}
async function ocr(file){
 if(!window.Tesseract) await new Promise((resolve,reject)=>{const s=document.createElement("script");s.src="https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js";s.onload=resolve;s.onerror=()=>reject(new Error("OCR could not load"));document.head.appendChild(s)});
 const worker=await Tesseract.createWorker("eng");
 try{const result=await worker.recognize(file);return result.data.text||""}finally{await worker.terminate()}
}
function progress(p,label){$("#mayaSubProgress").classList.remove("hidden");$("#mayaSubProgressText").textContent=label;$("#mayaSubProgressBar").style.width=Math.max(0,Math.min(100,p))+"%";}
async function submit(file){
 if(busy||!file)return;busy=true;const uid=localStorage.getItem("maya_uid")||"";
 try{
  progress(5,"Please wait… Screenshot পড়া হচ্ছে");
  const text=await ocr(file);progress(45,"Payment details যাচাই হচ্ছে");
  const form=new FormData();form.append("screenshot",file);form.append("ocr_text",text);
  const xhr=new XMLHttpRequest();xhr.open("POST","/api/subscription/upload/"+encodeURIComponent(uid));xhr.withCredentials=true;const remember=localStorage.getItem("maya_remember_token");if(remember)xhr.setRequestHeader("X-Maya-Remember",remember);
  xhr.upload.onprogress=e=>{if(e.lengthComputable)progress(45+Math.round(e.loaded/e.total*45),"Please wait… Upload হচ্ছে "+Math.round(e.loaded/e.total*100)+"%")};
  const response=await new Promise((resolve,reject)=>{xhr.onload=()=>{let d={};try{d=JSON.parse(xhr.responseText)}catch(e){};xhr.status>=200&&xhr.status<300?resolve(d):reject(new Error(d.detail||"Payment যাচাই করা যায়নি"))};xhr.onerror=()=>reject(new Error("Upload failed"));xhr.send(form)});
  progress(100,"Done");$("#mayaSubMessage").textContent=response.message||"Subscription চালু হয়েছে";
  setTimeout(()=>{$("#mayaSubscriptionModal").classList.add("hidden")},1400);
 }catch(e){$("#mayaSubMessage").textContent=e.message||"আবার চেষ্টা করুন";progress(0,"Upload failed")}
 finally{busy=false}
}
document.addEventListener("change",e=>{if(e.target?.id==="mayaSubFile")submit(e.target.files?.[0])});
window.openMayaSubscription=open;
const nativeFetch=window.fetch.bind(window);
window.fetch=async(...args)=>{const response=await nativeFetch(...args);if(response.status===402){setTimeout(()=>open().catch(()=>{}),0)}return response};
document.addEventListener("DOMContentLoaded",()=>{
 ensureModal();
 const add=$("#userAddStatus");
 if(add&&!$("#userUpdatePlan")){const b=document.createElement("button");b.id="userUpdatePlan";b.type="button";b.className="user-add-status maya-update-plan";b.textContent="Update Plan";b.onclick=open;add.parentElement?.appendChild(b)}
});
})();
