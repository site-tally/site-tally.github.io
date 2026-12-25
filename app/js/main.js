import { h, icon, present } from './ui.js';
import { t } from './i18n.js';
import { packaged } from './host.js';
import * as store from './store.js';
import * as updates from './updates.js';
import { about } from './screens/about.js';
import { areas } from './screens/areas.js';
import { home } from './screens/home.js';
import { newOperation, operation } from './screens/operation.js';
import { passes } from './screens/passes.js';
import { pasteList } from './screens/paste.js';
import { addPerson, editPerson } from './screens/person.js';
import { team } from './screens/team.js';

// Addresses and page titles hold no names: a browser keeps both in its history, and
// may copy that to the user's other devices.
const ROUTES = [
  [/^$/, home],
  [/^new$/, newOperation],
  [/^op\/([\w-]+)$/, operation],
  [/^op\/([\w-]+)\/team$/, team],
  [/^op\/([\w-]+)\/log$/, passes],
  [/^op\/([\w-]+)\/areas$/, areas],
  [/^op\/([\w-]+)\/add$/, addPerson],
  [/^op\/([\w-]+)\/paste$/, pasteList],
  [/^op\/([\w-]+)\/person\/([\w-]+)$/, editPerson],
  [/^about$/, about],
];
let screen; // what is on the screen now
let depth = history.state?.depth ?? 0; // how many screens of the app lie behind it
history.replaceState({ depth }, '');

/** What the screens may ask for. */
const app = {
  draw,
  /** Shows another screen in place of this one. */
  replace(path) {
    history.replaceState(history.state, '', path);
    draw({ moved: true });
  },
  /** One level up. A step back where possible, so the arrow and the phone's back button agree. */
  up() {
    if (depth > 0) history.back(); else app.replace(screen.back);
  },
  /** Starts again with the newest version. */
  async restart() {
    await updates.useNewest();
    location.reload();
  },
};

function draw({ moved = false } = {}) {
  const path = location.hash.replace(/^#\/?/, '');
  const [pattern, build] = ROUTES.find(([p]) => p.test(path)) ?? [];
  const next = build?.({ ...app, moved }, ...path.match(pattern).slice(1));
  if (!next) { // a deleted operation, a wrong address
    app.replace('#/');
    return;
  }
  screen = next;
  const title = h('h1', { tabindex: -1 }, screen.title);
  document.getElementById('bar').replaceChildren(screen.back
    ? h('button', { class: 'back', 'aria-label': t('back'), onclick: app.up }, icon('back')) : icon('tally'), title);
  const view = document.getElementById('view');
  view.classList.toggle('wide', Boolean(screen.wide));
  view.replaceChildren(...present([screen.body]));
  if (moved) {
    scrollTo(0, 0);
    if (screen.focus) screen.focus(); else title.focus({ preventScroll: true });
  }
}

let held = false; // a finger is on the screen, or a mouse button is down
let due = false; // something changed in the meantime
let release;

/**
 * Draws again after a change, unless somebody is in the middle of a form. Never under
 * a finger: the tap would be lost, or would land on whatever came in its place.
 */
function redraw() {
  due = held || Boolean(document.querySelector('dialog[open]'));
  if (!due && screen.live) draw();
}

function watchFingers() {
  addEventListener('pointerdown', () => { clearTimeout(release); held = true; }, true);
  const up = () => {
    clearTimeout(release);
    release = setTimeout(() => { held = false; if (due) redraw(); }, 100); // the click comes a moment later
  };
  addEventListener('pointerup', up, true);
  addEventListener('pointercancel', up, true); // it became a scroll
  addEventListener('close', () => setTimeout(() => { if (due) redraw(); }), true); // a question was answered, or not
}

/** Takes a downloaded version at start, before anything is on the screen, if nobody is at a gate. */
async function newVersionFirst() {
  const build = updates.newer();
  if (!build || store.busy() || sessionStorage.getItem('moved-to') === build) return false;
  sessionStorage.setItem('moved-to', build); // once: a move that fails must not go round in circles
  await app.restart();
  return true;
}

async function start() {
  try {
    await Promise.all([store.load(), updates.check()]);
  } catch (error) {
    console.error(error);
    document.getElementById('alarm').append(h('p', {}, t(packaged ? 'start.failed.app' : 'start.failed')));
    document.getElementById('view').replaceChildren();
    return;
  }
  if (await newVersionFirst()) return;
  draw({ moved: true });

  window.addEventListener('hashchange', () => {
    if (!history.state) history.replaceState({ depth: depth + 1 }, '');
    depth = history.state.depth;
    document.querySelector('dialog[open]')?.close();
    draw({ moved: true });
  });
  watchFingers();
  store.onChange(redraw);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return;
    held = false;
    store.load().then(redraw, console.error);
    updates.lookAgain();
  });
  updates.start(redraw).catch(console.error); // no connection on the very first visit
}

start();
