import { h } from '../ui.js';
import { clock, day, t } from '../i18n.js';
import * as store from '../store.js';
import { lacks } from './gear.js';

/** One entry of the gate log in words: [{ what, who }]. People may have come from different places. */
export function said({ lines }) {
  const groups = new Map();
  for (const line of lines) {
    const { kind, from, to } = line;
    const what = kind === 'gear' ? t('pass.refused', { area: to }) : from && to ? t('pass.over', { from, to })
      : to ? t('pass.in', { area: to }) : t('pass.out', { area: from });
    groups.set(what, [...groups.get(what) ?? [], line]);
  }
  return [...groups].map(([what, who]) => ({ what, who }));
}

const entry = (pass) => h('li', { class: pass.undone && 'undone' }, h('time', {}, clock(pass)), h('div', {},
  said(pass).map(({ what, who }) => h('p', {}, h('strong', {}, what), who[0].gear && `, ${t('gear.complete')}`,
    who.map(({ name, role, missing }) => h('span', {}, `${name} (${t(`role.${role}`)})${missing.length ? `, ${lacks(missing)}` : ''}`)))),
  pass.undone && h('p', { class: 'note' }, t('pass.undone.at', { time: clock(pass.undone) }))));

/** The gate log, the newest entry first. */
export function passes(app, id) {
  const op = store.operation(id);
  if (!op) return null;
  const days = new Map();
  for (const pass of op.passes.reverse()) days.set(day(pass), [...days.get(day(pass)) ?? [], pass]);
  return {
    title: t('passes.title'),
    back: `#/op/${id}`,
    live: true,
    body: [
      !days.size && h('p', { class: 'quiet' }, t('passes.none')),
      [...days].map(([name, list]) => [h('h2', { class: 'part' }, name), h('ul', { class: 'card log' }, list.map(entry))]),
    ],
  };
}
