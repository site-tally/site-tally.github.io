import { ask, error, field, h, once, saving } from '../ui.js';
import { t } from '../i18n.js';
import { ROLES, sameName } from '../roster.js';
import * as store from '../store.js';

/** The fields of one person. read() gives the values, or null after showing what is missing. */
function fields(id, person) {
  const name = field({ id: 'name', value: person?.name ?? '', 'aria-describedby': 'name-error', oninput: () => { nameError.textContent = ''; } });
  const nameError = error('name-error');
  const org = field({ id: 'org', value: person?.org ?? '' });
  const guest = h('div', { hidden: person?.role !== 'guest' }, h('label', { for: 'org' }, t('person.org')), org);
  const role = () => roles.querySelector(':checked')?.value;
  const roles = h('fieldset', { onchange: () => { guest.hidden = role() !== 'guest'; roleError.textContent = ''; } },
    h('legend', {}, t('person.role')),
    h('div', { class: 'choices' }, ROLES.map((value) => h('label', {},
      h('input', { type: 'radio', name: 'role', value, checked: person?.role === value }), h('span', {}, t(`role.${value}`))))));
  const roleError = error('role-error');
  return {
    name,
    body: [h('label', { for: 'name' }, t('person.name')), name, nameError, roles, roleError, guest],
    read() {
      const values = { name: name.value.replace(/\s+/g, ' ').trim(), role: role(), org: org.value.trim() };
      const same = sameName(store.operation(id).people, values.name, person?.id);
      nameError.textContent = !values.name ? t('person.name.missing')
        : same ? t('person.same', { name: same.name, role: t(`role.${same.role}`) }) : '';
      roleError.textContent = values.role ? '' : t('person.role.missing');
      if (nameError.textContent) name.focus();
      else if (roleError.textContent) name.blur(); // the keyboard goes away and the roles can be seen
      return nameError.textContent || roleError.textContent ? null : values;
    },
    clear() { name.value = ''; org.value = ''; name.focus(); },
  };
}

const running = (id) => { const op = store.operation(id); return op && !op.finished ? op : null; };

/** Stays open after each person, with the same role, so that a whole team can be typed in a row. */
export function addPerson({ up }, id) {
  if (!running(id)) return null;
  const form = fields(id);
  const added = h('p', { class: 'added', role: 'status' });
  const add = once(async () => {
    const person = form.read();
    if (!person || !await saving(() => store.addPeople(id, [person]))) return;
    added.textContent = t('person.added', { name: person.name, n: store.operation(id).people.size });
    form.clear();
  });
  return {
    title: t('person.new'),
    back: `#/op/${id}`,
    focus: () => form.name.focus(),
    body: h('form', { onsubmit: add }, added, form.body, h('button', { class: 'main' }, t('person.add')),
      h('button', { type: 'button', class: 'plain', onclick: up }, t('person.done'))),
  };
}

export function editPerson({ up }, id, ref) {
  const person = [...running(id)?.people.values() ?? []].find((p) => p.ref === ref);
  if (!person) return null;
  const form = fields(id, person);
  const save = once(async () => {
    const values = form.read();
    if (!values) return;
    const same = values.name === person.name && values.role === person.role && values.org === (person.org ?? '');
    if (same || await saving(() => store.editPerson(id, person.id, values))) up();
  });
  const remove = once(async () => {
    const { people, areas } = store.operation(id); // where they are now, and not when this screen was opened
    const place = people.get(person.id)?.place ?? null;
    if (place !== null) {
      await ask({ title: t('person.inside', { name: person.name, area: areas.get(place).name }), note: t('board.first'), no: false });
      return;
    }
    const sure = await ask({ title: t('person.remove.ask', { name: person.name }), yes: t('person.remove.yes'), danger: true });
    if (sure && await saving(() => store.write(id, { kind: 'person.remove', person: person.id }))) up();
  });
  return {
    title: t('person.edit'),
    back: `#/op/${id}/team`,
    body: h('form', { onsubmit: save }, form.body, h('button', { class: 'main' }, t('save')),
      h('button', { type: 'button', class: 'plain bad', onclick: remove }, t('person.remove'))),
  };
}
