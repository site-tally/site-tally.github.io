// Keeps the whole app on the device, so it opens without a connection.
//
// A new version never takes over by itself. The browser would swap a waiting worker
// in as soon as the app is closed, even in the middle of a shift; so a new worker only
// downloads its files next to the old ones, and goes on serving the version in use
// until the page says 'use-newest' (js/updates.js decides when).

const PREFIX = 'site-tally-files-';
const BUILD = '__BUILD__'; // the publishing workflow puts the commit here
const STATE = 'site-tally-state'; // a cache that holds two notes, see read() and write()
const FILES = [
  './',
  'css/style.css',
  'icons/icon-180.png',
  'icons/icon-192.png',
  'icons/icon-512.png',
  'icons/icon.svg',
  'icons/maskable-512.png',
  'index.html',
  'js/config.js',
  'js/db.js',
  'js/drag.js',
  'js/host.js',
  'js/i18n.js',
  'js/install.js',
  'js/log.js',
  'js/main.js',
  'js/roster.js',
  'js/screens/about.js',
  'js/screens/areas.js',
  'js/screens/board.js',
  'js/screens/gear.js',
  'js/screens/home.js',
  'js/screens/install.js',
  'js/screens/operation.js',
  'js/screens/passes.js',
  'js/screens/paste.js',
  'js/screens/person.js',
  'js/screens/team.js',
  'js/store.js',
  'js/ui.js',
  'js/updates.js',
  'locales/tr.js',
  'manifest.webmanifest',
];

const read = async (note) => (await (await caches.open(STATE)).match(note))?.text();
const write = async (note, value) => (await caches.open(STATE)).put(note, new Response(String(value)));

let known; // the build in use, once read
async function inUse() {
  if (!known) {
    const build = await read('in-use');
    if (build && await caches.has(PREFIX + build)) known = build;
  }
  return known;
}

/** Leaves only the files of these builds. */
const keep = async (...builds) => Promise.all((await caches.keys())
  .filter((key) => key.startsWith(PREFIX) && !builds.includes(key.slice(PREFIX.length)))
  .map((key) => caches.delete(key)));

async function use(build) {
  await write('in-use', build);
  await write('openings', 0);
  known = build;
  await keep(build);
}

async function download() {
  const cache = await caches.open(PREFIX + BUILD);
  try {
    await cache.addAll(FILES.map((file) => new Request(file, { cache: 'reload' })));
    // Right after a release a server may still hand out old files.
    const config = await (await cache.match('js/config.js')).text();
    if (!config.includes(`'${BUILD}'`)) throw new Error('the files are of another version');
  } catch (error) {
    if (await inUse() !== BUILD) await caches.delete(PREFIX + BUILD);
    throw error;
  }
  if (!await inUse()) await use(BUILD);
}

/** How many times the app was opened since a page last reported that it had started. */
async function openings() {
  const count = Number(await read('openings') ?? 0) + 1;
  await write('openings', count);
  return count;
}

async function answer(request) {
  const opening = request.mode === 'navigate';
  // A version that cannot start could never hand over to a repaired one.
  if (opening && await inUse() !== BUILD && await openings() > 3 && await caches.has(PREFIX + BUILD)) await use(BUILD);
  const cache = await caches.open(PREFIX + (await inUse() ?? BUILD));
  return await cache.match(opening ? './' : request, { ignoreSearch: true }) ?? fetch(request);
}

self.addEventListener('install', (event) => {
  event.waitUntil(download().then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(inUse().then((build) => keep(build, BUILD)).then(() => self.clients.claim()));
});

self.addEventListener('message', (event) => {
  event.waitUntil((async () => {
    if (event.data === 'started') await write('openings', 0);
    if (event.data === 'use-newest') await use(BUILD);
    event.ports[0]?.postMessage({ using: await inUse(), newest: BUILD });
  })());
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET' || !event.request.url.startsWith(self.registration.scope)) return;
  event.respondWith(answer(event.request));
});
