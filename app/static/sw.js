const C='maya-v227';
const CORE=['/','/?source=pwa','/static/style.css','/static/style.css?v=119','/static/style.css?v=121','/static/style.css?v=122','/static/chat-lock.css','/static/ai-companions.css','/static/ai-companions.js','/static/referrals.js','/static/quiz.js','/static/app.js','/static/app.js?v=141','/static/app.js?v=143','/static/app.js?v=145','/static/app.js?v=151','/static/app.js?v=152','/static/app.js?v=153','/static/app.js?v=154','/static/app.js?v=155','/static/app.js?v=156','/static/style.css?v=133','/static/style.css?v=134','/static/mayabandhan-pro-vip-badge.svg?v=2','/static/support-center.js?v=9','/static/quiz.js?v=28','/static/quiz.js?v=35','/static/quiz.js?v=38','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/maya-games.js?v=41','/static/fair-human-stage.css?v=7','/static/style.css?v=126','/static/style.css?v=129','/static/style.css?v=131','/static/style.css?v=132','/static/chess.min.js?v=1','/static/referrals.js?v=38','/static/referrals.js?v=42','/static/subscription.js?v=7','/static/subscription.js?v=22','/static/subscription.js?v=25','/static/maya-logo.webp?v=20261226-logo2','/static/manifest.json','/static/photos/avatars.webp','/static/photos/profile-photos-50.webp','/static/admin.html','/static/password.html'];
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
