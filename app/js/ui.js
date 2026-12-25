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
  site: 'M2.5 20L8 11l3.5 4L16 6l5.5 14z',
  camp: 'M2.5 20L12 4.5 21.5 20zM12 12l-4.5 8h9z',
  out: 'M13 4H5v16h8M9.5 12H21M17 8l4 4-4 4',
  undo: 'M8 4.5L4 9l4 4.5M4 9h10.5a5 5 0 010 10H8',
  helmet: 'M2.5 17.5h19M5 17.5V15a7 7 0 0114 0v2.5M9.5 8.5V13M14.5 8.5V13',
  goggles: 'M2 10h2.5M19.5 10H22M4.5 8h15v5a3 3 0 01-3 3h-1.7L12 13.5 9.2 16H7.5a3 3 0 01-3-3z',
  ears: 'M5 13.5V11.5a7 7 0 0114 0v2M3.5 13.5H7v6H3.5zM17 13.5h3.5v6H17z',
  mask: 'M5.5 9C8 9 9.8 7 12 7s4 2 6.5 2v3.5c0 3.5-3 5.5-6.5 5.5s-6.5-2-6.5-5.5zM5.5 10.5L2.5 9M18.5 10.5l3-1.5M9.5 12.5h5',
  gloves: 'M8 20.5V17l-3.5-4a1.4 1.4 0 012-2L8.5 12.5V5.5a1.25 1.25 0 012.5 0V10 4.5a1.25 1.25 0 012.5 0V10 5.5a1.25 1.25 0 012.5 0V14c0 2-.7 2.5-.7 4v2.5z',
  boots: 'M7.5 3.5H14V11c0 2 1.5 2.5 3.5 3 1.8.5 2.5 1.5 2.5 3.5v2.5H6V16c1-1 1.5-3 1.5-5zM6 17h14',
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
  return async (...given) => {
    given[0]?.preventDefault?.();
    if (running) return;
    running = true;
    try { await work(...given); } finally { running = false; }
  };
}

const taps = [{}, {}]; // where and when the last two were
addEventListener('click', ({ timeStamp, clientX, clientY, detail }) => { taps.unshift({ timeStamp, clientX, clientY, detail }); taps.pop(); }, true);
/** For a button that comes up where another one was: the second half of a double tap does not press it. */
export const deliberate = (work) => (event) => {
  const [now, before] = taps;
  const same = now.detail && now.timeStamp - before.timeStamp < 400 && Math.hypot(now.clientX - before.clientX, now.clientY - before.clientY) < 40;
  if (!same) work(event);
};

/** Shows a question. `build` gets the function to answer with; closed in any other way, the answer is null. */
export function question(build) {
  return new Promise((resolve) => {
    const dialog = h('dialog', { 'aria-labelledby': 'ask-title', onclose: () => { dialog.remove(); resolve(null); } });
    dialog.append(build((answer) => { resolve(answer); dialog.close(); }));
    document.body.append(dialog);
    dialog.showModal();
  });
}

/** Asks before something that cannot be undone, or for one line of text. With `no: false` it only tells something. */
export const ask = ({ title, note, yes = t('ok'), no = true, danger, value, ...limits }) => question((answer) => {
  const input = value !== undefined && field({ value, 'aria-labelledby': 'ask-title', ...limits });
  return h('form', { onsubmit: (event) => { event.preventDefault(); answer(input ? input.value.trim() : true); } },
    h('h2', { id: 'ask-title' }, title), note && h('p', {}, note), input,
    h('div', { class: 'buttons' },
      no && h('button', { type: 'button', onclick: () => answer(null) }, t('cancel')),
      h('button', { class: danger ? 'danger' : 'main' }, yes)));
});

/** A text field. Suggestions and spell checking are off: some browsers send the text away for them. */
export const field = (attributes) => h('input', {
  maxlength: 60, autocomplete: 'off', spellcheck: 'false', autocapitalize: 'words', enterkeyhint: 'done', ...attributes,
});

export const error = (id) => h('p', { class: 'error', id, role: 'alert' });
