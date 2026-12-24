// Where the app runs, and what differs there: a browser tab, an installed web page, the
// Android app (android/, which gives the page a bridge called "phone") or the app for
// computers (desktop/).

import { HOME } from './config.js';

const { phone, __TAURI_INTERNALS__: computer } = globalThis;

/** 'android' or 'computer' in an app of its own, which brings its files along; null in a browser. */
export const packaged = phone ? 'android' : computer ? 'computer' : null;

/** A file of the app's own for the second copy of the records (db.js); null in a browser. */
export const file = packaged && {
  read: async () => (phone ? phone.read() : computer.invoke('read')),
  append: async (text) => (phone ? phone.append(text) : computer.invoke('append', { text })),
  replace: async (text) => (phone ? phone.replace(text) : computer.invoke('replace', { text })),
};

/** Whether the text was copied. */
export async function copy(text) {
  if (phone) { phone.copy(text); return true; }
  return await navigator.clipboard?.writeText(text).then(() => true, () => false) ?? false;
}

export const canPaste = Boolean(phone ?? navigator.clipboard?.readText);
/** What the user copied somewhere else. Fails if it may not be read. */
export async function copied() {
  return phone ? phone.copied() : navigator.clipboard.readText();
}

/** Offers the address of the app to other apps. False if there is no menu for that here. */
export async function share(title, text) {
  if (phone) phone.share(`${text} ${address()}`);
  else if (navigator.share) await navigator.share({ title, text, url: address() }).catch(() => {}); // closed without sending
  else return false;
  return true;
}

/** Where others get the app. A copy of the project on another address gives its own. */
export const address = () => (packaged ? HOME : location.origin + location.pathname);
