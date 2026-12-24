# Site Tally 01

An entry and exit log for search and rescue teams, for the person who stands at
the gate of the camp (BoO) or of a collapsed building with a sheet of paper. It
is meant to answer three questions at any moment: who is inside, since when, and
is anybody missing. It is free, works without a connection, and sends nothing
anywhere.

**Open it:** <https://site-tally.github.io/>

> **This is a trial version and does not replace paper.** The project grows
> version by version. **01** installs, opens without a connection and keeps
> operations and their team lists. The gate log itself comes in 02. See
> [the plan](docs/DESIGN.md#versions).

The interface is in Turkish for now; English follows in 07.

![Installing, reading a team list from a message, the list, adding a person; all names are made up](docs/screens.png)

## What it does

- **Operations** are kept like saved games: a name, a date and a team list. An
  operation can be finished and opened again. The team of an earlier operation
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

Open the address above.

- **Android:** press *Yükle* (install) and confirm.
- **Computer (Chrome, Edge):** the same button.
- **iPhone, iPad:** Safari does not allow such a button, so the page shows the
  three steps with pictures: Share, Add to Home Screen, Add.
- **Firefox:** use it as a normal page or a bookmark.

After the first visit it opens without a connection.

## Your data

- Records stay in the browser's database on the device. The page's security
  policy does not let it connect to anything, and a test checks that no request
  goes anywhere else. There is no account and no server.
- The repository and the published page hold the code only.
- Clearing the browser's site data, or removing the app, can delete the records.
  Backup files come in 04. Until then, do not keep anything here that you cannot
  afford to lose.
- You decide whose names you type in. Follow the data protection rules of your
  country and your team.

## Your own copy

The app is the `app/` folder: static files, with no build step. Any web host
with HTTPS will do. To publish a fork with GitHub Pages, set *Settings → Pages →
Source* to *GitHub Actions* and push to `main`. Give each app its own address:
apps under one address share one storage in the browser.

## Development

Plain JavaScript modules, no dependencies. [How it works](docs/DESIGN.md).

```
python -m http.server --directory app 8000     # then open http://localhost:8000
pip install playwright && python -m playwright install chromium
python -m unittest discover tests
```

## Licence

[MIT](LICENSE): free to use, change and share, without any warranty. Site Tally
is not affiliated with or approved by INSARAG or any other organisation. Safety
at the site stays with the people responsible for it.
