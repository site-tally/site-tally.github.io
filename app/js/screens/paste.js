import { h, once, saving, toast } from '../ui.js';
import { t } from '../i18n.js';
import { ROLES, fold, readList, sameName } from '../roster.js';
import { canPaste, copied } from '../host.js';
import * as store from '../store.js';

const LEAVE = 'leave'; // chosen instead of a role: do not add this one

/** Paste, look at what was read, settle what is not clear, add. Nothing is added unseen. */
export function pasteList({ up }, id) {
  const op = store.operation(id);
  if (!op || op.finished) return null;
  const chosen = new Map(); // folded name → what was picked here; it stays while the text is edited
  const text = h('textarea', { id: 'message', rows: 7, placeholder: t('paste.example'), spellcheck: 'false', autocomplete: 'off', oninput: show });
  const result = h('div', { id: 'result' });

  /** Everybody in the text, with what stands in the way of adding them. */
  function read() {
    const { people, skipped } = readList(text.value);
    const seen = new Set();
    const list = people.map((person) => {
      const key = fold(person.name);
      const why = sameName(op.people, person.name) ? 'paste.known' : seen.has(key) ? 'paste.twice' : null;
      seen.add(key);
      return { ...person, key, why, role: chosen.get(key) ?? person.role };
    });
    const ready = list.filter((p) => !p.why && p.role !== LEAVE);
    return { list, skipped, ready, open: ready.filter((p) => !p.role) };
  }

  /** The roles for some of the people. */
  const pick = (label, people, more = []) => h('select', {
    'aria-label': label,
    onchange: (e) => { people.forEach((p) => chosen.set(p.key, e.target.value || null)); show(); },
  }, ['', ...ROLES, ...more].map((value) => h('option', { value, selected: people.length === 1 && value === (people[0].role ?? '') },
    t(value === '' ? 'paste.role.pick' : value === LEAVE ? 'paste.leave' : `role.${value}`))));

  function row(p) {
    const label = t('paste.role', { name: p.name });
    return h('li', { class: p.why || p.role === LEAVE ? 'row off' : p.role ? 'row' : 'row open' },
      h('span', { class: 'name' }, p.name, (p.why || p.org) && h('span', { class: 'quiet' }, p.why ? t(p.why) : p.org)),
      !p.why && pick(label, [p], [LEAVE]));
  }

  function show() {
    const held = document.activeElement?.getAttribute('aria-label');
    const { list, skipped, ready, open } = read();
    result.replaceChildren(...(text.value.trim() ? [
      h('h2', { class: 'part' }, t('paste.found'), h('span', { class: 'count' }, t('op.people', { n: list.length }))),
      h('div', { id: 'unclear', class: 'warn', hidden: !open.length }, h('p', {}, t('paste.role.missing', { n: open.length })),
        open.length > 1 ? h('label', {}, t('paste.role.all'), pick(t('paste.role.all'), open)) : ''),
      list.length ? h('ul', { class: 'card' }, list.map(row)) : h('p', {}, t('paste.none')),
      h('div', { class: 'warn', hidden: !skipped.length }, h('p', {}, t('paste.skipped')),
        h('ul', {}, skipped.map((line) => h('li', {}, line)))),
      h('button', { class: 'main', hidden: !ready.length, onclick: add }, t('paste.add', { n: ready.length })),
    ] : []));
    if (held) [...result.querySelectorAll('select')].find((s) => s.getAttribute('aria-label') === held)?.focus();
  }

  const add = once(async () => {
    const { ready, open } = read();
    if (open.length) {
      result.querySelector('.open select').focus();
    } else if (await saving(() => store.addPeople(id, ready))) {
      toast(t('paste.added', { n: ready.length }));
      up();
    }
  });

  const fromClipboard = async () => {
    try {
      text.value = await copied();
      show();
    } catch {
      toast(t('paste.denied'), 5000);
      text.focus();
    }
  };

  return {
    title: t('paste.title'),
    back: `#/op/${id}`,
    body: [
      canPaste && h('button', { onclick: fromClipboard }, t('paste.button')),
      h('label', { for: 'message' }, t('paste.label')), text, result,
    ],
  };
}
