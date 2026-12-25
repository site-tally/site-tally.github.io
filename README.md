# Site Tally 02

An entry and exit log for search and rescue teams, for the person who stands at
the gate of the camp (BoO) or of a collapsed building with a sheet of paper. It
is meant to answer three questions at any moment: who is inside, since when, and
is anybody missing. It is free, works without a connection, and sends nothing
anywhere.

**Get it:** <https://site-tally.github.io/> for Android, Windows, Linux, iPhone,
iPad and Mac

> **This is a trial version and does not replace paper.** The project grows
> version by version. Since 02 it has the gate log, so try it next to the sheet of
> paper. Reminders to rest, backups and head counts are still missing. See
> [the plan](docs/DESIGN.md#versions).

The interface is in Turkish for now; English follows in 07.

![The board, two people being carried onto the worksite, the question about their equipment, the gate log; all names are made up](docs/screens.png)

## What it does

- **A board** shows the camp, the worksites and everybody outside as boxes with
  the people in them, and since when they have been there. Everybody on the team is in
  exactly one box.
- **In and out:** tap the names and then the place, or hold a name and drag it
  there. Several people can go at once. The time is written by itself.
- **Protective equipment:** nobody is written into a worksite until somebody has
  answered whether helmet, goggles, ear protection, mask, gloves and boots are
  complete. Whoever lacks something stays outside, and that is written down.
- **Undo** takes back the last entry with one tap. In the gate log it stays
  visible, struck through.
- **One gate or both:** each gate can keep its own list, as on paper, or one
  person keeps both. More worksites can be added.
- **Operations** are kept like saved games: a name, a date and a team list. An
  operation can be finished, though not while anybody is shown on a worksite, and
  opened again. The team of an earlier operation
  can be copied into a new one.
- **Team list:** search, rescue, medical, logistics, management, and guests with
  their organisation.
- **Paste a message:** a list of names from a messenger is read as it is, with
  its headings, numbers and telephone numbers. You see what was read before
  anything is added. Where the text does not say the role, the app asks. Lines
  it cannot read are shown, so that nobody drops out unseen.
- **Saved at once:** every record is on the disk before the screen says so. If
  saving fails, the app says so loudly and tells you to use paper.

## Install

Open <https://site-tally.github.io/> on the device. The page offers what fits it
and shows the steps.

| Device | What you get | How |
|---|---|---|
| Android phone or tablet, 8.0 or newer | an app, `site-tally.apk` | download, open, allow the source once, *Yükle* |
| Windows 10 or 11 | an app, `site-tally-setup.exe` | download, open; no administrator needed |
| Linux | an app, `site-tally.flatpak` | download, open in the software centre |
| iPhone, iPad | the page itself | in Safari: Share, Add to Home Screen, Add |
| Mac | the page itself | in Safari: File, Add to Dock |
| Chromebook and others | the page itself | one button in Chrome |

- The files for Windows and Linux are for 64-bit computers (x86-64). On Android the
  Play Store has to keep the engine up to date: Chrome on Android 8 and 9, *Android
  System WebView* on newer ones. If it is too old, the app says so.
- **Warnings:** the files do not come from a store, so Android and Windows warn
  about them. Newer Samsung phones refuse them until *Auto Blocker* is off:
  Settings, Security and privacy, Auto Blocker.
- **No connection at the site:** the file for Android installs without one, so a
  phone or a memory stick can pass it on. The other two need a connection once
  where a part is missing: Microsoft's WebView2 on an old Windows 10, and the
  GNOME 51 runtime (435 MB) on Linux. All three files are on the
  [release page](https://github.com/site-tally/site-tally.github.io/releases/latest).
- **New versions:** the apps have no way to look for them. *Uygulama durumu*
  (app status) links to the page; install the new file over the old one, and the
  records stay. The installed page updates itself, but never during an operation.
- **Moving over:** an installed app does not see records made in the browser.

## Your data

- Records stay on the device. There is no account and no server. The page's
  security policy does not let it connect to anything, and a test checks that no
  request goes anywhere else. The Android and Linux apps do not even have
  permission to use the network.
- The apps write every record to two places: a database and a file of their own.
  If one is lost, the other brings it back.
- The repository and the published files hold the program only.
- Removing the app, or clearing the browser's site data, deletes the records.
  Backup files come in 04. Until then, do not keep anything here that you cannot
  afford to lose.
- You decide whose names you type in. Follow the data protection rules of your
  country and your team.

## Your own copy

The program is the `app/` folder: static files, with no build step. Any web host
with HTTPS will do. To publish a fork with GitHub Pages, set *Settings → Pages →
Source* to *GitHub Actions* and push to `main`. Give each app its own address:
apps under one address share one storage in the browser.

For apps of your own, change the addresses in `app/js/config.js` and the names in
`android/` and `desktop/` that contain `site-tally` or `site_tally`, and sign the
Android app with your own key.

## Development

Plain JavaScript modules without dependencies, and two thin shells around them.
[How it works](docs/DESIGN.md).

```
python -m http.server --directory app 8000     # then open http://localhost:8000
pip install playwright && python -m playwright install chromium
python -m unittest discover tests

android/build.sh                               # needs the Android SDK and a JDK
desktop/build.sh                               # needs Rust and Node
```

GitHub Actions builds the apps for every change and tries them on three virtual
Android phones, on Windows and on Linux.

## Licence

[MIT](LICENSE): free to use, change and share, without any warranty. The apps for
Windows and Linux contain free parts by others, whose licences go along with them
as `licences.txt`.

Site Tally is not affiliated with or approved by INSARAG or any other
organisation. Safety at the site stays with the people responsible for it.
