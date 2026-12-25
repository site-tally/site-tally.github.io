// The operations in memory, always a copy of what the database holds.

import * as db from './db.js';
import { replay } from './log.js';
import { GEAR, fold } from './roster.js';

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
  const id = db.randomId();
  await write(id, { kind: 'op.new', name }, ...additions(people));
  return id;
}

export async function removeOperation(id) {
  await db.removeOperation(id);
  logs.delete(id);
  channel?.postMessage('changed');
}

/** The key comes from the name, so two devices that write the same name agree on who or what it is. */
function keyFor(name, taken) {
  const key = fold(name);
  let free = key;
  for (let n = 2; taken.has(free); n += 1) free = `${key}#${n}`;
  taken.add(free);
  return free;
}

const additions = (people, taken = new Set()) => people.map((p) => ({ kind: 'person.add', ...entry(p, keyFor(p.name, taken)) }));

export const addPeople = (id, people) => write(id, ...additions(people, new Set(operation(id).people.keys())));

export const editPerson = (id, person, values) => write(id, { kind: 'person.edit', ...entry(values, person) });

/** Only what the record needs; the organisation belongs to guests. */
function entry({ name, role, org }, person) {
  return { person, name, role, ...(role === 'guest' && org ? { org } : {}) };
}

/** Areas come as [type, name]. */
export function addAreas(id, ...areas) {
  const taken = new Set(operation(id).areas.keys());
  return write(id, ...areas.map(([type, name]) => ({ kind: 'area.add', area: keyFor(name, taken), type, name })));
}

/**
 * Writes that people went into an area, or outside (null). For a worksite, `missing` has to say
 * what each of them lacks: nobody is written into one unless somebody looked at the equipment.
 * Whoever lacks something stays where they are, and that is written down instead.
 */
export function pass(id, people, to, missing) {
  const op = operation(id);
  const site = op.areas.get(to)?.type === 'site';
  if (site && !missing) throw new Error('nobody looked at the equipment');
  return write(id, ...people.map((person) => op.people.get(person)).filter((person) => person && person.place !== to).map((person) => {
    const lacks = missing?.get(person.id) ?? [];
    return lacks.length ? { kind: 'gear', person: person.id, to, missing: lacks }
      : { kind: 'move', person: person.id, from: person.place, to, ...(site && { gear: GEAR }) };
  }));
}

/** Takes back one entry of the gate log. Both stay in the list. */
export const undo = (id, { lines }) => write(id, ...lines.map((line) => ({ kind: 'undo', of: line.ref })));
