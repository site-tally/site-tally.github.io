// Small helpers for building screens. Text always goes in as text, never as HTML.

import { t } from './i18n.js';

/** Children may be nested lists and may hold nothing (null, undefined, false). */
export const present = (children) => children.flat(Infinity)
  .filter((c) => c !== null && c !== undefined && c !== false);

export function h(tag, attributes = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else if (key === 'value') el.value = value;
    else el.setAttribute(key, value === true ? '' : value);
  }
  el.append(...present(children));
  return el;
}

const SHAPES = {
  back: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  dots: 'M5.5 12h.01M12 12h.01M18.5 12h.01',
  menu: 'M12 5.5v.01M12 12v.01M12 18.5v.01',
  share: 'M12 15V3M8 6.5L12 3l4 3.5M7.5 10H5.5v11h13V10h-2',
  addbox: 'M12 8v8M8 12h8M4 6a2 2 0 012-2h12a2 2 0 012 2v12a2 2 0 01-2 2H6a2 2 0 01-2-2z',
  check: 'M4.5 12.5l5 5 10-11',
  tally: 'M6 5v14M10 5v14M14 5v14M18 5v14M3 16L21 8',
};
export function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('class', `icon icon-${name}`);
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', SHAPES[name]);
  svg.append(path);
  return svg;
}

let toastTimer;
export function toast(text, ms = 2500) {
  const el = document.getElementById('toast');
  el.textContent = text;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), ms);
}

/** Runs something that writes. If it fails, says so until something is saved again: paper is the fallback. */
export async function saving(work) {
  const alarm = document.getElementById('alarm');
  try {
    await work();
    alarm.replaceChildren();
    return true;
  } catch (error) {
    console.error(error);
    alarm.replaceChildren(h('p', {}, t('save.failed')));
    return false;
  }
}

/** Keeps a second tap from doing the same thing twice while the first is being written. */
export function once(work) {
  let running = false;
  return async (event) => {
    event?.preventDefault();
    if (running) return;
    running = true;
    try { await work(event); } finally { running = false; }
  };
}

/** Asks before something that cannot be undone, or for one line of text. Resolves to the answer, or null. */
export function ask({ title, note, yes, danger, value }) {
  return new Promise((resolve) => {
    const input = value !== undefined && field({ value, 'aria-labelledby': 'ask-title' });
    const dialog = h('dialog', { 'aria-labelledby': 'ask-title', onclose: () => { dialog.remove(); resolve(null); } },
      h('form', { method: 'dialog', onsubmit: () => resolve(input ? input.value.trim() : true) },
        h('h2', { id: 'ask-title' }, title), note && h('p', {}, note), input,
        h('div', { class: 'buttons' },
          h('button', { type: 'button', onclick: () => dialog.close() }, t('cancel')),
          h('button', { class: danger ? 'danger' : 'main' }, yes))));
    document.body.append(dialog);
    dialog.showModal();
  });
}

/** A text field. Suggestions and spell checking are off: some browsers send the text away for them. */
export const field = (attributes) => h('input', {
  maxlength: 60, autocomplete: 'off', spellcheck: 'false', autocapitalize: 'words', enterkeyhint: 'done', ...attributes,
});

export const error = (id) => h('p', { class: 'error', id, role: 'alert' });
