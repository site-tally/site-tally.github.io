# How it works, and why

## Records

An operation is a list of events that only grows: created, renamed, person
added, person changed, finished. What is true now is worked out by reading the
list from the start (`app/js/log.js`). Three reasons:

- A log kept for safety must show what was known at any moment, including
  mistakes and their corrections.
- Two gates keep two lists. Lists that only grow can be joined later without
  one overwriting the other.
- A newer version can add kinds of events. An older one keeps them unread.

Each event has the device, a number on that device, the clock time and the
offset from UTC. The order comes from the number: clocks get corrected in the
middle of a shift. The offset keeps a record made abroad reading as it did there.

A person's key is made from the name (`Ayşe Ilgaz` and `AYSE ILGAZ` give the same
key), so two phones that read the same message agree on who is who. Two people
with the same name need something to tell them apart, and the app asks for it.

## Saving

`IndexedDB` with strict durability: the app waits until the disk confirms. The
screen says "added" only after that. If it fails, a large message stays at the
top until something is saved again. A pasted list is written whole or not at all.
One test writes without a pause, kills the browser and checks that everything
reported as saved is there.

The first screen waits for the records, however slow the disk is: an empty list
that is not true would be worse than a wait. The app says that it is opening,
and says that it cannot only after ten seconds.

## New versions

The app must not change under somebody who is standing at a gate, and browsers
replace a waiting service worker as soon as the app is closed. So `app/sw.js`
keeps each version's files apart and goes on serving the one in use:

- A new version is downloaded in the background, whole or not at all.
- It is taken at the next start if no operation is running. An operation counts
  as running if it is not finished and had an event in the last 24 hours.
- During an operation the home screen offers it, and the user may take it.
- If a version cannot start, the newest one takes over at the fourth opening.

## Privacy

- The page's security policy allows its own files only, and no connections.
- Browsers keep addresses and page titles in their history and may copy them to
  the user's other devices. So neither ever holds a name.
- Spell checking and suggestions are off in every field, because some browsers
  send the text away for them. Telephone and identity numbers in a pasted
  message are dropped.

## Reading a message

`readList` in `app/js/roster.js` knows headings (`Kurtarma (5):`), lists on one
line (`Arama: A, B`), and a role before or after a name. It does not guess:
"arama kurtarma" names two roles, so the user is asked. "Sağlık" and "Konuk" are
roles but also surnames, so next to a name without a dash they stay part of it.
What cannot be read is shown.

## Looks

For sunlight, gloves and power saving modes that show only greys: type from
18 px, targets from 56 px, text contrast of at least 7:1, and no meaning that
rests on colour alone. No timers run and nothing is polled.

While a finger is on the screen, nothing is drawn again. If a list moved under
it, the tap would open the wrong line, and at a gate it would write down the
wrong person.

## Versions

| Version | What comes |
|---|---|
| **01** | Install, open without a connection, operations, team list |
| 02 | Gate log: camp and worksite, entry, exit, protective equipment, notes, undo |
| 03 | Who is where, time inside, reminders to rest |
| 04 | Backups, handover to the next shift, joining the lists of two gates |
| 05 | Head counts, automatic checks, evacuation |
| 06 | PDF, table file, paper form |
| 07 | Field conditions: gloves, sun, night, battery; English |
| 08 | An exercise, side by side with paper |
| 09 | 1.0 |

"Where" will always mean the last gate a person was written down at. The app
does not use positioning: it drains the battery and is unreliable in rubble.

## Not known yet

How the app behaves in the strictest power saving modes of phones, and on real
iPhones. The tests run in WebKit, the engine of Safari, but installing to the
Home Screen can only be tried on a device.
