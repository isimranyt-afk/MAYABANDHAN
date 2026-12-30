(()=>{
'use strict';
const $=id=>document.getElementById(id);
const card=$('characterCategoryQaCard');
if(!card)return;
card.classList.add('hidden');
const wrap=document.createElement('section');wrap.className='qa-card';wrap.id='categoryQaLauncher';
wrap.innerHTML='<h2>চরিত্রের প্রশ্ন–উত্তর পরিচালনা</h2><p class="qa-muted">প্রথমে বিভাগ, তারপর ভাষা বেছে আলাদা পেজে প্রশ্ন–উত্তর দেখুন ও যোগ করুন।</p><button type="button" id="openCategoryQa">প্রশ্ন–উত্তর পরিচালনা খুলুন</button>';
card.parentNode.insertBefore(wrap,card);
const root=document.createElement('div');root.id='categoryQaWorkspace';root.className='hidden';
root.style.cssText='position:fixed;inset:0;z-index:50;overflow:auto;background:linear-gradient(135deg,#080d22,#151334 55%,#090d21);padding:18px 14px 40px';
document.body.append(root);
let data=null,category=-1,lang='bn';
const labels={bn:'বাংলা',hi:'হিন্দি',en:'ইংরেজি'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(url,options={}){const r=await fetch(url,{credentials:'same-origin',headers:{'Content-Type':'application/json',...(options.headers||{})},...options});const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.detail||d.message||'অনুরোধ সম্পন্ন হয়নি');return d}
function shell(title,back,body){root.innerHTML='<div style="max-width:900px;margin:auto"><div class="qa-actions" style="align-items:center"><button type="button" id="qaBack" style="width:auto">← ফিরে যান</button><h2 style="margin:0 0 0 8px">'+esc(title)+'</h2></div>'+body+'</div>';root.querySelector('#qaBack').onclick=back}
function open(){root.classList.remove('hidden');showCategories()}
function close(){root.classList.add('hidden')}
function showCategories(){
 shell('১২টি চরিত্রের ক্যাটাগরি',close,'<p class="qa-muted">যে ক্যাটাগরির প্রশ্ন–উত্তর দেখতে বা যোগ করতে চান সেটি নির্বাচন করুন।</p><div id="qaCategoryGrid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px"></div>');
 const grid=$('qaCategoryGrid');
 (data?.category_names||[]).forEach((names,i)=>{const b=document.createElement('button');b.type='button';b.textContent=names.bn+' / '+names.en;b.onclick=()=>{category=i;showLanguages()};grid.append(b)});
}
function showLanguages(){
 const names=data.category_names[category];
 shell(names.bn,showCategories,'<p class="qa-muted">ভাষা নির্বাচন করুন। প্রতিটি ভাষার জন্য আলাদা পপ-আপ খুলবে।</p><div id="qaLanguageGrid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px"></div>');
 const grid=$('qaLanguageGrid');
 ['bn','hi','en'].forEach(code=>{const b=document.createElement('button');b.type='button';b.textContent=labels[code]+' প্রশ্ন–উত্তর';b.onclick=()=>{lang=code;showLanguagePopup()};grid.append(b)});
}
async function showLanguagePopup(){
 const langTitle=labels[lang],names=data.category_names[category];
 shell(names[lang]+' · '+langTitle,showLanguages,'<div class="qa-card"><h3>'+langTitle+' প্রশ্ন–উত্তর</h3><p class="qa-muted">এই ক্যাটাগরি ও ভাষার সংরক্ষিত সব প্রশ্ন–উত্তর এখানে দেখা যাবে।</p><div id="qaEntries">লোড হচ্ছে…</div></div><div class="qa-card"><h3>একটি প্রশ্ন–উত্তর যোগ করুন</h3><label>প্রশ্ন</label><textarea id="qaNewQuestion" maxlength="1000"></textarea><label>উত্তর</label><textarea id="qaNewAnswer" maxlength="4000"></textarea><button id="qaSaveOne" type="button">প্রশ্ন–উত্তর সেভ করুন</button><p id="qaOneStatus" class="qa-status"></p></div><div class="qa-card"><h3>একসাথে অনেক প্রশ্ন–উত্তর যোগ করুন</h3><p class="qa-muted">প্রতি লাইনে প্রশ্ন || উত্তর লিখুন। UTF-8 TXT ফাইল আপলোড করলে তার লেখা এখানে চলে আসবে।</p><input id="qaBulkFile" type="file" accept=".txt,text/plain" hidden><button id="qaChooseFile" type="button">📁 ফোনের Files থেকে TXT ফাইল বেছে নিন</button><p id="qaFileName" class="qa-muted">কোনো ফাইল নির্বাচন করা হয়নি।</p><textarea id="qaBulkText" style="min-height:160px" placeholder="প্রশ্ন ১ || উত্তর ১&#10;প্রশ্ন ২ || উত্তর ২"></textarea><button id="qaSaveBulk" type="button">সবগুলো সেভ করুন</button><p id="qaBulkStatus" class="qa-status"></p></div>');
 $('qaChooseFile').onclick=()=>$('qaBulkFile').click();
 let pendingFileText='';
 $('qaBulkFile').onchange=async()=>{
  const file=$('qaBulkFile').files?.[0];if(!file)return;
  const status=$('qaBulkStatus');
  if(file.size>15*1024*1024){status.textContent='ফাইল ১৫ MB-এর বেশি। সর্বোচ্চ ১৫ MB TXT ফাইল দিন।';$('qaBulkFile').value='';pendingFileText='';return}
  try{
   status.textContent='ফাইল পড়া ও যাচাই করা হচ্ছে…';
   const raw=await file.text();
   const lines=raw.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
   if(!lines.length)throw Error('ফাইলটি খালি।');
   const invalid=lines.findIndex(line=>!line.includes('||'));
   if(invalid!==-1)throw Error('লাইন '+(invalid+1)+'-এ প্রশ্ন || উত্তর ফরম্যাট নেই।');
   pendingFileText=raw;
   $('qaBulkText').readOnly=true;
   $('qaBulkText').value=lines.slice(0,20).join('\n')+(lines.length>20?'\n… আরও '+(lines.length-20)+'টি লাইন ফাইলে আছে; সেভের সময় সব লাইন প্রসেস হবে।':'');
   $('qaFileName').textContent='নির্বাচিত ফাইল: '+file.name+' · '+(file.size/1048576).toFixed(2)+' MB · '+lines.length+'টি Q&A লাইন';
   status.textContent='ফাইল প্রস্তুত। “সবগুলো সেভ করুন” চাপলে সব প্রশ্ন–উত্তর ধাপে ধাপে ডেটাবেসে সংরক্ষিত হবে।';
  }catch(e){pendingFileText='';$('qaBulkText').readOnly=false;status.textContent='ফাইল পড়া যায়নি: '+e.message;$('qaBulkFile').value='';}
 };
 await loadEntries();
 $('qaSaveOne').onclick=async()=>{const q=$('qaNewQuestion').value.trim(),a=$('qaNewAnswer').value.trim(),s=$('qaOneStatus');if(!q||!a){s.textContent='প্রশ্ন ও উত্তর দুটোই লিখুন।';return}const b=$('qaSaveOne');b.disabled=true;s.textContent='সেভ হচ্ছে…';try{await api('/api/admin/category-qa',{method:'POST',body:JSON.stringify({category_id:category,language:lang,question:q,answer:a})});$('qaNewQuestion').value='';$('qaNewAnswer').value='';s.textContent='সফলভাবে সংরক্ষিত হয়েছে।';await loadEntries()}catch(e){s.textContent=e.message}finally{b.disabled=false}};
 $('qaSaveBulk').onclick=async()=>{
  const raw=(pendingFileText||$('qaBulkText').value).trim(),s=$('qaBulkStatus');
  if(!raw){s.textContent='প্রশ্ন||উত্তরের ডেটা লিখুন বা TXT ফাইল বেছে নিন।';return}
  const lines=raw.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
  if(!lines.length){s.textContent='ফাইলে কোনো Q&A লাইন নেই।';return}
  const invalid=lines.findIndex(line=>!line.includes('||'));
  if(invalid!==-1){s.textContent='লাইন '+(invalid+1)+'-এ প্রশ্ন || উত্তর ফরম্যাট নেই।';return}
  const maxBatchChars=1500000,batchSize=100,batches=[];
  let current=[],currentChars=0;
  for(let i=0;i<lines.length;i++){
   const line=lines[i],size=line.length+1;
   if(size>maxBatchChars){s.textContent='লাইন '+(i+1)+' অতিরিক্ত বড়। প্রশ্ন ও উত্তর ছোট করুন।';return}
   if(current.length&&(current.length>=batchSize||currentChars+size>maxBatchChars)){
    batches.push(current.join('\n'));current=[];currentChars=0;
   }
   current.push(line);currentChars+=size;
  }
  if(current.length)batches.push(current.join('\n'));
  const b=$('qaSaveBulk');b.disabled=true;
  let parsed=0,saved=0,total=0,completed=0;
  try{
   for(let i=0;i<batches.length;i++){
    s.textContent='সংরক্ষণ চলছে… ব্যাচ '+(i+1)+'/'+batches.length+' · '+Math.round(i/batches.length*100)+'% · '+saved+'টি সংরক্ষিত';
    const d=await api('/api/admin/category-qa/bulk',{method:'POST',body:JSON.stringify({category_id:category,language:lang,text:batches[i]})});
    parsed+=Number(d.parsed||0);saved+=Number(d.saved||0);total=Number(d.total||total);completed=i+1;
    s.textContent='সংরক্ষণ চলছে… '+Math.round(completed/batches.length*100)+'% সম্পন্ন';
   }
   pendingFileText='';$('qaBulkText').value='';$('qaBulkText').readOnly=false;$('qaBulkFile').value='';
   $('qaFileName').textContent='কোনো ফাইল নির্বাচন করা হয়নি।';
   s.textContent='সফলভাবে সেভ হয়েছে! '+parsed+'টি শনাক্ত · '+saved+'টি সংরক্ষিত/আপডেট · '+lines.length+'টি মোট লাইন · '+labels[lang]+' · মোট ডেটাবেস এন্ট্রি: '+total;
   await loadEntries();
  }catch(e){s.textContent='ব্যাচ '+(completed+1)+'-এ সমস্যা: '+e.message+'। আগের সম্পন্ন ব্যাচগুলো ইতিমধ্যে সেভ থাকতে পারে; আবার সেভ করলে ডুপ্লিকেট তৈরি না করে একই প্রশ্ন আপডেট হবে।'}
  finally{b.disabled=false}
 };
}
async function loadEntries(){const host=$('qaEntries');host.textContent='প্রশ্ন–উত্তর লোড হচ্ছে…';try{const d=await api('/api/admin/category-qa/entries?category_id='+category+'&language='+lang);host.replaceChildren();if(!d.entries.length){host.textContent='এই ভাষায় এখনও কোনো প্রশ্ন–উত্তর যোগ করা হয়নি।';return}const count=document.createElement('p');count.className='qa-muted';count.textContent='মোট '+d.entries.length+'টি প্রশ্ন–উত্তর';host.append(count);d.entries.forEach((item,i)=>{const row=document.createElement('article');row.style.cssText='padding:14px 0;border-top:1px solid #ffffff22';const q=document.createElement('strong');q.textContent=(i+1)+'. '+item.question;const a=document.createElement('p');a.style.cssText='white-space:pre-wrap;margin:8px 0 0;color:#dce4ff';a.textContent=item.answer;row.append(q,a);host.append(row)})}catch(e){host.textContent=e.message}}
$('openCategoryQa').onclick=async()=>{try{data=await api('/api/admin/category-qa');open()}catch(e){alert(e.message)}};
})();
