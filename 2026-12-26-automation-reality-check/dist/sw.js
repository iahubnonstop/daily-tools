const CACHE='arc-static-v1';
const ASSETS=['/','/calc.mjs','/icon.svg','/icon-192.png','/icon-512.png','/favicon.ico','/manifest.webmanifest','/llms.txt','/example.json'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS))));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('arc-static-')&&k!==CACHE).map(k=>caches.delete(k))))));
self.addEventListener('fetch',event=>{const r=event.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin||!ASSETS.includes(u.pathname)||u.search)return;event.respondWith(fetch(r).then(res=>{if(res.ok){const clone=res.clone();event.waitUntil(caches.open(CACHE).then(c=>c.put(r,clone)))}return res}).catch(()=>caches.match(r).then(c=>c||Response.error())))});
