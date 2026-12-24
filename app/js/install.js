// Getting the app onto a device. Android, Windows and Linux have an app of their own to
// download. An iPhone, an iPad and a Mac take the page itself, in a few steps; elsewhere
// the browser has a dialog for that, which one button opens.

import { REPO } from './config.js';
import { packaged } from './host.js';

const agent = navigator.userAgent;

export const installed = () => Boolean(packaged) || matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

export const platform = (() => {
  if (/iPhone|iPad|iPod/.test(agent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)) return 'ios';
  if (/Android/.test(agent)) return /; wv\)/.test(agent) ? 'inapp' : 'android'; // wv: opened inside another app
  if (/Macintosh/.test(agent) && /Safari/.test(agent) && !/Chrome|Firefox/.test(agent)) return 'mac';
  if (/Windows/.test(agent)) return 'windows';
  return /Linux/.test(agent) ? 'linux' : 'browser';
})();

/** The app of its own for this device, if there is one. The files keep their names, so this is always the newest. */
export const download = {
  android: `${REPO}/releases/latest/download/site-tally.apk`,
  windows: `${REPO}/releases/latest/download/site-tally-setup.exe`,
  linux: `${REPO}/releases/latest/download/site-tally.flatpak`,
}[platform];

/** Whether the installed app will not see what was recorded in the browser. */
export const separate = platform !== 'browser';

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
