'use strict';
const ADMIN_SW_CACHE='maya-admin-shell-v1';
self.addEventListener('install',event=>{event.waitUntil(self.skipWaiting());});
self.addEventListener('activate',event=>{event.waitUntil((async()=>{await self.clients.claim();const keys=await caches.keys();await Promise.all(keys.filter(key=>key.startsWith('maya-admin-')&&key!==ADMIN_SW_CACHE).map(key=>caches.delete(key)));})());});
self.addEventListener('fetch',event=>{
 const request=event.request;
 if(request.method!=='GET'||new URL(request.url).origin!==self.location.origin)return;
 // Admin pages and authenticated responses are deliberately never cached.
 event.respondWith(fetch(request));
});
