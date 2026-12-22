# The Togetherings mark

Six people around a fire. It's the mark of **Togetherings**, the maker of Faya Games. Each game has an icon of its own.

These files are on the website at `https://faya.togetherings.org/brand/`, with a page that shows them and one zip of
them all (`togetherings-brand.zip`), both made by the website's build. So a README, a page, or an app can link to
them there, and they all follow when the mark changes. Keep the file names. Anything that must work without the
internet needs a copy of its own.

| File | Use it for |
|---|---|
| `togetherings.svg` | The mark, with rounded corners: most places, at any size |
| `togetherings-512.png` | The same, where SVG doesn't work |
| `togetherings-square.svg`, `togetherings-square-512.png` | Places that round or cut the corners themselves: profile pictures (GitHub's is `togetherings-square-512.png`) and phones |
| `togetherings-small.svg`, and the same three others | Without the white in the fire, for small sizes (about 64 pixels and under) |
| `favicon-32.png`, `apple-touch-icon.png` | This website's tab and home screen icons |

**Colours:** teal `#0f5257`, the fire `#fbbf24` and `#fff8ef`, and the people, clockwise from the top: `#f8695c`,
`#f58a2c`, `#f3e04a`, `#4fc987`, `#4db8f0`, and `#b096f5`. The style is Edugame Kit's
([docs/ICONS.md](https://github.com/togetherings-org/edugame-kit/blob/main/docs/ICONS.md)).

The PNG files are made from the SVG files: `rsvg-convert -w 512 -h 512 togetherings.svg -o togetherings-512.png` (32 from
`togetherings-small.svg` for `favicon-32.png`, and 180 from `togetherings-square.svg` for `apple-touch-icon.png`).
