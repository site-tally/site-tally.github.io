import { ask, error, field, h, icon, once, saving } from '../ui.js';
import { moment, t, today } from '../i18n.js';
import { ROLES, byName } from '../roster.js';
import * as store from '../store.js';

const team = (op) => [...op.people.values()].filter((p) => p.role !== 'guest');
export const state = (op) => h('span', { class: op.finished ? 'state' : 'state on' }, t(op.finished ? 'op.finished' : 'op.running'));

export function newOperation({ replace }) {
  const earlier = store.operations().filter((op) => team(op).length);
  const name = field({ id: 'name', value: `${today()} `, 'aria-describedby': 'name-error' });
  const wrong = error('name-error');
  const roster = h('select', { id: 'roster' }, h('option', { value: '' }, t('op.roster.empty')),
    earlier.map((op) => h('option', { value: op.id }, t('op.roster.copy', { name: op.name, n: team(op).length }))));
  const create = once(async () => {
    if (!name.value.trim()) {
      wrong.textContent = t('op.name.missing');
      name.focus();
      return;
    }
    let id;
    const people = roster.value ? team(store.operation(roster.value)) : [];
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

function personRow(op, person) {
  const inside = h('span', { class: 'name' }, person.name, person.org && h('span', { class: 'quiet' }, person.org));
  return h('li', {}, op.finished ? h('div', { class: 'row' }, inside)
    : h('a', { class: 'row', href: `#/op/${op.id}/person/${person.ref}` }, inside, icon('next')));
}

export function operation({ draw, up }, id) {
  const op = store.operation(id);
  if (!op) return null;
  const people = [...op.people.values()].sort(byName);

  /** A button that writes one event, after asking if there is something to ask. */
  const change = (label, look, question, event) => h('button', {
    class: look, onclick: once(async () => {
      const answer = !question || await ask(question);
      if (answer && await saving(() => store.write(id, event(answer)))) draw();
    }),
  }, label);
  const remove = once(async () => {
    const question = { title: t('op.delete.ask', { name: op.name }), note: t('op.delete.note', { n: people.length }), yes: t('op.delete.yes'), danger: true };
    if (await ask(question) && await saving(() => store.removeOperation(id))) up();
  });

  return {
    title: op.name,
    back: '#/',
    live: true,
    body: [
      h('p', { class: 'line' }, state(op),
        h('span', { class: 'quiet' }, moment(op.created), op.finished && ` – ${moment(op.finished)}`)),
      op.finished ? h('p', {}, t('op.over')) : h('div', { class: 'buttons' },
        h('a', { class: people.length ? 'button' : 'button main', href: `#/op/${id}/add` }, t('op.add')),
        h('a', { class: 'button', href: `#/op/${id}/paste` }, t('op.paste'))),
      h('h2', { class: 'part' }, t('op.roster'), h('span', { class: 'count' }, t('op.people', { n: people.length }))),
      !people.length && h('p', { class: 'quiet' }, t('op.nobody')),
      ROLES.map((role) => [role, people.filter((p) => p.role === role)]).map(([role, group]) => group.length > 0 && [
        h('h3', {}, t(`role.${role}`), h('span', { class: 'count' }, group.length)),
        h('ul', { class: 'card' }, group.map((p) => personRow(op, p)))]),
      h('footer', {}, op.finished ? [
        change(t('op.open'), '', null, () => ({ kind: 'op.open' })),
        h('button', { class: 'plain bad', onclick: remove }, t('op.delete')),
      ] : [
        change(t('op.rename'), 'plain', { title: t('op.name'), yes: t('op.rename.save'), value: op.name }, (name) => ({ kind: 'op.name', name })),
        change(t('op.end'), 'plain', { title: t('op.end.ask', { name: op.name }), note: t('op.end.note'), yes: t('op.end.yes') }, () => ({ kind: 'op.end' })),
      ]),
    ],
  };
}
