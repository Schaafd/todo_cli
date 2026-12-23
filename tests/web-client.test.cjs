// Offline unit checks for the local web client. No server, profiles or network.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const asset = name => fs.readFileSync(path.join(__dirname, '../src/todo_cli/web/static', name), 'utf8');

function client(fetch) {
    const window = {location: {origin: 'http://localhost:8000', hostname: 'localhost',
        search: '?api_base=https://example.org&debug=true'}};
    const context = vm.createContext({
        window, fetch, AbortController, setTimeout, clearTimeout, URLSearchParams, URL,
        console
    });
    vm.runInContext(asset('js/config.js'), context);
    context.module = {exports: {}};
    vm.runInContext(asset('js/api.js'), context);
    const {api} = context.module.exports;
    api.config.RETRY_DELAY = 0;
    return {api, window};
}

test('a bookmark cannot change the server or enable task logging', async () => {
    const {api, window} = client(async (url, options) => {
        assert.equal(url, 'http://localhost:8000/api/backups/plan%20%231.json/restore');
        assert.equal(options.method, 'POST');
        assert.equal(options.cache, 'no-store');
        return Response.json({safety_backup: 'safety.json'});
    });
    assert.equal(window.ENV.DEBUG, false);
    assert.equal((await api.restoreBackup('plan #1.json')).safety_backup, 'safety.json');
});

test('retry a read after an outage, but never replay a pending change', async () => {
    let reads = 0;
    const read = client(async () => {
        if (++reads === 1) throw new TypeError('Connection unavailable');
        return Response.json([]);
    });
    assert.equal((await read.api.getProjects()).length, 0);
    assert.equal(reads, 2);
    for (const method of ['POST', 'PUT', 'DELETE']) {
        for (const outcome of ['network', 'server']) {
            let writes = 0;
            const {api} = client(async () => {
                writes++;
                if (outcome === 'network') throw new TypeError('Connection unavailable');
                return Response.json({detail: 'Unavailable'}, {status: 503});
            });
            await assert.rejects(api.request('/api/tasks', {method}));
            assert.equal(writes, 1);
        }
    }
});

test('a read-only timeout reports an unconfirmed change without resending it', async () => {
    let attempts = 0;
    const {api} = client(async () => {
        attempts++;
        throw new DOMException('Timed out', 'AbortError');
    });
    await assert.rejects(api.restoreBackup('safety.json'), {
        isNetworkError: true, message: /Refresh and check your data/
    });
    assert.equal(attempts, 1);
});

test('worker stores only packaged assets and preserves unrelated caches', async () => {
    const handlers = {}, removed = [], resources = [];
    const context = vm.createContext({
        self: {location: {origin: 'http://localhost:8000'}, clients: {claim() {}}, skipWaiting() {},
            addEventListener: (key, handler) => {handlers[key] = handler;}},
        caches: {
            keys: async () => ['todo-cli-api-v1.2.2', 'other-project', 'todo-cli-static-v0.1'],
            delete: async name => removed.push(name),
            open: async () => ({addAll: async paths => resources.push(...paths)})
        }, URL
    });
    vm.runInContext(asset('sw.js'), context);
    let work;
    const events = {waitUntil: promise => {work = promise;}};
    handlers.install(events);
    await work;
    handlers.activate(events);
    await work;
    assert.deepEqual(removed.sort(), ['todo-cli-api-v1.2.2', 'todo-cli-static-v0.1']);
    assert.ok(resources.includes('/static/js/app.js'));
    for (const url of resources) {
        assert.ok(url.startsWith('/static/'));
        assert.ok(asset(url.slice(8)).length);
    }
    for (const url of ['/api/tasks', '/api/tasks?project=one', '/api/tags', '/health', '/']) {
        for (const method of ['GET', 'POST']) {
            handlers.fetch({request: {url: 'http://localhost:8000' + url, method},
                respondWith: () => assert.fail('A task request was intercepted')});
        }
    }
});
