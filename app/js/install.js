// Getting the app onto a device. Where the browser has an install dialog, one button
// opens it; where it has none (iPhone), the screen shows the steps.

import { packaged } from './host.js';

const agent = navigator.userAgent;

export const installed = () => Boolean(packaged) || matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

export const platform = (() => {
  if (/iPhone|iPad|iPod/.test(agent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)) return 'ios';
  if (/Android/.test(agent)) return /; wv\)/.test(agent) ? 'inapp' : 'android'; // wv: opened inside another app
  return /Macintosh/.test(agent) && /Safari/.test(agent) && !/Chrome|Firefox/.test(agent) ? 'mac' : 'computer';
})();

/** Here the installed app does not see what was recorded in the browser. */
export const separate = platform === 'ios' || platform === 'inapp';

let offer = null; // the browser's own install dialog, once it offers one
let offered = () => {};
window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault();
  offer = event;
  offered();
});

/** Opens the install dialog: 'accepted', 'dismissed', or null when the browser has none. */
export async function install() {
  // The offer may come a moment after the page.
  if (!offer) await new Promise((resolve) => { offered = resolve; setTimeout(resolve, 3000); });
  if (!offer) return null;
  const event = offer;
  offer = null; // it works only once
  await event.prompt();
  return (await event.userChoice).outcome;
}

/** "Chrome 159 · Android": for telling how a trial went. Browsers no longer say which Android it is. */
export function browser() {
  const [, name, version] = [/(SamsungBrowser)\/(\d+)/, /(Edg)\w*\/(\d+)/, /(Firefox|FxiOS)\/(\d+)/, /(Chrome|CriOS)\/(\d+)/,
    /(Version)\/(\d+).* Safari/].map((p) => agent.match(p)).find(Boolean) ?? [null, '?', ''];
  const known = { SamsungBrowser: 'Samsung Internet', Edg: 'Edge', FxiOS: 'Firefox', CriOS: 'Chrome', Version: 'Safari' };
  const system = ['Android', 'iPhone', 'iPad', 'Windows', 'Macintosh', 'CrOS', 'Linux'].find((s) => agent.includes(s));
  return [`${known[name] ?? name} ${version}`, system].filter(Boolean).join(' · ');
}
