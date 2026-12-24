import { h, icon, toast } from '../ui.js';
import { t } from '../i18n.js';
import { install, platform, separate } from '../install.js';

const hit = (...inside) => h('span', { class: 'hit' }, inside);
const line = (...inside) => h('span', { class: 'line' }, inside);

/** Drawings of what to press; the words next to them say the same. */
const PICTURES = {
  ios: () => [
    [line(hit(icon('share'), t('ios.share'))), line(h('span', { class: 'address' }, location.host), hit(icon('dots')))],
    [line(t('ios.copy')), line(hit(icon('addbox'), t('ios.add')))],
    [line(t('ios.add'), hit(t('ios.ok'))), line(t('ios.open'), h('span', { class: 'switch' }))],
  ],
  android: () => [
    [line(h('span', { class: 'address' }, location.host), hit(icon('menu')))],
    [line(hit(icon('addbox'), t('install.button')))],
    [line(t('cancel'), hit(t('install.button')))],
  ],
  inapp: () => [[line(h('span', { class: 'address' }, location.host), hit(icon('menu')))], [line(hit(t('install.button')))]],
  mac: () => [],
  computer: () => [],
};
const HOW_MANY = { ios: 3, android: 3, inapp: 2, mac: 2, computer: 2 };

function steps() {
  const pictures = PICTURES[platform]();
  return h('ol', { class: 'steps' }, Array.from({ length: HOW_MANY[platform] }, (_, i) => h('li', {},
    t(`install.${platform}.${i + 1}`), pictures[i] && h('div', { class: 'picture', 'aria-hidden': 'true' }, pictures[i]))));
}

/** The first thing a visitor sees: a button, or the steps where a page cannot have such a button. */
function build() {
  const how = h('div', { 'aria-live': 'polite' }, separate && steps(), separate && h('p', {}, t(`install.${platform}.note`)));
  const button = h('button', {
    class: 'main', onclick: async () => {
      button.disabled = true;
      button.textContent = t('install.waiting');
      const outcome = await install().catch(() => null);
      button.disabled = false;
      button.textContent = t('install.button');
      if (outcome === null) how.replaceChildren(h('p', {}, t('install.already')), steps());
    },
  }, t('install.button'));
  return h('section', { class: 'card install' },
    h('h2', {}, t('install.card')), h('p', {}, t('install.why')), !separate && button, how);
}

let card; // one for the whole visit: the screen may be drawn again while somebody waits for an answer
export const installCard = () => { card ??= build(); return card; };

window.addEventListener('appinstalled', () => {
  const text = t(/^(mac|computer)$/.test(platform) ? 'install.done.computer' : 'install.done');
  toast(text, 8000);
  installCard().replaceChildren(h('h2', {}, text));
});
