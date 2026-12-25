// An operation is a list of events that only grows. Nothing in it is changed or
// taken out: a correction is one more event. What is true now, or was true at any
// moment, is worked out by reading the list from the start.
//
// event = { op, dev, seq, at, tz, kind, … }
//   op, dev, seq   operation, device, and the event's number on that device; together
//                  they name the event, so the lists of two devices can be joined
//   at             the clock when it was written (ms). Order comes from seq, not from
//                  here: clocks get corrected in the middle of a shift
//   tz             minutes from UTC, so a time keeps reading as it did at the site

const nameOf = ({ dev, seq }) => `${dev}-${seq}`;
const change = (map, id, values) => { if (map.has(id)) Object.assign(map.get(id), values); };

/**
 * The state of an operation after the given events, which are in order.
 *
 * people   id → { id, ref, name, role, org, place, since, missing }
 *            place    the area they were last written into, or null for outside
 *            since    the event that says so, or null if there is none yet
 *            missing  equipment they were turned away for and have not come back with
 * areas    id → { id, name, type: 'camp' or 'site', removed }
 * passes   what was written down at the gates, one entry for each time somebody pressed
 */
export function replay(events) {
  const op = { id: events[0]?.op, name: '', created: null, finished: null, last: null, people: new Map(), areas: new Map(), passes: [] };
  const undone = new Map(events.filter((event) => event.kind === 'undo').map((event) => [event.of, event]));

  for (const event of events) {
    const { person, name, role, org, area, type } = event;
    op.last = event;
    switch (event.kind) {
      case 'op.new': op.name = name; op.created = event; break;
      case 'op.name': op.name = name; break;
      case 'op.end': op.finished = event; break;
      case 'op.open': op.finished = null; break;
      case 'person.add': // again: the same person, wherever they are
        op.people.set(person, { place: null, since: null, missing: [], ...op.people.get(person), id: person, ref: nameOf(event), name, role, org });
        break;
      case 'person.edit': change(op.people, person, { name, role, org }); break;
      case 'person.remove': // not somebody inside, even if that turns out later: an exit can be taken back
        if (op.people.get(person)?.place === null) op.people.delete(person);
        break;
      case 'area.add': op.areas.set(area, { id: area, name, type, removed: false }); break;
      case 'area.name': change(op.areas, area, { name }); break;
      case 'area.remove': change(op.areas, area, { removed: true }); break;
      case 'move': case 'gear': pass(op, event, undone.get(nameOf(event))); break;
      default: // 'undo' was looked at above; others are from a newer version and stay in the list, unread
    }
  }
  return op;
}

/** Somebody went through a gate, or was turned away because equipment was missing. */
function pass(op, event, undone) {
  const { kind, dev, at, tz, from = null, to, gear, missing = [] } = event;
  const person = op.people.get(event.person);
  if (!person) return;
  // An area nobody has heard of is still a place where somebody is.
  if (to !== null && !op.areas.has(to)) op.areas.set(to, { id: to, name: to, type: 'site', removed: true });

  let entry = op.passes[op.passes.length - 1];
  if (entry?.dev !== dev || entry.at !== at) {
    entry = { dev, at, tz, undone, lines: [] };
    op.passes.push(entry);
  }
  entry.lines.push({ kind, ref: nameOf(event), name: person.name, role: person.role, from: op.areas.get(from)?.name, to: op.areas.get(to)?.name, gear, missing });

  if (undone) return; // it stays in the list, and everything is as if it had not happened
  if (kind === 'move') Object.assign(person, { place: to, since: event, missing: [] });
  else person.missing = missing;
}

/**
 * Everybody in exactly one box: worksites, then the camp, then whoever is outside. An area
 * that was taken off the board comes back as long as anybody is in it.
 */
export function boxes(op) {
  const inside = (place) => [...op.people.values()].filter((person) => person.place === place);
  const areas = [...op.areas.values()].map((area) => ({ ...area, people: inside(area.id) }))
    .filter((area) => !area.removed || area.people.length);
  return [...areas.filter((area) => area.type === 'site'), ...areas.filter((area) => area.type !== 'site'),
    { id: null, type: 'out', people: inside(null) }];
}
