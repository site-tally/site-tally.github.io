import { deliberate, h, icon, once, saving } from '../ui.js';
import { clock, since, t } from '../i18n.js';
import { draggable } from '../drag.js';
import { boxes } from '../log.js';
import { byName } from '../roster.js';
import * as store from '../store.js';
import { lacks, lookAtGear } from './gear.js';
import { said } from './passes.js';

const picked = new Set(); // the people chosen on the board, until they have moved or the screen is left

const nameOf = (box) => box.name ?? t('area.out');
/** On a worksite those who have been there longest come first, and a team that went in together stays together. */
const order = (box) => (box.type === 'site' ? (a, b) => a.since.at - b.since.at || byName(a, b) : byName);
export const several = (names) => (names.length > 2 ? t('people.more', { name: names[0], n: names.length - 1 }) : names.join(', '));

/** The areas as boxes with the people in them. People move by a tap on them and one on the place, or by being dragged there. */
export function board(op, { moved, draw }) {
  if (moved) picked.clear();
  for (const id of picked) if (!op.people.has(id)) picked.delete(id);
  const all = boxes(op).map((box) => ({ ...box, people: box.people.sort(order(box)) }));
  const chips = new Map();
  const bar = h('div', { id: 'gate' });

  const pick = (...people) => {
    const on = !people.every((id) => picked.has(id));
    for (const id of people) if (on) picked.add(id); else picked.delete(id);
    show();
  };
  const forget = () => { picked.clear(); show(); };

  /** Resolves when it is written, or when it turned out that nobody goes anywhere. */
  const go = once(async (to) => {
    const area = op.areas.get(to);
    const people = [...picked].map((id) => op.people.get(id)).filter((person) => person.place !== to);
    const missing = area?.type === 'site' && people.length ? await lookAtGear(area, people) : undefined;
    if (missing === null || !people.length) return;
    if (await saving(() => store.pass(op.id, people.map((person) => person.id), to, missing))) {
      picked.clear();
      draw();
    }
  });

  function chip(person) {
    const button = h(op.finished ? 'div' : 'button', { class: 'chip', onclick: op.finished ? null : () => pick(person.id) },
      h('span', { class: 'name' }, person.name),
      h('span', { class: 'quiet' }, `${person.since ? since(person.since) : '--:--'} · ${t(`role.${person.role}`)}`),
      person.missing.length > 0 && h('span', { class: 'bad' }, lacks(person.missing)));
    button.dataset.person = person.id;
    chips.set(person.id, button);
    return button;
  }

  const box = (area) => h('section', { class: `box ${area.type}`, 'data-to': area.id ?? '' },
    h('div', { class: 'head' }, icon(area.type), h('h2', {}, nameOf(area)), h('strong', {}, area.people.length),
      !op.finished && area.people.length > 1 && h('button', { class: 'plain', onclick: () => pick(...area.people.map((person) => person.id)) }, t('board.all'))),
    area.people.length ? h('div', { class: 'chips' }, area.people.map(chip)) : h('p', { class: 'quiet' }, t('board.empty')));

  /** The lower edge: where to, as long as somebody is chosen; otherwise the last entry, which can be taken back. */
  function show() {
    for (const [id, button] of chips) button.setAttribute('aria-pressed', picked.has(id));
    const people = [...picked].map((id) => op.people.get(id));
    const last = op.passes[op.passes.length - 1];
    bar.replaceChildren(...(people.length ? [
      h('div', { class: 'line' }, h('p', { role: 'status' }, t('board.where', { who: people.length > 1 ? t('op.people', { n: people.length }) : people[0].name })),
        h('button', { class: 'plain', onclick: forget }, t('cancel'))),
      h('div', { class: 'buttons' }, all.filter((area) => people.some((person) => person.place !== area.id))
        .map((area) => h('button', { class: 'main', 'data-to': area.id ?? '', onclick: deliberate(() => go(area.id)) }, icon(area.type), area.name ?? t('area.outside')))),
    ] : last ? [
      h('div', { class: 'line' }, h('p', { role: 'status' }, clock(last), last.undone && ` ${t('pass.undone')}`,
        said(last).map(({ what, who }) => h('span', { class: last.undone ? 'entry undone' : 'entry' }, `${what}: ${several(who.map((line) => line.name))}`))),
        !last.undone && h('button', { onclick: deliberate(once(async () => { if (await saving(() => store.undo(op.id, last))) draw(); })) }, icon('undo'), t('pass.undo'))),
    ] : [h('p', {}, t('board.how'))]));
  }

  const root = h('div', { class: 'board' }, all.map(box));
  if (op.finished) return root;
  let alone; // the person in the hand was not among the chosen ones
  draggable(root, '.chip', {
    lift({ dataset: { person } }) {
      alone = !picked.has(person);
      if (alone) picked.clear();
      picked.add(person);
      show();
      return several([...picked].map((id) => op.people.get(id).name));
    },
    tap({ dataset: { person } }) {
      if (!alone) picked.delete(person);
      show();
    },
    async drop(_, target) {
      if (target) await go(target.dataset.to || null);
      if (alone) forget();
    },
  });
  show();
  return [root, bar];
}
