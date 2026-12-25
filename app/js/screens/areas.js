import { ask, h, icon, once, saving } from '../ui.js';
import { t } from '../i18n.js';
import { fold } from '../roster.js';
import * as store from '../store.js';

const LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const inUse = (op) => [...op.areas.values()].filter((area) => !area.removed);
/** "Enkaz A", then "Enkaz B". Letters of areas that were taken off the board are not used again. */
const nextSite = (op) => t('area.site', { letter: LETTERS[[...op.areas.values()].filter((area) => area.type === 'site').length] ?? '' }).trim();

/** The first thing to say about an operation. Whoever keeps one gate sees only that one, as on paper. */
export function whichGate(op, draw) {
  const button = (key, ...types) => h('button', {
    onclick: once(async () => {
      if (await saving(() => store.addAreas(op.id, ...types.map((type) => [type, type === 'site' ? nextSite(op) : t('area.camp')])))) draw();
    }),
  }, types.map(icon), t(key));
  return h('section', { class: 'card' }, h('h2', {}, t('gate.which')), h('p', {}, t('gate.why')),
    button('area.camp', 'camp'), button('gate.site', 'site'), button('gate.both', 'camp', 'site'));
}

/** Adding, renaming and taking away areas. */
export function areas({ draw }, id) {
  const op = store.operation(id);
  if (!op || op.finished) return null;
  const list = inUse(op);

  /** Asks for a name that no other area has. */
  async function name(title, value, area) {
    const given = await ask({ title, value, yes: t('save'), maxlength: 24 });
    if (!given) return null;
    if (!list.some((other) => other !== area && fold(other.name) === fold(given))) return given;
    await ask({ title: t('area.same', { name: given }), no: false });
    return null;
  }
  const add = (type, title, value) => once(async () => {
    const given = await name(title, value);
    if (given && await saving(() => store.addAreas(id, [type, given]))) draw();
  });
  const rename = (area) => once(async () => {
    const given = await name(t('area.name'), area.name, area);
    if (given && given !== area.name && await saving(() => store.write(id, { kind: 'area.name', area: area.id, name: given }))) draw();
  });
  const remove = (area) => once(async () => {
    const inside = [...op.people.values()].filter((person) => person.place === area.id);
    if (inside.length) {
      await ask({ title: t('area.occupied', { name: area.name, n: inside.length }), note: t('board.first'), no: false });
    } else if (await ask({ title: t('area.remove.ask', { name: area.name }), note: t('area.remove.note'), yes: t('area.remove') })
      && await saving(() => store.write(id, { kind: 'area.remove', area: area.id }))) draw();
  });

  return {
    title: t('areas.title'),
    back: `#/op/${id}`,
    live: true,
    body: [
      h('ul', { class: 'card' }, list.map((area) => h('li', { class: 'row area' }, icon(area.type), h('span', { class: 'name' }, area.name),
        h('button', { class: 'plain', onclick: rename(area) }, t('area.rename')),
        h('button', { class: 'plain bad', onclick: remove(area) }, t('area.remove'))))),
      h('button', { onclick: add('site', t('area.site.add'), nextSite(op)) }, icon('site'), t('area.site.add')),
      !list.some((area) => area.type === 'camp') && h('button', { onclick: add('camp', t('area.camp.add'), t('area.camp')) }, icon('camp'), t('area.camp.add')),
    ],
  };
}
