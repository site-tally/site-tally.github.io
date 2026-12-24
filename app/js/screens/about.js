import { BUILD, REPO, VERSION } from '../config.js';
import { ask, h, toast } from '../ui.js';
import { t } from '../i18n.js';
import { browser, installed } from '../install.js';
import * as store from '../store.js';
import * as updates from '../updates.js';

/** What to look at when the app is tried on a new phone. It holds no names, so it can be sent. */
export function about() {
  const kept = h('dd', {}, '…');
  const facts = h('dl', { class: 'card' }, [
    [t('about.version'), `${VERSION} · ${BUILD}`],
    [t('about.installed'), t(installed() ? 'about.installed.yes' : 'about.installed.no')],
    [t('about.offline'), t(!updates.supported ? 'about.offline.never' : updates.ready() ? 'about.offline.yes' : 'about.offline.no')],
    [t('about.kept'), kept],
    [t('about.records'), t('about.records.count', store.size())],
    [t('about.browser'), browser()],
  ].map(([name, value]) => h('div', {}, h('dt', {}, name), value === kept ? kept : h('dd', {}, value))));
  (navigator.storage?.persisted?.() ?? Promise.resolve(false))
    .then((yes) => { kept.textContent = t(yes ? 'about.kept.yes' : 'about.kept.no'); });
  const copy = async () => {
    const text = [...facts.children].map((fact) => [...fact.children].map((x) => x.textContent).join(': ')).join('\n');
    if (await navigator.clipboard?.writeText(text).then(() => true, () => false)) toast(t('about.copied'));
    else await ask({ title: t('about.copy'), yes: t('ok'), value: text });
  };
  return {
    title: t('about.title'),
    back: '#/',
    live: true,
    body: [
      facts,
      h('button', { onclick: copy }, t('about.copy')),
      h('p', { class: 'quiet' }, t('about.clearing')),
      h('p', {}, h('a', { href: REPO, rel: 'noopener', target: '_blank' }, t('about.code'))),
    ],
  };
}
