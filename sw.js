// Wealth Tracker service worker: caches the app so it opens offline.
// Your data is NOT here - it lives in this device's local storage.
const CACHE='wt-v11';
const ASSETS=['./','index.html','manifest.json','icon-192.png','icon-512.png',
  'https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)).catch(()=>{}).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==CACHE).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  const same=new URL(e.request.url).origin===location.origin;
  // network first, always checking with the server for our own files (so new uploads show at once);
  // fall back to the cached copy when offline
  const net=same?fetch(e.request.url,{cache:'no-cache'}):fetch(e.request);
  e.respondWith(net.then(r=>{const cp=r.clone();if(r.ok)caches.open(CACHE).then(c=>c.put(e.request,cp));return r})
    .catch(()=>caches.match(e.request,{ignoreSearch:true}).then(r=>r||caches.match('index.html'))));
});
