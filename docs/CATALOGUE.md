# The catalogue

`catalogue.json` lists everything on the hub, in the order it's shown on each shelf. Each entry adds what a game's
manifest doesn't say yet. The build checks every field and stops with a plain message when one is wrong.

```json
{
  "repo": "singe",
  "shelves": ["geography"],
  "themes": ["sierra-leone", "our-world"],
  "subtitle": {"en": "Map game", "fr": "Jeu de cartes"},
  "kolibri": {"categories": ["social_sciences"], "activities": ["practice", "explore"]},
  "players": "solo",
  "minutes": 10,
  "try_next": ["beacon-hunt"]
}
```

| Field | What it is |
|---|---|
| `repo` | The repository, in the togetherings-org organization |
| `manifest` | Where the manifest is, if not `edugame.json` at the top (`game/edugame.json`, `games/wiki-blaze/kolibri-game.json`) |
| `id` | The game's name on the hub (for `try_next` and its address, `#g-<id>`), when it isn't the repository's name: needed when one repository holds several games |
| `kind` | `game` (the default) or `kit`, for things to make your own games with. A kit has no manifest: give it `title` and `description` in each language |
| `shelves` | The subjects it goes under, from `hub.json` (at least one) |
| `themes` | Themes that cross subjects, from `hub.json` |
| `subtitle` | What it is, in plain words, in each language: "Map game", "Telling the time" |
| `kolibri` | Kolibri's own labels (below) |
| `players` | `solo`, `group`, or `both` |
| `minutes` | Roughly how long one round or lesson takes |
| `try_next` | Other games to try next (their `id`) |
| `release` | `false` to leave out the download link |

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

Kolibri has no geography category: geography games use `social_sciences`, and the hub's own shelf says
"Geography". A channel made with ricecooker can use these names as they are, and `levels` become
`educationalLevel` in the schema.org descriptions.

## Moving an entry into the game's manifest

A game's manifest can carry the same fields in a `catalogue` section, so they live with the game:

```json
"catalogue": {
  "shelves": ["geography"],
  "subtitle": {"en": "Map game", "fr": "Jeu de cartes"},
  "try_next": ["beacon-hunt"]
}
```

Fields there replace the same fields in `catalogue.json`. `catalogue.json` still lists the game (its `repo` and
`manifest`), so the hub knows where to look and in what order. Only `shelves`, `themes`, `subtitle`, `kolibri`,
`players`, `minutes`, and `try_next` can be set there; the rest comes from the manifest itself.
