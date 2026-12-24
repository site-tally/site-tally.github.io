// All text comes from locales/. English follows in version 07.

import tr from '../locales/tr.js';

const TEXTS = { tr };
const language = 'tr';

export function t(key, values = {}) {
  const text = TEXTS[language][key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name] ?? '');
}

const written = (options) => new Intl.DateTimeFormat(language, options);
const DAY_AND_TIME = written({ day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'UTC' });
const DAY = written({ day: 'numeric', month: 'long' });

/** When an event was written, by the clock at the site and not by this device's present time zone. */
export const moment = (event) => DAY_AND_TIME.format(event.at + event.tz * 60000);
export const today = () => DAY.format(new Date());
