// The team list: roles, equipment, comparing names, and reading a list pasted from a message.

export const ROLES = ['search', 'rescue', 'medical', 'logistics', 'management', 'guest'];
/** What everybody wears on a worksite. */
export const GEAR = ['helmet', 'goggles', 'ears', 'mask', 'gloves', 'boots'];

/** For comparing: "AYŞE  ILGAZ" and "Ayşe Ilgaz" are one name, with or without Turkish letters. */
export const fold = (text) => text.toLocaleLowerCase('tr').normalize('NFD').replace(/\p{M}/gu, '')
  .replace(/ı/g, 'i').replace(/\s+/g, ' ').trim();

/** The person who already has this name, if any. */
export const sameName = (people, name, except) => [...people.values()]
  .find((p) => p.id !== except && fold(p.name) === fold(name));

export const byName = (a, b) => a.name.localeCompare(b.name, 'tr');

// ---------------------------------------------------------------- roles in a text

const WORDS = {
  search: ['arama', 'aramaci', 'search'],
  rescue: ['kurtarma', 'kurtarmaci', 'kurtarici', 'rescue'],
  medical: ['medikal', 'medikalci', 'medik', 'saglik', 'saglikci', 'doktor', 'hekim', 'hemsire', 'paramedik', 'att',
    'ilk yardim', 'ilkyardim', 'ilk yardimci', 'ilkyardimci', 'medical', 'medic', 'doctor', 'nurse', 'paramedic'],
  logistics: ['lojistik', 'lojistikci', 'logistics'],
  management: ['yonetim', 'yonetici', 'lider', 'ekip lideri', 'tim lideri', 'takim lideri', 'komuta', 'irtibat',
    'planlama', 'guvenlik', 'emniyet', 'management', 'leader', 'team leader', 'safety'],
  guest: ['misafir', 'ziyaretci', 'konuk', 'gozlemci', 'guest', 'visitor', 'observer'],
};
const ROLE_OF = new Map(Object.entries(WORDS).flatMap(([role, words]) => words.map((w) => [w, role])));
/** These name no single role, so the user is asked. */
const UNCLEAR = /^(arama\W+(ve\W+)?kurtarma\w*|search\W+(and\W+)?rescue|sar|usar|ekip|uye|gonullu|personel|volunteer|member)$/;
const TAIL = / ((ekip |tim |takim )?lideri|ekibi|ekip|grubu|grup|takimi|takim|timi|tim|personeli|birimi|sorumlusu|gorevlisi|uzmani|uyesi|elemani|team|officer|specialist|member)$/;

/** A role, 'unclear', or undefined when the text is not a role at all. */
export function roleOf(text) {
  const word = fold(text).replace(/^\W+|\W+$/g, '');
  const bare = word.replace(TAIL, '');
  if (ROLE_OF.has(word)) return ROLE_OF.get(word);
  if (UNCLEAR.test(word) || UNCLEAR.test(bare)) return 'unclear';
  return ROLE_OF.get(bare) ?? ROLE_OF.get(bare.replace(/(l[ae]r|s)$/, ''));
}

/** A heading over names: "Kurtarma", "Kurtarma ekibi (5)", "Kurtarma 5 kişi", "Kurtarma 5". But "Misafir 1" is a person. */
function headingRole(text, colon) {
  const role = roleOf(text.replace(/[\s-]*(\(\s*\d+[^)]*\)|\d+ ki[sş]i)\s*$/i, ''));
  if (role) return role;
  const counted = roleOf(text.replace(/\s*\d+\s*$/, ''));
  return colon || counted !== 'guest' ? counted : undefined;
}

// ---------------------------------------------------------------- names in a text

/** Single words that are a role right next to a name. Others, like "Sağlık" or "Konuk", are also surnames. */
const BESIDE = /^(arama(ci)?|kurtarma(ci)?|medikal|medik|saglikci|paramedik|hemsire|lojistik(ci)?|yonetim|misafir|ziyaretci|search|rescue|medical|medic|logistics|management|guest|visitor)$/;
const NUMBERED_GUEST = /^(misafir|ziyaretci|guest|visitor) ?\d{1,3}$/;
/** Words of a message that never stand in a name. */
const CHAT = /\b(arkadaslar|merhaba|selamlar|gunaydin|herkese|gelsin|kisi|saat|saati|tarih|toplam|toplanma|bulusma|kadro|kadromuz|kadrosu|liste|listesi|lutfen|tesekkurler)\b/;

function isName(text) {
  if (NUMBERED_GUEST.test(fold(text))) return true;
  const words = text.split(' ');
  // "Yarın sabah görüşürüz" has one capital letter, "Ayşe Nur Örnek" has three
  const sentence = words.length > 2 && /^\p{Lu}/u.test(text) && words.slice(1).every((w) => /^\p{Ll}/u.test(w));
  return /^\p{L}[\p{L}\p{M} .'’-]*$/u.test(text) && text.length <= 60 && words.length <= 5 && !sentence
    && !CHAT.test(fold(text));
}

/** Reads one person: "Ad Soyad", "Ad Soyad - Kurtarma", "Ad Soyad kurtarmacı", "Ad Soyad (misafir) - Kurum". */
function readPerson(text) {
  const parts = text.split(/\t|\||\s[-–—]+\s|[–—:/()[\]]/).flatMap((part) => {
    // "Ad Soyad-Kurtarma", but not a double surname
    const at = part.lastIndexOf('-');
    return at > 0 && !roleOf(part) && roleOf(part.slice(at + 1)) ? [part.slice(0, at), part.slice(at + 1)] : [part];
  }).map((part) => part.replace(/^[\s-]+|[\s-]+$/g, '')).filter(Boolean);

  const roles = new Set(parts.map(roleOf).filter(Boolean));
  if (roles.size > 1) roles.delete('unclear');
  let [name = '', ...more] = parts.filter((part) => !roleOf(part));
  if (!roles.size && NUMBERED_GUEST.test(fold(name))) roles.add('guest');
  // "Ad Soyad ekip lideri", "Kurtarma Ad Soyad"
  const words = name.split(' ');
  for (let n = Math.min(3, words.length - 1); n > 0 && !roles.size; n -= 1) {
    for (const [phrase, others] of [[words.slice(-n), words.slice(0, -n)], [words.slice(0, n), words.slice(n)]]) {
      const role = n > 1 || BESIDE.test(fold(phrase[0])) ? roleOf(phrase.join(' ')) : undefined;
      if (role && !roles.size) {
        roles.add(role);
        name = others.join(' ');
      }
    }
  }
  return { name, roles, more };
}

/** A line without what a messenger puts around it (sender, bullets, numbers, emoji, bold marks) and without telephone numbers. */
const tidy = (line) => line.replace(/^\s*(\[[^\]]*\d[:.]\d\d[^\]]*\]|\d+[./]\d+[./]\d+,? \d+:\d\d -)[^:]*:/, '')
  .replace(/[\p{Extended_Pictographic}\u200d\ufe0f\u20e3\u200e\u200f\u2060*_~•·▪◦●✓✔]/gu, ' ')
  .replace(/\+?\d[\d ().-]{5,}\d/g, ' ')
  .replace(/^\s*[-–—>]+\s*/, '').replace(/^\s*\(?\d{1,3}(\s*[.)\-:]+\s*|\s+)/, '')
  .replace(/ +/g, ' ').trim();

/**
 * Reads a pasted list. A person's role is null when the text does not say it, or not clearly.
 * Whatever is not understood is in `skipped`: nobody may drop out of the list unseen.
 */
export function readList(text) {
  const people = [];
  const skipped = [];
  let heading; // the role written above a group of names
  let used = false; // whether a name has been read under it

  for (const raw of text.split(/\r?\n/)) {
    const line = tidy(raw);
    if (!raw.trim() && used) heading = undefined;
    if (!line) continue;

    let title = headingRole(line.replace(/:$/, ''), line.endsWith(':'));
    if (title || line.endsWith(':')) {
      if (!title) skipped.push(line);
      heading = title;
      used = false;
      continue;
    }

    // "Kurtarma: Ad Soyad, Ad Soyad", "Kurtarma - Ad Soyad", "Şoför: Ad Soyad"
    const [, before, mark, after] = line.match(/^(.+?)(:|\s[-–—]\s|\t)(.+)$/) ?? [];
    title = before && headingRole(before, mark === ':');
    const label = !title && mark === ':' && /\S \S/.test(after) && !roleOf(after) && isName(after.trim().split(/ ?[,;(]/)[0]);
    const found = [];
    if (label) skipped.push(before);
    for (const item of (title || label ? after : line).split(/[,;]| ve | & /).map((part) => part.trim()).filter(Boolean)) {
      const { name, roles, more } = readPerson(item);
      if (!name && roles.size && found.length) {
        for (const person of found) if (!person.roles.size) person.roles = roles; // "Ad Soyad, Kurtarma"
      } else if (isName(name)) {
        found.push({ name, roles, more });
      } else {
        skipped.push(item);
      }
    }
    for (const { name, roles, more } of found) {
      const [said] = roles.size ? (roles.size === 1 ? roles : []) : [title || heading];
      const role = said && said !== 'unclear' ? said : null;
      people.push({ name, role, org: role === 'guest' ? more.join(', ') : '' });
      if (role !== 'guest') skipped.push(...more);
      used = true;
    }
  }
  return { people, skipped };
}
