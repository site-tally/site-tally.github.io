// The browser's own database on this device. Nothing here or elsewhere sends data out.
//
// In an app of its own every event is also written to a file. The engine that shows the page
// may clear its databases, when the device is full or after a fault; the file belongs to the app.

import { file } from './host.js';

const DB_NAME = 'site-tally';
let opening;

/** Resolves when the transaction is finished, that is, when the data is stored. */
const done = (tx) => new Promise((resolve, reject) => {
  tx.oncomplete = () => resolve();
  tx.onerror = () => reject(tx.error);
  tx.onabort = () => reject(tx.error ?? new Error('aborted'));
});
const result = (request) => new Promise((resolve, reject) => {
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});

function open() {
  opening ??= new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => {
      request.result.createObjectStore('events', { keyPath: ['op', 'dev', 'seq'] });
      request.result.createObjectStore('meta', { keyPath: 'key' }); // about this device only
    };
    request.onsuccess = () => {
      const db = request.result;
      db.onversionchange = () => { db.close(); opening = undefined; };
      db.onclose = () => { opening = undefined; };
      resolve(db);
    };
    request.onerror = () => { opening = undefined; reject(request.error); };
  });
  return opening;
}

/** "strict" waits for the disk, so a record survives the battery dying a moment later. */
const writing = async (...stores) => (await open()).transaction(stores, 'readwrite', { durability: 'strict' });

/** Eight characters, for a device or an operation. */
export const randomId = () => Array.from(crypto.getRandomValues(new Uint8Array(4)), (byte) => byte.toString(16).padStart(2, '0')).join('');

export async function deviceId() {
  const tx = await writing('meta');
  const finished = done(tx);
  let id;
  tx.objectStore('meta').get('device').onsuccess = (e) => {
    id = e.target.result?.value ?? randomId();
    if (!e.target.result) tx.objectStore('meta').put({ key: 'device', value: id });
  };
  await finished;
  return id;
}

const all = async () => result((await open()).transaction('events').objectStore('events').getAll());

/** Every event, grouped by operation and device, in the order they were written. */
export async function readAll() {
  if (file) await level().catch(console.error);
  return all();
}

const lines = (events) => events.map((event) => `\n${JSON.stringify(event)}`).join('');
const inFile = async () => (await file.read()).split('\n').flatMap((line) => {
  try { return [JSON.parse(line)]; } catch { return []; } // empty, or cut off when the power went
});
/** The events of one list that the other lacks. */
const lacking = (events, others) => {
  const name = ({ op, dev, seq }) => `${op} ${dev} ${seq}`;
  const known = new Set(others.map(name));
  return events.filter((event) => !known.has(name(event)));
};

/** What one copy has lost comes back from the other. */
async function level() {
  const [events, copy] = [await all(), await inFile()];
  const lost = lacking(copy, events);
  if (lost.length) {
    const tx = await writing('events');
    for (const event of lost) tx.objectStore('events').put(event);
    await done(tx);
  }
  const missing = lacking(events, copy);
  if (missing.length) await file.append(lines(missing));
}

/** Whether the file holds everything that the database does. */
export const copied = async () => lacking(await all(), await inFile()).length === 0;

/** Adds events to an operation in one step: all of them or none. Returns them as stored. */
export async function append(op, dev, entries, now = new Date()) {
  const tx = await writing('events');
  const finished = done(tx);
  const store = tx.objectStore('events');
  const stored = [];
  store.openKeyCursor(IDBKeyRange.bound([op, dev], [op, dev, []]), 'prev').onsuccess = (e) => {
    let seq = e.target.result?.key[2] ?? 0;
    for (const entry of entries) {
      seq += 1;
      const event = { op, dev, seq, at: now.getTime(), tz: -now.getTimezoneOffset(), ...entry };
      store.add(event);
      stored.push(event);
    }
  };
  await finished;
  if (file) await file.append(lines(stored)).catch(console.error); // it is saved; the file is made good at the next start
  return stored;
}

/** The only thing that ever deletes records: a whole operation, when the user asks. */
export async function removeOperation(op) {
  if (file) await file.replace(lines((await inFile()).filter((event) => event.op !== op))); // first, or it would come back
  const tx = await writing('events');
  tx.objectStore('events').delete(IDBKeyRange.bound([op], [op, []]));
  await done(tx);
}
