// Opening without a connection, and when a new version may take over (see sw.js).

import { BUILD } from './config.js';
import { packaged } from './host.js';

export const supported = !packaged && 'serviceWorker' in navigator;
let registration;
let state = null; // { using, newest } as the worker reports it

function ask(message, patience = 3000) {
  return new Promise((resolve) => {
    if (!registration?.active) return resolve(null);
    const { port1, port2 } = new MessageChannel();
    port1.onmessage = (event) => resolve(event.data);
    setTimeout(resolve, patience, null);
    return registration.active.postMessage(message, [port2]);
  });
}

/** Every file of the version in use is on the device. */
export const ready = () => Boolean(state?.using);
/** The newer version that is downloaded and waits for its turn, if there is one. */
export const newer = () => (state && state.newest !== BUILD ? state.newest : null);

/** Before the first screen. Without a worker the app still works, only not offline. */
export async function check() {
  try {
    registration = supported ? await navigator.serviceWorker.getRegistration() : undefined;
    state = await ask('state', 1000); // the screen waits for this
  } catch (error) {
    console.error(error);
  }
}

/** Moves to the newest version. The page must be loaded again after this. */
export const useNewest = () => ask('use-newest');

/** After the first screen: starts the worker, which also looks for a new version. */
export async function start(onChange) {
  if (!supported) return;
  const refresh = async () => {
    const answer = await ask('started');
    if (answer) { state = answer; onChange(); } // none: that worker was just replaced, and the new one is asked too
  };
  const follow = (worker) => worker?.addEventListener('statechange', () => {
    if (worker.state === 'activated') refresh();
  });
  registration = await navigator.serviceWorker.register('sw.js', { updateViaCache: 'none' });
  follow(registration.installing);
  follow(registration.waiting);
  registration.addEventListener('updatefound', () => follow(registration.installing));
  if (registration.active) await refresh();
}

let lastLook = Date.now();
/** An installed app can stay open for days: looks again when it comes back, twice a day at most. */
export function lookAgain() {
  if (Date.now() - lastLook < 12 * 3600 * 1000) return;
  lastLook = Date.now();
  registration?.update().catch(() => {}); // no connection: next time
}
