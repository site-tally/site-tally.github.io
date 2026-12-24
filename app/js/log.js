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

/** The state of an operation after the given events, which are in order. */
export function replay(events) {
  const op = { id: events[0]?.op, name: '', created: null, finished: null, last: null, people: new Map() };
  for (const event of events) {
    const { person, name, role, org } = event;
    op.last = event;
    switch (event.kind) {
      case 'op.new': op.name = name; op.created = event; break;
      case 'op.name': op.name = name; break;
      case 'op.end': op.finished = event; break;
      case 'op.open': op.finished = null; break;
      case 'person.add': op.people.set(person, { id: person, ref: `${event.dev}-${event.seq}`, name, role, org }); break;
      case 'person.edit': op.people.set(person, { ...op.people.get(person), name, role, org }); break;
      case 'person.remove': op.people.delete(person); break;
      default: // from a newer version: it stays in the list, unread
    }
  }
  return op;
}
