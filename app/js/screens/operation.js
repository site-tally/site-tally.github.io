import { ask, error, field, h, once, saving } from '../ui.js';
import { moment, t, today } from '../i18n.js';
import * as store from '../store.js';
import { whichGate } from './areas.js';
import { board } from './board.js';
import { addButtons } from './team.js';

const own = (op) => [...op.people.values()].filter((p) => p.role !== 'guest');
export const state = (op) => h('span', { class: op.finished ? 'state' : 'state on' }, t(op.finished ? 'op.finished' : 'op.running'));

export function newOperation({ replace }) {
  const earlier = store.operations().filter((op) => own(op).length);
  const name = field({ id: 'name', value: `${today()} `, 'aria-describedby': 'name-error' });
  const wrong = error('name-error');
  const roster = h('select', { id: 'roster' }, h('option', { value: '' }, t('op.roster.empty')),
    earlier.map((op) => h('option', { value: op.id }, t('op.roster.copy', { name: op.name, n: own(op).length }))));
  const create = once(async () => {
    if (!name.value.trim()) {
      wrong.textContent = t('op.name.missing');
      name.focus();
      return;
    }
    let id;
    const people = roster.value ? own(store.operation(roster.value)) : [];
    if (!await saving(async () => { id = await store.create(name.value.trim(), people); })) return;
    navigator.storage?.persist?.(); // asks the browser not to clear the records when space runs out
    replace(`#/op/${id}`);
  });
  return {
    title: t('home.new'),
    back: '#/',
    focus: () => { name.focus(); name.setSelectionRange(name.value.length, name.value.length); },
    body: h('form', { onsubmit: create },
      h('label', { for: 'name' }, t('op.name')), name, wrong, h('p', { class: 'quiet' }, t('op.example')),
      earlier.length > 0 && [h('label', { for: 'roster' }, t('op.roster')), roster],
      h('button', { class: 'main' }, t('op.create'))),
  };
}

/** The main screen: who is where. */
export function operation(app, id) {
  const { draw, up } = app;
  const op = store.operation(id);
  if (!op) return null;

  /** A button that writes one event, after asking if there is something to ask. */
  const change = (label, look, question, event) => h('button', {
    class: look, onclick: once(async () => {
      const answer = !question || await ask(question);
      if (answer && await saving(() => store.write(id, event(answer)))) draw();
    }),
  }, label);
  const end = once(async () => {
    const inside = [...op.people.values()].filter((person) => op.areas.get(person.place)?.type === 'site');
    if (inside.length) {
      await ask({ title: t('op.end.inside', { n: inside.length }), note: `${inside.map((person) => person.name).join(', ')}. ${t('board.first')}`, no: false });
    } else if (await ask({ title: t('op.end.ask', { name: op.name }), note: t('op.end.note'), yes: t('op.end.yes') })
      && await saving(() => store.write(id, { kind: 'op.end' }))) draw();
  });
  const remove = once(async () => {
    const question = { title: t('op.delete.ask', { name: op.name }), note: t('op.delete.note', { n: op.people.size }), yes: t('op.delete.yes'), danger: true };
    if (await ask(question) && await saving(() => store.removeOperation(id))) up();
  });
  const showsBoard = op.finished || (op.areas.size > 0 && op.people.size > 0);
  const link = (path, ...text) => h('a', { class: 'button', href: `#/op/${id}/${path}` }, text);

  return {
    title: op.name,
    back: '#/',
    live: true,
    wide: showsBoard,
    body: [
      op.finished && [h('p', { class: 'line' }, state(op), h('span', { class: 'quiet' }, `${moment(op.created)} – ${moment(op.finished)}`)),
        h('p', {}, t('op.over'))],
      showsBoard && h('nav', { class: 'buttons' }, !op.finished && link('add', t('op.add')), link('team', t('op.roster'), ' ', op.people.size), link('log', t('passes.title'))),
      showsBoard ? board(op, app) : op.areas.size ? [h('p', {}, t('op.nobody')), addButtons(op)] : whichGate(op, draw),
      h('footer', {}, op.finished ? [
        change(t('op.open'), '', null, () => ({ kind: 'op.open' })),
        h('button', { class: 'plain bad', onclick: remove }, t('op.delete')),
      ] : [
        op.areas.size > 0 && h('a', { class: 'button plain', href: `#/op/${id}/areas` }, t('areas.title')),
        change(t('op.rename'), 'plain', { title: t('op.name'), yes: t('save'), value: op.name }, (name) => ({ kind: 'op.name', name })),
        h('button', { class: 'plain', onclick: end }, t('op.end')),
      ]),
    ],
  };
}
