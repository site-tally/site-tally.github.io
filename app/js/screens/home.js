import { NAME, VERSION } from '../config.js';
import { ask, h, icon, once, toast } from '../ui.js';
import { moment, t } from '../i18n.js';
import { installed, separate } from '../install.js';
import * as store from '../store.js';
import * as updates from '../updates.js';
import { installCard } from './install.js';
import { state } from './operation.js';

let justTry = false; // where the installed app would not see these records: go on without installing

/** Sends the address of the app, by the phone's own share menu if there is one. */
export async function share() {
  const url = location.origin + location.pathname;
  if (navigator.share) {
    await navigator.share({ title: NAME, text: t('share.text'), url }).catch(() => {}); // closed without sending
  } else if (await navigator.clipboard?.writeText(url).then(() => true, () => false)) toast(t('share.copied'));
  else await ask({ title: t('home.share'), yes: t('ok'), value: url });
}

const card = (op) => h('a', { class: 'card op', href: `#/op/${op.id}` },
  h('span', { class: 'name' }, op.name), state(op),
  h('span', { class: 'quiet' }, t('op.people', { n: op.people.size }), ' · ', moment(op.created)));

export function home({ draw, restart }) {
  const operations = store.operations();
  const inBrowser = !installed();
  const installFirst = inBrowser && separate && !operations.length && !justTry;
  return {
    title: NAME,
    live: true,
    body: [
      updates.newer() && h('section', { class: 'card' },
        h('p', {}, t(store.busy() ? 'update.busy' : 'update.ready')),
        h('button', { onclick: once(restart) }, t('update.now'))),
      inBrowser && installCard(),
      inBrowser && separate && h('p', { class: 'warn' }, t('install.separate')),
      installFirst ? h('button', { class: 'plain', onclick: () => { justTry = true; draw(); } }, t('install.other')) : [
        h('p', { class: 'warn' }, t('home.trial')),
        h('h2', { class: 'part' }, t('home.title')),
        h('a', { class: 'button main', href: '#/new' }, t('home.new')),
        operations.length ? operations.map(card) : h('p', { class: 'quiet' }, t('home.empty')),
      ],
      h('footer', {},
        h('p', { class: 'quiet' }, t('home.where')),
        h('button', { class: 'plain', onclick: share }, icon('share'), t('home.share')),
        h('a', { class: 'button plain', href: '#/about' }, `${t('about.title')} · ${VERSION}`)),
    ],
  };
}
