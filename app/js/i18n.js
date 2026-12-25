// All text comes from locales/. English follows in version 07.

import tr from '../locales/tr.js';

const TEXTS = { tr };
const language = 'tr';

export function t(key, values = {}) {
  const text = TEXTS[language][key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name] ?? '');
}

const written = (options) => new Intl.DateTimeFormat(language, options);
const DAY = written({ day: 'numeric', month: 'long' });
const AT_THE_SITE = Object.fromEntries(Object.entries({
  moment: { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' },
  clock: { hour: '2-digit', minute: '2-digit' },
  day: { day: 'numeric', month: 'long', weekday: 'long' },
}).map(([name, options]) => {
  const format = written({ ...options, timeZone: 'UTC' });
  return [name, (event) => format.format(event.at + event.tz * 60000)];
}));

/** When an event was written, by the clock at the site and not by this device's present time zone. */
export const { moment, clock, day } = AT_THE_SITE;
/** The clock is enough for something of today. */
export const since = (event) => (day(event) === day({ ...event, at: Date.now() }) ? clock(event) : moment(event));
export const today = () => DAY.format(new Date());
