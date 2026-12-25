# How it works, and why

## Records

An operation is a list of events that only grows: created, renamed, person
added, person changed, somebody through a gate, finished. What is true now is
worked out by reading the list from the start (`app/js/log.js`). Three reasons:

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

## The gates

An entry in the log says who went where from where: `move` with `from` and `to`.
Outside is `null`. An area has a type, `site` or `camp`, and only a site asks for
equipment. `store.pass` refuses to write anybody into a site without an answer
about it, whatever the screen does.

- **Everybody is in exactly one box.** A person whose area was taken off the
  board keeps it on the board, and an area nobody has heard of is shown as well.
  Taking somebody off the team counts only while they are outside: if their exit
  is taken back afterwards, they are inside, and on the board again.
  A test makes up thousands of entries and compares the boxes with a second
  calculation.
- **Undo is one more event.** It names the one it takes back, and everything
  reads as if that had not happened, so the time inside goes on from the real
  entry. Only the last entry can be undone, and only once: a second tap in a hurry
  would take back something that is right. Older mistakes are corrected by moving
  the person.
- **Turned away** is an event of its own, `gear`, with what was missing. The
  person stays where they were.
- **Outside** means: went out, and was not written in anywhere since. The app does
  not know where they are then and does not pretend to.

## The board

Tapping comes first, because dragging is hard with gloves: names, then the place
at the lower edge, where the thumb is. Dragging does the same.

- Pointer events and not the browser's drag and drop, which phones do not have.
  A finger lifts a name after resting on it for 0.3 seconds; one that moves at
  once is scrolling.
- The places at the lower edge are targets as well, so a box that is out of sight
  can be reached. One that comes up under the finger is no target until the
  finger has left it.
- Choosing somebody moves nobody else on the screen. If names shifted, the next
  tap would choose the wrong person.
- A button that comes up where another one was ignores the second half of a double
  tap.

## Saving

`IndexedDB` with strict durability: the app waits until the disk confirms. The
screen says "added" only after that. If it fails, a large message stays at the
top until something is saved again. A pasted list is written whole or not at all.
One test writes without a pause, kills the browser and checks that everything
reported as saved is there.

The first screen waits for the records, however slow the disk is: an empty list
that is not true would be worse than a wait. The app says that it is opening,
and says that it cannot only after ten seconds.

## The apps

`app/` is the whole program, and the same files run everywhere. Only the shell
around them differs:

| | Shell | Size |
|---|---|---|
| Android | `android/`: one Java file with the system's WebView, built with the tools of the Android SDK alone | 0.1 MB |
| Windows, Linux | `desktop/`: one Rust file on [Tauri](https://tauri.app/) with the system's engine, packed as an installer for one user and as a Flatpak on the GNOME runtime | 1 to 3 MB |
| iPhone, iPad, Mac, others | none: the browser installs the page | – |

Apple lets nobody pass on an app for the iPhone without a yearly fee, and a Mac
refuses an app that Apple has not checked. Installing the page works there, free
of charge.

- `app/js/host.js` holds what differs inside a shell: copying, sharing, and the
  file below.
- **Two copies.** The engine that shows a page may clear its databases when the
  device is full, or after a fault, and gives an app no promise that it will not.
  So every event also goes to a file of the app's own. At the start each copy
  gets what only the other one has. The tests delete the database and expect
  everything back.
- **No permissions.** The Android app asks for none and the Flatpak gets a window
  only, so neither can reach the network. Windows has no such thing; there the
  page's own security policy forbids every connection. The engine there belongs
  to Windows and keeps itself up to date.
- Android may end an app in the background at any time. It comes back on the same
  screen.
- **Never to be changed**, because the records and the updates depend on them:
  the package name `io.github.site_tally` and its signing key, the identifier
  `io.github.site-tally`, and the addresses at which the shells show the page.

## New versions

The apps bring their files along and are replaced by hand. The rest of this
section is about the installed page.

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
| 01 | Install, open without a connection, operations, team list |
| 01.1 | Apps for Android, Windows and Linux |
| **02** | Board and gate log: camp and worksites, entry, exit, protective equipment, undo |
| 03 | Finding a person, time inside, reminders to rest, notes, corrected times |
| 04 | Backups, handover to the next shift, joining the lists of two gates |
| 05 | Head counts, automatic checks, evacuation |
| 06 | PDF, table file, paper form |
| 07 | Field conditions: gloves, sun, night, battery; English |
| 08 | An exercise, side by side with paper |
| 09 | 1.0 |

"Where" always means the last gate a person was written down at. The app
does not use positioning: it drains the battery and is unreliable in rubble.

## Not known yet

- How the app behaves in the strictest power saving modes of phones, and on real
  iPhones. The tests run in WebKit, the engine of Safari, but installing to the
  Home Screen can only be tried on a device.
- Which phones refuse an app from outside a store, and what each maker calls it.
- During 2027 Google will ask the makers of Android apps outside its store to
  [register](https://developer.android.com/developer-verification). There is a
  free kind of account for up to 50 devices.
