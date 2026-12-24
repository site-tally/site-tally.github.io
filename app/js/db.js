// The browser's own database on this device. Nothing here or elsewhere sends data out.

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

export async function deviceId() {
  const tx = await writing('meta');
  const finished = done(tx);
  let id;
  tx.objectStore('meta').get('device').onsuccess = (e) => {
    id = e.target.result?.value ?? crypto.randomUUID().slice(0, 8);
    if (!e.target.result) tx.objectStore('meta').put({ key: 'device', value: id });
  };
  await finished;
  return id;
}

/** Every event, grouped by operation and device, in the order they were written. */
export const readAll = async () => result((await open()).transaction('events').objectStore('events').getAll());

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
  return stored;
}

/** The only thing that ever deletes records: a whole operation, when the user asks. */
export async function removeOperation(op) {
  const tx = await writing('events');
  tx.objectStore('events').delete(IDBKeyRange.bound([op], [op, []]));
  await done(tx);
}
