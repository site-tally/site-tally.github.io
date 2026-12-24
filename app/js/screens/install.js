import { h, icon, toast } from '../ui.js';
import { t } from '../i18n.js';
import { download, install, platform } from '../install.js';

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
    [line(t('android.cancel'), hit(t('android.anyway')))],
    [line(t('android.cancel'), hit(t('android.settings'))), line(t('android.allow'), h('span', { class: 'switch' }))],
    [line(t('android.cancel'), hit(t('install.button')))],
  ],
  inapp: () => [[line(h('span', { class: 'address' }, location.host), hit(icon('menu')))], [line(hit(t('install.download')))]],
};
const HOW_MANY = { ios: 3, android: 3, inapp: 2, mac: 2, windows: 3, linux: 2, browser: 2 };

function steps() {
  const pictures = PICTURES[platform]?.() ?? [];
  return h('ol', { class: 'steps' }, Array.from({ length: HOW_MANY[platform] }, (_, i) => h('li', {},
    t(`install.${platform}.${i + 1}`), pictures[i] && h('div', { class: 'picture', 'aria-hidden': 'true' }, pictures[i]))));
}

/** The first thing a visitor sees: what to press, and what comes after it. */
function build() {
  const how = h('div', { 'aria-live': 'polite' });
  if (platform !== 'browser') how.append(steps(), h('p', {}, t(`install.${platform}.note`)));
  const button = platform === 'browser' ? dialog(how) : download && h('a', { class: 'button main', href: download }, t('install.download'));
  return h('section', { class: 'card install' },
    h('h2', {}, t('install.card')), h('p', {}, t('install.why')), button, how);
}

/** A button for the browser's own dialog. Where there turns out to be none, the steps appear. */
function dialog(how) {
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
  return button;
}

let card; // one for the whole visit: the screen may be drawn again while somebody waits for an answer
export const installCard = () => { card ??= build(); return card; };

window.addEventListener('appinstalled', () => {
  toast(t('install.done'), 8000);
  installCard().replaceChildren(h('h2', {}, t('install.done')));
});
