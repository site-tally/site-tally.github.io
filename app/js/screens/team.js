import { h, icon } from '../ui.js';
import { t } from '../i18n.js';
import { ROLES, byName } from '../roster.js';
import * as store from '../store.js';

export const addButtons = (op) => h('div', { class: 'buttons' },
  h('a', { class: op.people.size ? 'button' : 'button main', href: `#/op/${op.id}/add` }, t('op.add')),
  h('a', { class: 'button', href: `#/op/${op.id}/paste` }, t('op.paste')));

function row(op, person) {
  const inside = h('span', { class: 'name' }, person.name, person.org && h('span', { class: 'quiet' }, person.org));
  return h('li', {}, op.finished ? h('div', { class: 'row' }, inside)
    : h('a', { class: 'row', href: `#/op/${op.id}/person/${person.ref}` }, inside, icon('next')));
}

/** The team list, by role. */
export function team(app, id) {
  const op = store.operation(id);
  if (!op) return null;
  const people = [...op.people.values()].sort(byName);
  return {
    title: t('op.roster'),
    back: `#/op/${id}`,
    live: true,
    body: [
      !op.finished && addButtons(op),
      h('h2', { class: 'part' }, op.name, h('span', { class: 'count' }, t('op.people', { n: people.length }))),
      !people.length && h('p', { class: 'quiet' }, t('op.nobody')),
      ROLES.map((role) => [role, people.filter((p) => p.role === role)]).map(([role, group]) => group.length > 0 && [
        h('h3', {}, t(`role.${role}`), h('span', { class: 'count' }, group.length)),
        h('ul', { class: 'card' }, group.map((p) => row(op, p)))]),
    ],
  };
}
