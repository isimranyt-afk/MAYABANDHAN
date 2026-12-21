const C='maya-v37';
const CORE=['/','/static/style.css','/static/chat-lock.css','/static/app.js','/static/love-logo.webp','/static/manifest.json','/static/photos/avatars.webp','/static/photos/profile-photos-50.webp','/static/admin.html','/static/password.html'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('maya-')&&k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
 if(e.request.method!=='GET')return;
 const url=new URL(e.request.url);
 if(url.origin!==self.location.origin||url.pathname.startsWith('/api/'))return;
 const refreshFirst=e.request.mode==='navigate'||['/','/static/app.js','/static/style.css','/static/chat-lock.css','/static/admin.html','/static/password.html'].includes(url.pathname);
 if(refreshFirst){
  e.respondWith(fetch(e.request).then(response=>{
   if(response&&response.ok){const copy=response.clone();caches.open(C).then(cache=>cache.put(e.request,copy))}
   return response;
  }).catch(()=>caches.match(e.request)));
  return;
 }
 e.respondWith(caches.match(e.request).then(cached=>cached||fetch(e.request).then(response=>{
  if(response&&response.ok){const copy=response.clone();caches.open(C).then(cache=>cache.put(e.request,copy))}
  return response;
 })));
});