// The operations in memory, always a copy of what the database holds.

import * as db from './db.js';
import { replay } from './log.js';
import { fold } from './roster.js';

const DAY = 24 * 3600 * 1000;
const logs = new Map(); // operation → its events
const channel = 'BroadcastChannel' in globalThis ? new BroadcastChannel('site-tally') : null;
let device;

export async function load() {
  device ??= await db.deviceId();
  const events = await db.readAll();
  logs.clear();
  for (const event of events) {
    if (!logs.has(event.op)) logs.set(event.op, []);
    logs.get(event.op).push(event);
  }
}

/** Whether the second copy, which only the apps keep, is complete. */
export const copied = () => db.copied().catch(() => false);

/** Calls back when another window of the app has written something. */
export const onChange = (callback) => channel?.addEventListener('message', async () => { await load(); callback(); });

export const operation = (id) => (logs.has(id) ? replay(logs.get(id)) : null);

/** Running operations first, then the newest. */
export const operations = () => [...logs.values()].map(replay)
  .sort((a, b) => Boolean(a.finished) - Boolean(b.finished) || b.created.at - a.created.at);

export const size = () => ({ operations: logs.size, events: [...logs.values()].reduce((n, l) => n + l.length, 0) });

/** Whether somebody may be at a gate right now: then the app must not change under them. */
export const busy = (now = Date.now()) => operations().some((op) => !op.finished && now - op.last.at < DAY);

/** Writes events. When this resolves, they are on the disk. */
export async function write(id, ...entries) {
  const stored = await db.append(id, device, entries);
  logs.set(id, [...(logs.get(id) ?? []), ...stored]);
  channel?.postMessage('changed');
}

export async function create(name, people = []) {
  const id = crypto.randomUUID().slice(0, 8);
  await write(id, { kind: 'op.new', name }, ...additions(people));
  return id;
}

export async function removeOperation(id) {
  await db.removeOperation(id);
  logs.delete(id);
  channel?.postMessage('changed');
}

/** The key comes from the name, so two devices that read the same list agree on who is who. */
function additions(people, taken = new Set()) {
  return people.map((p) => {
    const key = fold(p.name);
    let free = key;
    for (let n = 2; taken.has(free); n += 1) free = `${key}#${n}`;
    taken.add(free);
    return { kind: 'person.add', ...entry(p, free) };
  });
}

export const addPeople = (id, people) => write(id, ...additions(people, new Set(operation(id).people.keys())));

export const editPerson = (id, person, values) => write(id, { kind: 'person.edit', ...entry(values, person) });

/** Only what the record needs; the organisation belongs to guests. */
function entry({ name, role, org }, person) {
  return { person, name, role, ...(role === 'guest' && org ? { org } : {}) };
}
