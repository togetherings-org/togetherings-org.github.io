# togetherings-org.github.io

The front page of **Faya Games**, every game, tool, and kit made by Togetherings: **https://faya.togetherings.org/** (and
`/fr/` in French). Each game's own site stays where it is, under this address (`/lit/`, `/singe/`, and so on).

The page is built from a catalogue, not written by hand, so it stays in step with the games:

| File | What it holds |
|---|---|
| `hub.json` | The site's settings: its **name** (the suite name: change it here and nowhere else), its **maker** (the organization), its address, its languages, and the shelves (subjects) and themes |
| `catalogue.json` | One entry per game, tool, or kit, with what the games' manifests don't have yet: a plain subtitle, shelves, themes, Kolibri's labels, players, and "try next" links. See [docs/CATALOGUE.md](docs/CATALOGUE.md) |
| `words/en.json`, `words/fr.json` | The page's own words |
| `site/` | The page's style and script |
| `tools/build_hub.py` | The build (Python, standard library only) |

Everything else comes from each game's repository when the site is built: the title and description in each
language (`lang/<code>.json`), the languages, version, icon, and colour (the manifest), whether it has its own site
(`.github/workflows/pages.yml`), and the latest release (for the download link).

The build also writes:
- **schema.org `LearningResource` descriptions** of every game in each page, as JSON-LD, for search engines;
- **`catalogue.json`** on the site, the same data in one file, for other tools (a Kolibri channel, the games page);
- **`sitemap.xml`** and **`robots.txt`**, listing the hub and every game's site.

## Adding a game

Add an entry to `catalogue.json` (see [docs/CATALOGUE.md](docs/CATALOGUE.md)) in a pull request. A game whose
manifest isn't on its `main` branch yet is left out with a note, so it can be listed before it's ready.

## Building it yourself

```sh
python tools/build_hub.py -o _site            # reads the repositories on GitHub
python -m http.server -d _site                # then open http://localhost:8000
python -m unittest discover -s tests          # the tests
```

Links to the games' own sites (`/lit/` and so on) only work on the real site.

## When it's rebuilt

- When a pull request is merged here.
- From the Actions tab: **GitHub Pages > Run workflow**. Do this after a game's release, until the games do it
  themselves (below).
- When a game's release sends it a signal. To set that up, make a fine-grained personal access token (or a GitHub
  App) with **Contents: read and write** on this repository only, store it as a secret `HUB_TOKEN` in the game's
  repository (or once for the organization), and add a step to the game's release workflow:

  ```yaml
  - name: Rebuild the hub
    env:
      GH_TOKEN: ${{ secrets.HUB_TOKEN }}
    run: gh api repos/togetherings-org/togetherings-org.github.io/dispatches -f event_type=game-released
  ```

## One-time setup

1. **Settings > Pages > Source: GitHub Actions.**
2. To count visits: **Settings > Secrets and variables > Actions > Variables**, `GOATCOUNTER_CODE` = the same code
   the games use.
3. **Settings > General > Pull Requests:** tick **Automatically delete head branches**.
4. **Settings > Rules > Rulesets:** import `protect-main.json` from Edugame Kit's `docs/rulesets`. The check it
   asks for, **Checks passed**, is in `.github/workflows/checks.yml`.

## A domain of your own

Set it on this repository (**Settings > Pages > Custom domain**) and change `url` in `hub.json`. GitHub then serves
every game's site under that domain too (`yourdomain/lit/`), with nothing to change in the games.
