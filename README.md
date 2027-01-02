# <img src="site/brand/faya-games-small.svg" alt="" width="32" height="32"> The Faya Games website

The website of **Faya Games**, every game, tool, and kit made by Togetherings: **https://faya.games/** (and
`/fr/` in French). Each game's own site stays where it is, under this address (`/lit/`, `/singe/`, and so on).

| Page | What it's for |
|---|---|
| `/` | Every lesson, game, and tool: small cards on a computer, tiles on a phone |
| `/offline/` | Getting the games, from their latest releases, and adding them to Kolibri, Moodle, RACHEL, and the rest |
| `/make/` | Making your own games, with Edugame |
| `/plans/` | The roadmap for the games and lessons (Faya Spot's is at `faya.spot/site/plans`, and everything is at `togetherings.org/plans`), built by [plans](https://github.com/togetherings-org/plans) with this site's menu and footer |
| `/about/` | Why we make the games, and what people may do with our work |
| `/brand/` | The logos' files. The page about them is on [togetherings.org/logos](https://togetherings.org/logos/), and this address goes on to it |

They all have the same menu and footer. The menu ends with two drop-downs: our websites (`sites` in `hub.json`), and the languages.
`faya.spot/site` and togetherings.org have the same ones, so change them together. There's a theme chooser (auto, light, or dark) in the footer. In December, snow falls on
every page (`site/snow.js`), with a box beside the theme chooser to turn it off. It starts off for anyone whose device asks for
less motion. The lists of games are built from a catalogue, not written by hand, so they stay
in step with the games:

| File | What it holds |
|---|---|
| `hub.json` | The site's settings: its **name** (the suite name: change it here and nowhere else), its **maker** (the organization, its website, and its email), its address, where to report problems, its languages, the **categories** (lessons, games, tools), the **shelves** (subjects, each with the Kolibri categories that put a game on it), and the themes, some of which are **tags** on the front page (Hub required, Puzzles: see [docs/CATALOGUE.md](docs/CATALOGUE.md#tags)) |
| `catalogue.json` | The order things are shown in, and the listings with no manifest of their own (Edugame Hub, Calibre-Web, Faya Timetables, the kit, and the template). See [docs/CATALOGUE.md](docs/CATALOGUE.md) |
| `words/en.json`, `words/fr.json` | The words of the menu, the footer, the front page, and Togetherings' Logos page |
| `pages/en/`, `pages/fr/` | The Use offline, Make your own, and About pages. The French ones keep the same parts and links, in the same order (a test checks). `{name}`, `{email}`, and so on come from `hub.json` |
| `site/` | The styles and scripts: `site.css` is what every page and the roadmap share (colours, menu, header, footer, snow), and `hub.css` the rest. `hub.js` is the front page's lists, and `snow.js` December's snow |
| `site/brand/` | The logos of Togetherings, Faya Games, Faya Spot, and Edugame, on the site at `/brand/` for anything that links to them, with a zip. **Their addresses never change:** every repository's README uses them: which file to use is in its [README](site/brand/README.md) |
| `tools/build_hub.py` | The build (Python, standard library only) |

Everything else comes from each game's repository when the site is built: the title, description, and subtitle in
each language (`lang/<code>.json`), the languages, version, icon, and colour (the manifest), what it is and where it
goes (the manifest's `catalogue` section: lesson, game, or tool, Kolibri's categories, themes, players), whether it
has its own site (`.github/workflows/pages.yml`), and the latest release and its files (for the download links: a game with a Kiwix file in
its release gets a Kiwix button, and the page's Kiwix steps appear).

The build also writes:
- **schema.org `LearningResource` descriptions** of every lesson, game, and tool in each page, as JSON-LD, with
  `learningResourceType` (lesson, game, or tool), for search engines;
- **`catalogue.json`** on the site, the same data in one file, for other tools (a Kolibri channel, the games page);
- **the Logos page of togetherings.org**, when that website asks for it (`--logos`): the logos and the colours are all here, so the
  page is made here too, with that website's menu and footer;
- **`shared.json`**, the menu, footer, snow, and visit counter for the roadmap, which the plans repository puts in its page. A
  change here reaches it a few minutes after this site is published, which has the roadmap built again;
- **`sitemap.xml`** and **`robots.txt`**, listing the hub and every game's site;
- **pages at a renamed game's old address** that send people on to the new one (`moved` in `hub.json`: `"old": "new"`), because
  GitHub does that for a repository but not for its site.

## Describing Faya Games

The same words wherever we describe Faya Games in a line, here or anywhere else:

- **Short:** Free learning games and tools.
- **Long:** Free learning games, interactive lessons, and tools for education.

Togetherings is the organization. Faya Games is one of its projects, and any one game, lesson, or tool in it is a
resource. Faya Spot is a separate project.

## Adding a game

Nothing to do here: every public togetherings-org repository with an `edugame.json` (at the top, or in `game/`) is
on the site, placed by its `catalogue` section. Without one it is a game with no subject. `"listed": false` in that section
keeps a game off the site. Add it to `catalogue.json` only to choose where it comes in the order. A tool or kit with
no manifest is a listing in `catalogue.json` (see [docs/CATALOGUE.md](docs/CATALOGUE.md)).

## Building it yourself

```sh
python tools/build_hub.py -o _site            # reads the repositories on GitHub
python -m http.server -d _site                # then open http://localhost:8000
python -m unittest discover -s tests          # the tests
```

Links to the games' own sites (`/lit/` and so on) only work on the real site.

## When it's rebuilt

- When a pull request is merged here.
- Once a day, so new releases of the games show up by themselves.
- From the Actions tab: **GitHub Pages > Run workflow**, to see a game's release straight away.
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

---

The website of [Faya Games](https://faya.games/), a project by [Togetherings](https://github.com/togetherings-org).
