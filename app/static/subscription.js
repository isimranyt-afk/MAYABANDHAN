(()=>{
const $=s=>document.querySelector(s);
let plans=[], busy=false;
const names=["MAYABANDHAN","IMRAN SHOP","IMRAN SEKH"];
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
   <div class="maya-sub-qr-grid">
    <figure><img src="/static/payment-qr-1.jpg" alt="PhonePe QR 1"><figcaption>MAYABANDHAN</figcaption></figure>
    <figure><img src="/static/payment-qr-2.jpg" alt="PhonePe QR 2"><figcaption>IMRAN SHOP</figcaption></figure>
    <figure><img src="/static/payment-qr-3.jpg" alt="PhonePe QR 3"><figcaption>IMRAN SEKH</figcaption></figure>
   </div>
   <label class="maya-sub-upload">Payment Screenshot আপলোড করুন<input id="mayaSubFile" type="file" accept="image/*" capture="environment"></label>
   <div id="mayaSubProgress" class="maya-sub-progress hidden"><span id="mayaSubProgressText">Please wait…</span><div><i id="mayaSubProgressBar"></i></div></div>
   <p id="mayaSubMessage" role="status"></p>
   <button id="mayaSubBack" type="button" class="maya-sub-secondary">Back</button>
  </section>
 </section>`;
 document.body.appendChild(box);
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
  b.querySelector("small").textContent=p.days+" days";
  b.onclick=()=>selectPlan(p);host.appendChild(b);
 });
}
async function selectPlan(p){
 $("#mayaSubPlans").classList.add("hidden");$("#mayaSubPayment").classList.remove("hidden");
 $("#mayaSubSelected").textContent=p.label+" — ₹"+p.amount;
 $("#mayaSubMessage").textContent="";$("#mayaSubFile").value="";
 try{const uid=localStorage.getItem("maya_uid")||"";const r=await fetch("/api/subscription/session/"+encodeURIComponent(uid),{method:"POST",credentials:"same-origin"});if(!r.ok)throw new Error("Please log in again");}
 catch(e){$("#mayaSubMessage").textContent=e.message;}
}
async function open(){
 const uid=localStorage.getItem("maya_uid")||"";if(!uid){alert("Please log in first");return;}
 ensureModal();$("#mayaSubscriptionModal").classList.remove("hidden");
 $("#mayaSubPlans").classList.remove("hidden");$("#mayaSubPayment").classList.add("hidden");
 try{await fetch("/api/subscription/session/"+encodeURIComponent(uid),{method:"POST",credentials:"same-origin"});await loadPlans();}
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
  const xhr=new XMLHttpRequest();xhr.open("POST","/api/subscription/upload/"+encodeURIComponent(uid));xhr.withCredentials=true;
  xhr.upload.onprogress=e=>{if(e.lengthComputable)progress(45+Math.round(e.loaded/e.total*45),"Please wait… Upload হচ্ছে "+Math.round(e.loaded/e.total*100)+"%")};
  const response=await new Promise((resolve,reject)=>{xhr.onload=()=>{let d={};try{d=JSON.parse(xhr.responseText)}catch(e){};xhr.status>=200&&xhr.status<300?resolve(d):reject(new Error(d.detail||"Payment যাচাই করা যায়নি"))};xhr.onerror=()=>reject(new Error("Upload failed"));xhr.send(form)});
  progress(100,"Done");$("#mayaSubMessage").textContent=response.message||"Subscription চালু হয়েছে";
  setTimeout(()=>{$("#mayaSubscriptionModal").classList.add("hidden")},1400);
 }catch(e){$("#mayaSubMessage").textContent=e.message||"আবার চেষ্টা করুন";progress(100,"Done")}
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
