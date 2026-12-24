# The logos and colours

The logos of **Togetherings**, who make Faya Games, of **Faya Games**, of **Faya Spot**, and of **Edugame**, and the
colours that go with them. Each game has an icon and a colour of its own.

**What you may do with them:** use them to link to our projects or write about them, but not as the logo of something else.
The MIT licence of this repository's code doesn't cover them.

These files are on the website at `https://faya.games/brand/`, with a page that shows them and one zip of
them all (`togetherings-brand.zip`), both made by the website's build. So a README, a page, or an app can link to
them there, and they all follow when a logo changes. Keep the file names. Anything that must work without the
internet needs a copy of its own.

Each one is an `.svg` and a 512-pixel PNG (`-512.png`), for where SVG doesn't work (the wide ones are 512
pixels wide). The ones named `-square` have no rounded corners, for places that round or cut the corners themselves:
profile pictures and phones. The ones named `-clear` have no background, for coloured or dark places (their cream
parts fade on white).

## Togetherings

Six people around a fire.

| File | Use it for |
|---|---|
| `togetherings.svg` | The mark, with rounded corners: most places, at any size |
| `togetherings-512.png` | The same, where SVG doesn't work |
| `togetherings-square.svg`, `togetherings-square-512.png` | Places that round or cut the corners themselves: profile pictures (GitHub's is `togetherings-square-512.png`) and phones |
| `togetherings-small.svg`, and the same three others | Without the white in the fire, for small sizes (about 64 pixels and under) |

**Colours:** teal `#0f5257`, the fire `#fbbf24` and `#fff8ef`, and the people, clockwise from the top: `#f8695c`,
`#f58a2c`, `#f3e04a`, `#4fc987`, `#4db8f0`, and `#b096f5`.

## Faya Games

| File | Use it for |
|---|---|
| `faya-games`, `faya-games-square` | The main logo: most places |
| `faya-games-clear` | The same with no background: the website's menu |
| `faya-games-small`, `faya-games-small-square` | Small sizes (about 64 pixels and under): no symbols, and a bigger mascot |
| `faya-games-tiles`, `faya-games-tiles-square` | Another version, with a big mascot and a book as well |
| `faya-games-tiles-clear` | The same with no background: the front page's header |
| `faya-games-wide`, `faya-games-wide-square` | A wide version (16:9), with the mascot in the middle: banners and other wide places |
| `faya-games-wide-clear` | The same with no background, cropped to the edges of the squares |
| `favicon-32.png`, `apple-touch-icon.png` | This website's favicon (the mascot, with `faya-mascot.svg`) and phones' home screen icon (the main logo) |

**Colours:** plum `#66295a` for the background and symbols, the squares `#4fc987`, `#f8695c`, `#4db8f0`, `#f3e04a`, and
(tiles) `#b096f5`, cream `#fff8ef`, and the mascot `#f59e0b` with its face in `#6b1d0c`.

## Faya Spot

The friendly flame, who is also the mascot in the Faya Games logo (so the files are named `faya-mascot`).

| File | Use it for |
|---|---|
| `faya-mascot` | On its own, with nothing behind it: plain backgrounds, light or dark |
| `faya-mascot-circle`, `faya-mascot-rounded`, `faya-mascot-square` | On cream |

**Colours:** the flame `#f59e0b`, its face `#6b1d0c`, and cream `#fff8ef`.

## Edugame

A book that's also a game controller: the d-pad on one page, and four buttons on the other, in the main Faya Games logo's
order turned an eighth to the right. Each tool has a badge.

| File | Use it for |
|---|---|
| `edugame`, `edugame-square` | Edugame as a whole |
| `edugame-clear` | The same with no background: the Make your own page's header |
| `edugame-template`, `edugame-template-square` | Edugame Template: pages to copy |
| `edugame-kit`, `edugame-kit-square` | Edugame Kit: tools to build with |
| `edugame-hub`, `edugame-hub-square` | Edugame Hub: people playing together on a screen |

**Colours:** navy `#1f4480` for the background and symbols (light enough to show on dark pages without an edge), cream
`#fff8ef`, green `#4fc987` (Hub), red `#f8695c` (Kit), golden yellow `#fbbf24` (the paler yellow fades on cream), and blue
`#4db8f0` (Template).

## Colours on the sites

Each group has one colour, for its pages' headers, links, and buttons:

| Colour | Group | Where |
|---|---|---|
| Teal `#0f5257` | Togetherings: what's about everything | The About page, the brand page, and the roadmap |
| Plum `#66295a` | Faya Games: what Togetherings makes | The front page |
| Orange `#ffb020`, with dark red `#8f2308` | Faya Spot | Use offline, and the box's own page at faya.spot |
| Navy `#1f4480` | Edugame: tools for others to build with (Edugame Kit, Hub, and Template) | Make your own |

Each game and tool keeps its own colour for its icon, its card, and its own pages. The cards and text are the same
everywhere, and so is the background, except that teal pages have a pale teal one (`#f3f9f8`) in the light theme. The brand page shows every colour, for light and dark: they're set in `site.css`, and the page reads
them from there.

## Changing them

The style is Edugame Kit's ([docs/ICONS.md](https://github.com/togetherings-org/edugame-kit/blob/main/docs/ICONS.md)). The
PNG files are made from the SVG files: `rsvg-convert -w 512 -h 512 faya-games.svg -o faya-games-512.png` (only
`-w 512` for the wide ones, 32 from `faya-mascot.svg` for `favicon-32.png`, and 180 from
`faya-games-square.svg` for `apple-touch-icon.png`).
