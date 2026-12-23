/**
 * Cache interface assets only. A port can serve different profiles in turn.
 * Never answer a task request from another workspace or replay a write.
 */
const CACHE_VERSION = '1.4.0';
const CACHE_NAME = 'todo-cli-static-v' + CACHE_VERSION;
const STATIC_RESOURCES = [
    '/static/css/main.css',
    '/static/css/enhancements.css',
    '/static/js/config.js',
    '/static/js/api.js',
    '/static/js/data-loader.js',
    '/static/js/notifications.js',
    '/static/js/ui.js',
    '/static/js/sw-manager.js',
    '/static/js/app.js',
    '/static/manifest.json'
];

async function refreshStaticCache() {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(STATIC_RESOURCES);
}

async function clearCaches(accept) {
    // Localhost can be shared by other tools. Leave their caches alone.
    const names = (await caches.keys()).filter(name =>
        /^todo-cli-(static|api|offline)-v[\d.]+$/.test(name) && accept(name)
    );
    await Promise.all(names.map(name => caches.delete(name)));
}

self.addEventListener('install', event => {
    event.waitUntil(refreshStaticCache().then(() => self.skipWaiting()));
});

self.addEventListener('activate', event => {
    event.waitUntil(clearCaches(name => name !== CACHE_NAME).then(() => self.clients.claim()));
});

async function getAsset(request) {
    const cache = await caches.open(CACHE_NAME);
    try {
        const response = await fetch(request);
        if (response.ok && !response.redirected) {
            await cache.put(request, response.clone()).catch(() => {});
        }
        return response;
    } catch (error) {
        const cached = await cache.match(request);
        if (cached) return cached;
        throw error;
    }
}

self.addEventListener('fetch', event => {
    const request = event.request;
    const url = new URL(request.url);
    if (request.method !== 'GET' || url.origin !== self.location.origin || url.search) return;
    if (STATIC_RESOURCES.includes(url.pathname)) event.respondWith(getAsset(request));
});

self.addEventListener('sync', event => {
    if (event.tag === 'background-sync') event.waitUntil(checkConnection());
});

async function checkConnection() {
    let online = false;
    try {
        const result = await fetch('/health', {cache: 'no-store'});
        online = result.ok && (await result.json()).status === 'healthy';
    } catch {
        // An offline or unavailable workspace is not an empty task list.
    }
    for (const client of await self.clients.matchAll()) {
        client.postMessage(online
            ? {type: 'ONLINE', message: 'Connection restored'}
            : {type: 'SYNC_FAILED', error: 'Start the local server and refresh.'});
    }
}

self.addEventListener('message', event => {
    switch (event.data?.type) {
        case 'SKIP_WAITING':
            event.waitUntil(self.skipWaiting());
            break;
        case 'CACHE_CLEAR':
            event.waitUntil(clearCaches(() => true));
            break;
        case 'CACHE_API_CLEAR':
            event.waitUntil(clearCaches(name => name.startsWith('todo-cli-api-v')));
            break;
        case 'CACHE_STATIC_REFRESH':
            event.waitUntil(refreshStaticCache());
            break;
        case 'GET_CACHE_STATUS':
            event.waitUntil(caches.open(CACHE_NAME).then(async cache => {
                const keys = (await cache.keys()).map(item => item.url);
                event.ports[0]?.postMessage({
                    version: CACHE_VERSION, total_size: 0,
                    caches: {[CACHE_NAME]: {entries: keys.length, keys}}
                });
            }));
    }
});

self.addEventListener('push', event => {
    if (!event.data) return;
    const data = event.data.json();
    event.waitUntil(self.registration.showNotification(data.title || 'Todo CLI', {
        body: data.body || 'You have new todo updates',
        icon: '/static/icons/icon-192.png',
        badge: '/static/icons/icon-192.png',
        tag: 'todo-notification',
        renotify: true
    }));
});

self.addEventListener('notificationclick', event => {
    event.notification.close();
    event.waitUntil(self.clients.openWindow('/'));
});
