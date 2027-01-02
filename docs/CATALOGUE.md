# The catalogue

Everything on the front page is a **lesson**, a **game**, or a **tool**, with one or more **subjects** (the shelves) to
choose from, and may have **tags** (below). Something in two subjects has one card, and shows for either. A tool may
have no subject. Things for making your own games (`make`) have their own page, and stay in the site's `catalogue.json`,
which the organization's GitHub page is made from.

- A **lesson** teaches something new, step by step, with practice and a check (LIT, Ember Digital Skills, Flame Music,
  WICK).
- A **game** is for practice, exploring, or play, with nothing taught in order (Singe Maps, Sparkle, Bobo na Mi).
- A **tool** is used with your own material, or to set games up (Talking Pages, Edugame Hub, Calibre-Web).

## Where each thing is described: in one place

**A game describes itself**, in its own manifest (`edugame.json`, or `edugame-hub.json` for the hub's games), in a
`catalogue` section:

```json
"catalogue": {
  "category": "lesson",
  "kolibri": {"categories": ["digital_literacy"], "activities": ["practice"]},
  "themes": ["computers"],
  "players": "solo"
}
```

| Setting | What it is |
|---|---|
| `category` | `lesson`, `game`, or `tool` (above). Without it, `game`. |
| `kolibri` | Kolibri's own labels (below). **The subject comes from `categories`**: `hub.json` says which Kolibri categories belong on each shelf. |
| `themes` | Themes that cross subjects, from `hub.json`: the search box finds them, and the ones that are tags are in the front page's list too (below) |
| `players` | `solo`, `group`, or `both` |
| `shelves` | Only when the subject worked out from Kolibri's categories is wrong: the shelves to use instead |
| `listed` | `false` keeps it off the site for now |
| `subtitle` | Only for a manifest with no `lang/` files (the hub's games): `{"en": "...", "fr": "..."}` |

The subtitle (what it is, in a few words: "Typing lessons") is a word like the title: `"subtitle"` in each
`lang/<code>.json`. Edugame Kit's `edugame check` checks the section (kit 0.6.7 and later), so a mistake shows up in
the game's own pull request.

**`catalogue.json`** here only says:
- **the order** things come in (a game not named here comes after the others, found on its own: every public
  repository of the organization with an `edugame.json` at the top or in `game/`). On the front page, games that need
  Edugame Hub come after the rest of the games, whatever their place here;
- **where a manifest is** when it isn't `edugame.json` at the top (`game/edugame.json`, or a hub game's
  `games/wiki-blaze/edugame-hub.json`, with an `id`, since one repository holds several games);
- **listings**, for things with no manifest of their own (Edugame Hub, Calibre-Web, Faya Timetables, the kit, and the template):

```json
{
  "repo": "calibre-web",
  "kind": "listing",
  "category": "tool",
  "title": {"en": "Calibre-Web with Talking Pages", "fr": "Calibre-Web avec Talking Pages"},
  "subtitle": {"en": "E-book library for a server", "fr": "Bibliothèque de livres pour un serveur"},
  "description": {"en": "...", "fr": "..."},
  "languages": ["en", "fr", "es"],
  "release": false
}
```

| Field | What it is |
|---|---|
| `repo` | The repository, in the togetherings-org organization |
| `manifest` | Where the manifest is, if not `edugame.json` at the top |
| `id` | The name on the hub (its address, `#g-<id>`, and its row on the plans page), when it isn't the repository's name |
| `kind` | `game` (the default: described by its manifest) or `listing` (described here) |
| `category` | For a listing: `tool`, or `make` for "Make your own" |
| `title`, `subtitle`, `description` | For a listing, in each language |
| `languages` | For a listing: the languages it can be used in, from its own files (below). A tool needs them: without any, it would go as soon as someone chose a language. |
| `icon`, `color` | For a listing: a picture on this site (`brand/edugame-hub.svg`) or on the project's own site under it (`timetables/icon.svg`), and its colour |
| `based_on` | For our version of someone else's project: its name and address, for a "Based on" link |
| `release` | `false` to leave out the download link |
| `page` | For a project with a page on another website of ours, like `faya.spot/site`: its address in each language. Its card leads there |
| `front` | `false` to leave it off the front page, for a project that only has a place on `faya.spot/site` (the Kolibri dark theme, Calibre-Web, and BentoPDF). It stays in the site's `catalogue.json`, which the plans page and the organization's profile use |
| `plans` | `false` to leave out the "What's next" link to its row on the plans page, for something with no issues of its own. Or the address of its plans, when they're on another website of ours |

A game's manifest section wins over the same settings here.

## Tags

A tag is a theme with `"tag": true` in `hub.json`. The front page's filters have the tags in a section after the subjects:

| Tag | What has it |
|---|---|
| `hub-required` ("Hub required") | Every game that runs on Edugame Hub (its manifest's `type` is `server`). The build adds it (the theme's `"type": "server"`), so no game sets it. |
| `puzzles` ("Puzzles") | Games that say so: `"themes": ["puzzles"]` in the manifest's `catalogue` section (Sparkle, Arc Sudoku, Bobo na Mi) |

A tag that nothing has isn't shown. A new tag goes in `hub.json` first, then in the games: the build stops at a theme it
doesn't know.

## Languages

A game's languages come from its manifest (`languages`), and a listing's from `catalogue.json`. The front page's filters
have one choice for each language, whatever the country or keyboard (`en-GB` is English), written in the language itself
(`AUTONYMS` in `tools/build_hub.py`). They're the languages that a lesson or game has. A tool shows for those it has too, but
a language that only tools have isn't a choice, since Calibre-Web and BentoPDF have over 20 each: the search box finds them.

Where each listing's languages are, for when they change:

| Listing | Where |
|---|---|
| Edugame Hub, Kolibri dark theme, Faya Timetables, Faya Spot | English only: their words are in their pages' code (Faya Timetables: `app/lang/`). Faya Spot's content is English only too (its `docs/content.md`). |
| Calibre-Web | English, and the folders in `cps/translations/` |
| BentoPDF | `public/locales/` in BentoPDF, at the version in `bentopdf.json` |

## Kolibri's labels

The same labels Kolibri Studio sets and Kolibri's Learn page filters by, from Learning Equality's
[le-utils](https://github.com/learningequality/le-utils) (`le_utils/constants/labels`), written as their names in
lower case:

- `categories`: `mathematics`, `numeracy`, `reading_and_writing`, `music`, `social_sciences`,
  `digital_literacy`, and the rest of `subjects.py`
- `levels`: `preschool`, `lower_primary`, `upper_primary`, `lower_secondary`, `upper_secondary`, `tertiary`,
  `professional`, `work_skills`, `basic_skills`
- `activities`: `create`, `explore`, `listen`, `practice`, `read`, `reflect`, `watch`
- `needs`: `for_beginners`, `internet`, `materials`, `peers`, `teacher`, and the rest of `needs.py`
- `accessibility`: `alt_text`, `audio_description`, `captions_subtitles`, `high_contrast`, `sign_language`,
  `tagged_pdf`

Kolibri has no geography category: geography games use `social_sciences`, which `hub.json` puts on the Geography
shelf. A category no shelf lists leaves the game with no subject until `hub.json` gives it a shelf. A channel made with
ricecooker can use these names as they are, and `levels` become `educationalLevel` in the schema.org descriptions.
