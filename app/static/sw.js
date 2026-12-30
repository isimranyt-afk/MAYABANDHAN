const C='maya-v232';
const CORE=['/','/?source=pwa','/static/manifest.json','/static/style.css?v=137','/static/chat-lock.css?v=13','/static/ai-companions.css?v=23','/static/fair-human-stage.css?v=9','/static/app.js?v=163','/static/support-center.js?v=10','/static/ai-companions.js?v=69','/static/referrals.js?v=43','/static/quiz.js?v=39','/static/maya-games.js?v=58','/static/maya-arcade.js?v=1','/static/subscription.js?v=26','/static/maya-logo.webp?v=20261226-logo2'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()).then(()=>{ if(self.registration.active) self.clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>cs.forEach(c=>c.postMessage({type:'MAYA_UPDATE_READY'}))); })));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('maya-')&&k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
 if(e.request.method!=='GET')return;
 const url=new URL(e.request.url);
 if(url.origin!==self.location.origin||url.pathname.startsWith('/api/'))return;
 const isStatic=url.pathname.startsWith('/static/')&&!url.pathname.endsWith('/sw.js')&&!url.pathname.endsWith('/manifest.json');
 if(isStatic){
  e.respondWith(caches.open(C).then(async cache=>{
   const cached=await cache.match(e.request);
   const refresh=fetch(e.request).then(response=>{
    if(response&&response.ok)cache.put(e.request,response.clone());
    return response;
   });
   if(cached){e.waitUntil(refresh.catch(()=>{}));return cached;}
   return refresh;
  }).catch(()=>caches.open(C).then(cache=>cache.match(e.request,{ignoreSearch:true}))));
  return;
 }
 if(e.request.mode==='navigate'||url.pathname==='/'||url.pathname.endsWith('/manifest.json')){
  e.respondWith(fetch(e.request).then(response=>{
   if(response&&response.ok)e.waitUntil(caches.open(C).then(cache=>cache.put(e.request,response.clone())));
   return response;
  }).catch(()=>caches.open(C).then(cache=>cache.match(e.request,{ignoreSearch:true}).then(cached=>cached||cache.match('/')))));
 }
});
self.addEventListener('message',e=>{if(e.data&&e.data.type==='MAYA_SKIP_WAITING')self.skipWaiting()});
