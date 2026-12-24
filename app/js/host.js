// Where the app runs, and what differs there: a browser tab, an installed web page, the
// Android app (android/, which gives the page a bridge called "phone") or the app for
// computers (desktop/).

import { HOME } from './config.js';

const { phone } = globalThis;

/** 'android' or 'computer' in an app of its own, which brings its files along; null in a browser. */
export const packaged = phone ? 'android' : /^(tauri:|https?:\/\/tauri\.localhost)/.test(location.href) ? 'computer' : null;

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
