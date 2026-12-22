"""Tests for tools/build_hub.py. Run with: python -m unittest discover -s tests"""

import json
import os
import re
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_hub  # noqa: E402

REPOS = os.path.join(HERE, "fixtures", "repos")

CATALOGUE = {"entries": [
    {"repo": "word-game", "shelves": ["reading"], "themes": ["our-world"],
     "kolibri": {"categories": ["reading_and_writing"], "activities": ["practice"]}, "players": "solo"},
    {"repo": "map-game", "manifest": "game/edugame-hub.json", "shelves": ["geography"],
     "subtitle": {"en": "Map {nothing}"}, "players": "group", "try_next": ["word-game", "not-yet"]},
    {"repo": "later-game", "shelves": ["music"]},
    {"repo": "kit-repo", "kind": "kit", "title": {"en": "The kit", "fr": "Le kit"},
     "description": {"en": "Make games.", "fr": "Créez des jeux."}},
]}


def ld_of(page):
    text = re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', page, re.S).group(1)
    return json.loads(text)


class RealFilesTest(unittest.TestCase):
    """hub.json, catalogue.json, and the words files in this repository are valid."""

    def test_hub_and_catalogue(self):
        hub = build_hub.load_json(os.path.join(ROOT, "hub.json"))
        build_hub.check_hub(hub)
        build_hub.check_words(hub)
        catalogue = build_hub.load_json(os.path.join(ROOT, "catalogue.json"))
        problems = []
        for n, entry in enumerate(catalogue["entries"], 1):
            problems += build_hub.check_entry(entry, hub, "entry %d" % n)
            self.assertIn("repo", entry)
        self.assertEqual(problems, [])

    def test_every_language_has_every_subtitle(self):
        hub = build_hub.load_json(os.path.join(ROOT, "hub.json"))
        for entry in build_hub.load_json(os.path.join(ROOT, "catalogue.json"))["entries"]:
            for key in ("subtitle", "title", "description"):
                if key in entry:
                    for code in hub["languages"]:
                        self.assertTrue(entry[key].get(code), "%s %s has no %s" % (entry["repo"], key, code))


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = os.path.join(cls.tmp.name, "_site")
        cls.notes = []
        cls.items = build_hub.build(cls.out, build_hub.LocalSource(REPOS), "togetherings",
                                    warn=cls.notes.append, catalogue=CATALOGUE)
        cls.en = open(os.path.join(cls.out, "index.html"), encoding="utf-8").read()
        cls.fr = open(os.path.join(cls.out, "fr", "index.html"), encoding="utf-8").read()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_missing_manifest_is_left_out_with_a_note(self):
        self.assertEqual([i["id"] for i in self.items], ["word-game", "map-game", "kit-repo", "found-game"])
        self.assertTrue(any("later-game" in n for n in self.notes))
        self.assertTrue(any("not-yet" in n for n in self.notes))

    def test_a_game_not_in_the_catalogue_is_found(self):
        found = [i for i in self.items if i["id"] == "found-game"][0]
        self.assertEqual(found["category"], "lesson")
        self.assertEqual(found["shelves"], ["music"])               # from Kolibri's "music" category
        self.assertEqual(found["subtitle"]["en"], "Music lessons")   # the subtitle word in lang/en.json
        self.assertIn('id="s-lesson-music"', self.en)
        # listed: false keeps a game off the hub, with a note.
        self.assertNotIn("hidden-game", [i["id"] for i in self.items])
        self.assertTrue(any("hidden-game" in n and "listed: false" in n for n in self.notes))

    def test_categories_are_sections_and_subjects_are_inside(self):
        self.assertIn('<h2 id="h-c-lesson">Lessons</h2>', self.en)
        self.assertIn('<h2 id="h-c-game">Games</h2>', self.en)
        self.assertNotIn('id="c-tool"', self.en)                     # no tools in this catalogue
        self.assertLess(self.en.index('id="c-lesson"'), self.en.index('id="c-game"'))
        self.assertIn('<h2 id="h-c-lesson">Leçons</h2>'.replace("h-c-lesson", "h-c-lesson"), self.fr)
        self.assertIn('data-shelf="music"', self.en)                 # the subject filter
        self.assertIn('<h4 class="card-title">', self.en)            # cards under a subject heading
        self.assertIn('<h3 class="card-title">', self.en)            # cards in "Make your own"

    def test_kit_with_a_site_links_to_it(self):
        kit = [i for i in self.items if i["id"] == "kit-repo"][0]
        self.assertEqual(kit["site"], "/kit-repo/")
        self.assertIn('<a class="button" href="/kit-repo/">Learn more</a>', self.en)

    def test_words_come_from_the_lang_files(self):
        self.assertIn("Word game", self.en)
        self.assertIn("Jeu de mots", self.fr)
        self.assertIn('lang="fr"', self.fr)
        # Text from games is escaped, and {braces} in it are left alone.
        self.assertIn("Guess the word &lt;/script&gt; &amp; more.", self.en)
        self.assertIn("Find {name} on the map.", self.en)
        self.assertIn("Map {nothing}", self.en)

    def test_manifest_catalogue_section_wins(self):
        word = self.items[0]
        self.assertEqual(word["subtitle"]["fr"], "Jeu de mots")
        self.assertEqual(word["minutes"], 5)
        self.assertEqual(word["try_next"], ["map-game"])

    def test_links(self):
        self.assertIn('href="/word-game/"', self.en)          # its own site
        self.assertIn('href="/word-game/?lang=fr"', self.fr)
        self.assertIn('https://github.com/togetherings-org/word-game/releases/latest', self.en)
        self.assertNotIn("/map-game/", self.en)                # a Server Game has no site
        self.assertNotIn("map-game/releases", self.en)         # and no release yet
        self.assertIn('href="#g-word-game"', self.en)          # try next
        self.assertIn('href="../hub.css"', self.fr)
        self.assertIn('src="../icons/word-game.svg"', self.fr)
        self.assertTrue(os.path.exists(os.path.join(self.out, "icons", "word-game.svg")))

    def test_languages_listed_once_each(self):
        self.assertIn("English, Français", self.en)
        self.assertNotIn("English, English", self.en)

    def test_empty_shelves_and_unused_themes_are_left_out(self):
        self.assertNotIn('id="s-game-music"', self.en)
        self.assertIn('id="s-game-reading"', self.en)
        self.assertNotIn('data-shelf="maths"', self.en)
        self.assertIn('data-theme="our-world"', self.en)
        self.assertNotIn('data-theme="money"', self.en)

    def test_json_ld(self):
        graph = ld_of(self.en)["@graph"]
        self.assertEqual(graph[0]["@type"], "WebSite")
        games = [g for g in graph if "LearningResource" in g.get("@type", [])]
        self.assertEqual([g["name"] for g in games], ["Word game", "Map game", "Found game"])
        self.assertEqual([g["learningResourceType"] for g in games], ["game", "game", "lesson"])
        self.assertEqual(games[2]["@type"], "LearningResource")
        word = games[0]
        self.assertEqual(word["url"], "https://faya.togetherings.org/word-game/")
        self.assertEqual(word["inLanguage"], ["en", "en-GB", "fr"])
        self.assertEqual(word["version"], "1.1.0")
        self.assertEqual(word["timeRequired"], "PT5M")
        self.assertEqual(word["license"], "https://opensource.org/license/mit")
        self.assertEqual(word["description"], "Guess the word </script> & more.")   # escaped in the page...
        self.assertEqual(self.en.count("</script>"), self.en.count("<script"))      # ...so it can't end the block
        self.assertEqual(ld_of(self.fr)["@graph"][1]["name"], "Jeu de mots")
        self.assertEqual(word["author"]["name"], "Togetherings")
        self.assertIn('>Togetherings</a>', self.en)

    def test_other_files(self):
        data = json.load(open(os.path.join(self.out, "catalogue.json"), encoding="utf-8"))
        self.assertEqual(data["items"][0]["site"], "https://faya.togetherings.org/word-game/")
        self.assertEqual(data["items"][0]["kolibri"]["categories"], ["reading_and_writing"])
        sitemap = open(os.path.join(self.out, "sitemap.xml"), encoding="utf-8").read()
        self.assertIn("<loc>https://faya.togetherings.org/fr/</loc>", sitemap)
        self.assertIn("<loc>https://faya.togetherings.org/word-game/</loc>", sitemap)
        self.assertIn("goatcounter.com/count", self.en)

    def test_the_mark_is_on_the_site_and_in_the_tab(self):
        for name in ("togetherings.svg", "togetherings-square-512.png", "togetherings-small.svg"):
            self.assertTrue(os.path.isfile(os.path.join(self.out, "brand", name)), name)
        self.assertFalse(os.path.exists(os.path.join(self.out, "brand", "README.md")))
        for folder, page in ((self.out, self.en), (os.path.join(self.out, "fr"), self.fr)):
            links = re.findall(r'<link rel="(?:icon|apple-touch-icon)" href="([^"]+)"', page)
            self.assertEqual(len(links), 3)
            self.assertIn("faya-mascot.svg", links[0])
            for link in links:
                self.assertTrue(os.path.isfile(os.path.join(folder, link)), link)

    def test_the_logo_page_and_zip(self):
        folder = os.path.join(self.out, "brand")
        with zipfile.ZipFile(os.path.join(folder, "togetherings-brand.zip")) as z:
            self.assertEqual(sorted(z.namelist()), sorted(
                "togetherings-brand/" + n for n in os.listdir(os.path.join(ROOT, "site", "brand"))))
        for code, place in (("en", folder), ("fr", os.path.join(self.out, "fr", "brand"))):
            text = open(os.path.join(place, "index.html"), encoding="utf-8").read()
            self.assertIn('<html lang="%s" class="teal">' % code, text)
            self.assertNotRegex(text, r"\{\w+\}")
            links = [u for u in re.findall(r'(?:href|src)="([^"]+)"', text) if not re.match(r"https?:|//", u)]
            shown = {u.rsplit("/", 1)[1] for u in links if u.endswith((".svg", "-512.png"))}
            here = {n for n in os.listdir(os.path.join(ROOT, "site", "brand")) if n.endswith((".svg", "-512.png"))}
            self.assertEqual(shown, here, "the page shows every logo")
            for link in links:   # every file and page it links to is on the site
                path = os.path.join(place, link)
                self.assertTrue(os.path.isfile(os.path.join(path, "index.html") if link.endswith("/") else path), link)
            self.assertEqual(len(re.findall('class="swatch"', text)), 9 + 9 + 3 + 2 * 13 * 2)
        self.assertIn('<a href="brand/">', self.en)
        self.assertIn("/fr/brand/</loc>", open(os.path.join(self.out, "sitemap.xml"), encoding="utf-8").read())

    def test_each_group_has_its_colours(self):
        self.assertIn('<html lang="en" class="plum">', self.en)
        self.assertRegex(self.en, r'<section class="[^"]*navy" id="make"')
        page = open(os.path.join(self.out, "brand", "index.html"), encoding="utf-8").read()
        self.assertIn('<html lang="en" class="teal">', page)
        order = [page.index("<h2>" + t) for t in ("The Togetherings logo", "The Faya Games logo", "The mascot")]
        self.assertEqual(order, sorted(order))
        self.assertEqual(page.count('<table class="colours">'), 2)

        def light(c):
            parts = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            parts = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in parts]
            return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
        for group in ("teal", "plum"):
            colours = build_hub.site_colours(group)
            for text, behind in (("ink", "bg"), ("ink", "card"), ("ink", "chip"), ("ink", "flash"), ("muted", "bg"),
                                 ("muted", "card"), ("link", "bg"), ("link", "card"), ("on-accent", "accent"),
                                 ("on-head", "head")):
                for mode in (0, 1):
                    a, b = sorted((light(colours[text][mode]), light(colours[behind][mode])))
                    self.assertGreaterEqual((b + 0.05) / (a + 0.05), 4.5, (group, text, behind, mode))

    def test_footer_shows_this_pages_views(self):
        self.assertIn('Source code on GitHub. <a href="brand/">Logo files</a> <span id="gc-views" style="display:none">Views for this page: '
                      '<span class="gc-views-n"></span> &middot; <a href="https://togetherings.goatcounter.com/">'
                      'stats by GoatCounter</a></span></p></footer>', self.en)
        self.assertIn('Code source sur GitHub. <a href="brand/">Fichiers du logo</a> <span id="gc-views" style="display:none">Vues de cette page&nbsp;: '
                      '<span class="gc-views-n"></span> &middot; <a href="https://togetherings.goatcounter.com/">'
                      'statistiques par GoatCounter</a></span></p></footer>', self.fr)
        for page in (self.en, self.fr):
            self.assertIn('base + "counter/" + encodeURIComponent(path) + ".json"', page)
            self.assertLess(page.index('id="gc-views"'), page.index('getElementById("gc-views")'))

    def test_no_placeholders_left(self):
        for page in (self.en, self.fr):
            leftover = set(re.findall(r"\{[a-z_]+\}", page)) - {"{name}", "{nothing}"}
            self.assertEqual(leftover, set())


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.hub = build_hub.load_json(os.path.join(ROOT, "hub.json"))

    def problems(self, **entry):
        return build_hub.check_entry(dict({"repo": "x", "shelves": ["music"]}, **entry), self.hub, "x")

    def test_good_entry(self):
        self.assertEqual(self.problems(kolibri={"categories": ["music"], "levels": ["lower_secondary"]}), [])

    def test_bad_entries(self):
        self.assertTrue(self.problems(shelves=["cooking"]))
        self.assertTrue(self.problems(shelves=[]))
        self.assertTrue(self.problems(themes=["space"]))
        self.assertTrue(self.problems(kolibri={"categories": ["geography"]}))
        self.assertTrue(self.problems(kolibri={"subjects": ["music"]}))
        self.assertTrue(self.problems(players="many"))
        self.assertTrue(self.problems(minutes="ten"))
        self.assertTrue(self.problems(colour="#fff"))
        self.assertTrue(self.problems(subtitle="Plain text"))
        self.assertTrue(self.problems(category="course"))
        self.assertTrue(self.problems(kind="listing"))              # a listing needs a category
        self.assertTrue(self.problems(listed="no"))

    def test_no_goatcounter_code_no_counting(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "s")
            build_hub.build(out, build_hub.LocalSource(REPOS), None, warn=lambda m: None, catalogue=CATALOGUE)
            for page in ("index.html", os.path.join("fr", "index.html")):
                text = open(os.path.join(out, page), encoding="utf-8").read()
                self.assertNotIn("goatcounter", text)

    def test_bad_goatcounter_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(build_hub.HubError):
                build_hub.build(os.path.join(tmp, "s"), build_hub.LocalSource(REPOS), "Not A Code",
                                warn=lambda m: None, catalogue=CATALOGUE)


if __name__ == "__main__":
    unittest.main()
