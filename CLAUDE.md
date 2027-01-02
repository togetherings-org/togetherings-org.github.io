# togetherings-org.github.io

The organization's website, built by `tools/build_hub.py` from `hub.json`, `catalogue.json`, `words/`, `pages/`, and
each game's repository (read from GitHub at build time). README.md says what comes from where; docs/CATALOGUE.md
describes the catalogue's fields.

- Run the tests: `python -m unittest discover -s tests`. Build: `python tools/build_hub.py -o _site` (GitHub) or
  `--from DIR` with local copies of the repositories (`DIR/<repo>/...`, optional `DIR/releases.json`).
- The suite's name is `name` in `hub.json` only. Never write it anywhere else.
- English on the website has American spelling: color, license, math, center (a test checks). The keys in `words/` stay as
  they are.
- Words users see: sentence case everywhere, the Oxford comma in English lists (not in French), plain words. Write
  so anyone can use the games (on their own, at home, in a club, or with a class), never "in your school" or "for
  schools".
- Every page has the same menu and footer (`menu` and `footer` in the build), and the roadmap in the plans repository uses
  them too, from `shared.json` and `site.css`: change them here only, and keep `site.css` to what they share.
- Dark colours go only in `@media (prefers-color-scheme: dark)` rules at the top level of a stylesheet: the theme chooser
  turns those on or off (`THEME_SCRIPT`), on the roadmap too. The `faya-theme` setting is the website's: games have their own.
- The menu's drop-downs (our websites, and the languages) are the same on faya.spot/site (`tools/build-site.py` in faya-spot) and
  togetherings.org (`tools/build.py` there), and so is their part of `site.css`: change all three together.
- **The files in `site/brand/` keep their names:** every README shows them from `faya.games/brand/`. The Logos page is
  togetherings.org's, and `--logos` writes it.
- `site/snow.js` is December's snow, on the roadmap too. togetherings.org has the same file: change both together.
- `pages/en/` and `pages/fr/` keep the same parts and links in the same order (a test checks): change both together.
- English and French only; never add another language to `words/` or `hub.json` without the owner's say-so.
- Use existing standards (schema.org, Kolibri's le-utils labels) rather than inventing fields.
- Standard library only; no build step for `site/`.
- **This project's `status` issue has only its version, what's next, and what's done**, in under 2,000 characters.
  Anything still to do gets its own issue, and reference goes in `docs/` (togetherings-org/plans' README, "Current
  progress").
- **New issues** get the labels in togetherings-org/plans' README: `planned` or `idea`, `from-owner` or `from-claude`,
  and a kind when one fits (`bug`, `accessibility`, `translation`, `documentation`, `help wanted`).
- **Test pictures never go in the repository** (`screenshots/`, `kolibri-screenshots/`,
  `games-page-screenshots/`).
- Changes reach `main` only through pull requests whose **Checks passed** job is green; the owner merges.
