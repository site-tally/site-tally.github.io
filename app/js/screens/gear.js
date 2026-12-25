import { deliberate, h, icon, question } from '../ui.js';
import { t } from '../i18n.js';
import { GEAR } from '../roster.js';

/** What somebody lacks, in words. */
export const lacks = (missing) => t('gear.lacks', { gear: missing.map((piece) => t(`gear.${piece}`).toLocaleLowerCase('tr')).join(', ') });

/**
 * Before anybody goes onto a worksite: is the equipment complete? Resolves to what each person
 * lacks, or to null if the question was not answered; then nobody has gone anywhere.
 */
export const lookAtGear = (area, people) => question((answer) => {
  const title = h('h2', { id: 'ask-title' }, t('gear.title', { area: area.name }));
  const no = h('button', { class: 'plain', onclick: () => answer(null) }, t('cancel'));
  const body = h('div', {}, title,
    h('p', { class: 'names' }, people.map((person) => person.name).join(', ')),
    h('ul', { class: 'gear' }, GEAR.map((piece) => h('li', {}, icon(piece), t(`gear.${piece}`)))),
    h('button', { class: 'main', onclick: deliberate(() => answer(new Map())) }, t(people.length > 1 ? 'gear.all' : 'gear.one', { n: people.length })),
    h('button', { onclick: () => body.replaceChildren(title, ...whoLacksWhat(people, answer), no) }, t('gear.some')),
    no);
  return body;
});

function whoLacksWhat(people, answer) {
  const missing = new Map(people.map((person) => [person.id, []]));
  const write = h('button', { class: 'main', onclick: deliberate(() => answer(missing)) });
  const count = () => {
    const staying = [...missing.values()].filter((list) => list.length).length;
    write.disabled = !staying;
    write.textContent = t(!staying ? 'gear.mark' : staying === people.length ? 'gear.nobody' : 'gear.part', { n: people.length - staying, staying });
  };
  const person = ({ id, name }) => {
    const said = h('span', { class: 'bad' });
    const mark = (event) => {
      missing.set(id, [...event.currentTarget.querySelectorAll(':checked')].map((box) => box.value));
      said.textContent = missing.get(id).length ? lacks(missing.get(id)) : '';
      count();
    };
    return h('details', { open: people.length === 1 }, h('summary', {}, h('span', { class: 'name' }, name), said),
      h('div', { class: 'choices three', onchange: mark }, GEAR.map((piece) => h('label', {},
        h('input', { type: 'checkbox', value: piece }), h('span', {}, t(`gear.${piece}`))))));
  };
  count();
  return [h('p', {}, t(people.length > 1 ? 'gear.who' : 'gear.what')), people.map(person), write].flat();
}
