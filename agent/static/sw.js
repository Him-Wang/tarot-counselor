/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
 * Copyright (c) 2026 Him-Wang
 * sw.js — PWA 壳离线：缓存界面与牌图，/api/* 永不缓存。
 */
const CACHE = 'olivia-shell-v12';
const CORE = [
  '/',
  '/static/ui-tokens.css',
  '/static/ui-app.css',
  '/static/ui-screens.css',
  '/static/ui-mobile.css',
  '/static/ui-stage.css',
  '/static/ui-overlays.css',
  '/static/i18n.js',
  '/manifest.webmanifest',
  '/static/icon.svg'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => Promise.all(CORE.map((url) => cache.add(url).catch(() => {}))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/sw.js') return;

  // 主控 JS 与 i18n 字典：永远走网络，绝不缓存——界面与翻译更新即时生效
  //（i18n 曾漏在保护外，翻译改动会被 SW 旧缓存挡一个周期）。
  if (url.pathname === '/static/olivia-ui.js' || url.pathname === '/static/i18n.js') {
    event.respondWith(fetch(req).catch(() => caches.match(req)));
    return;
  }

  // 页面：先网络，断网时回落到缓存的首页
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => {
          /* 只把首页（pathname === '/'）写进缓存键 '/'，避免带 query 的
             导航把离线回落键覆盖成查不到的 URL */
          if (url.pathname === '/') {
            const copy = res.clone();
            caches.open(CACHE).then((c) => c.put('/', copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match('/'))
    );
    return;
  }

  // 牌图：缓存优先，顺手更新
  if (url.pathname.startsWith('/cards/')) {
    event.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        return res;
      }))
    );
    return;
  }

  // 静态资源：stale-while-revalidate
  event.respondWith(
    caches.match(req).then((hit) => {
      const network = fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        return res;
      }).catch(() => hit);
      return hit || network;
    })
  );
});
