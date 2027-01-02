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
    {"repo": "word-game", "shelves": ["reading"], "themes": ["our-world", "puzzles"],
     "kolibri": {"categories": ["reading_and_writing"], "activities": ["practice"]}, "players": "solo"},
    {"repo": "map-game", "manifest": "game/edugame-hub.json", "shelves": ["geography"],
     "subtitle": {"en": "Map {nothing}"}, "players": "group"},
    {"repo": "later-game", "shelves": ["music"]},
    {"repo": "kit-repo", "kind": "listing", "category": "make", "title": {"en": "The kit", "fr": "Le kit"},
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

    def test_english_has_american_spelling(self):
        british = re.compile(r"\b\w*(colour|licence|maths\b|centre|metre\b|favourite|behaviour|programme|catalogue|grey\b|"
                             r"(organi|recogni|customi|speciali)s(e|ing|ation)|(label|travel|cancel)l(ed|ing))\w*", re.I)
        words = [w for key, w in build_hub.load_json(os.path.join(ROOT, "words", "en.json")).items()]
        hub = build_hub.load_json(os.path.join(ROOT, "hub.json"))
        words += [c["en"] for group in ("categories", "shelves", "themes") for c in hub[group]]
        for entry in build_hub.load_json(os.path.join(ROOT, "catalogue.json"))["entries"]:
            words += [entry[key]["en"] for key in ("title", "subtitle", "description") if key in entry]
        for name in os.listdir(os.path.join(ROOT, "pages", "en")):
            with open(os.path.join(ROOT, "pages", "en", name), encoding="utf-8") as f:
                words.append(re.sub(r"<[^>]+>|\{\w+\}", " ", f.read()))
        for text in words:
            self.assertNotRegex(text, british)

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
        cls.togetherings, cls.logos = os.path.join(cls.tmp.name, "togetherings"), {}
        shared = {c: {"head": "", "menu": "<p>its menu, %s</p>\n" % c, "footer": ""} for c in ("en", "fr")}
        build_hub.write_logos(cls.togetherings, build_hub.load_json(os.path.join(ROOT, "hub.json")), {"logos": shared})
        for code, place in (("en", "logos"), ("fr", os.path.join("fr", "logos"))):
            with open(os.path.join(cls.togetherings, place, "index.html"), encoding="utf-8") as f:
                cls.logos[code] = (place, f.read())
        cls.en = open(os.path.join(cls.out, "index.html"), encoding="utf-8").read()
        cls.fr = open(os.path.join(cls.out, "fr", "index.html"), encoding="utf-8").read()
        cls.pages = {}
        for code, top in (("en", cls.out), ("fr", os.path.join(cls.out, "fr"))):
            for name in ("", "offline", "make", "about"):
                with open(os.path.join(top, name, "index.html"), encoding="utf-8") as f:
                    cls.pages[code, name] = f.read()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_missing_manifest_is_left_out_with_a_note(self):
        self.assertEqual([i["id"] for i in self.items], ["word-game", "map-game", "kit-repo", "found-game"])
        self.assertTrue(any("later-game" in n for n in self.notes))

    def test_a_game_not_in_the_catalogue_is_found(self):
        found = [i for i in self.items if i["id"] == "found-game"][0]
        self.assertEqual(found["category"], "lesson")
        self.assertEqual(found["shelves"], ["music"])               # from Kolibri's "music" category
        self.assertEqual(found["subtitle"]["en"], "Music lessons")   # the subtitle word in lang/en.json
        self.assertIn('id="g-found-game" data-type="lesson" data-shelves="music"', self.en)
        # listed: false keeps a game off the hub, with a note.
        self.assertNotIn("hidden-game", [i["id"] for i in self.items])
        self.assertTrue(any("hidden-game" in n and "listed: false" in n for n in self.notes))

    def test_categories_are_sections_with_one_list_each(self):
        self.assertIn('<h2 id="c-lesson">Lessons</h2>', self.en)
        self.assertIn('<h2 id="c-game">Games</h2>', self.en)
        self.assertIn('<h2 id="c-lesson">Leçons</h2>', self.fr)
        self.assertNotIn('id="c-tool"', self.en)                     # no tools in this catalogue
        self.assertNotIn('data-type="tool"', self.en)
        self.assertLess(self.en.index('id="c-lesson"'), self.en.index('id="c-game"'))
        self.assertEqual(self.en.count('<ul class="list">'), 2)
        self.assertNotIn('id="g-kit-repo"', self.en)                 # things to make games with have their own page

    def test_the_filters_say_how_many(self):
        choice = '<label><input type="checkbox" data-of="%s" value="%s"> <span class="what">%s</span> <span class="many">%d</span></label>'
        self.assertIn(choice % ("subject", "music", "Music", 1), self.en)
        self.assertIn(choice % ("subject", "reading", "Lecture et écriture", 1), self.fr)
        self.assertNotIn('value="maths"', self.en)                   # nothing in it
        # Tags come after the subjects. Only the themes that are tags are there.
        self.assertIn(choice % ("tag", "puzzles", "Puzzles", 1), self.en)
        self.assertIn(choice % ("tag", "hub-required", "Hub required", 1), self.en)
        self.assertIn(choice % ("tag", "hub-required", "Hub requis", 1), self.fr)
        self.assertNotIn('value="our-world"', self.en)
        # Languages come last, each in its own language: en and en-GB are one.
        choice = choice.replace('class="what"', 'class="what" lang="%s"')
        for page in (self.en, self.fr):
            self.assertIn(choice % ("language", "en", "en", "English", 3), page)
            self.assertIn(choice % ("language", "fr", "fr", "Français", 1), page)
        self.assertNotIn('value="en-GB"', self.en)

    def test_the_filters_open_and_close(self):
        parts = re.findall(r'<details data-of="(\w+)"( open)?><summary><span class="what">([^<]+)</span>', self.en)
        self.assertEqual(parts, [("subject", " open", "Subjects"), ("tag", " open", "Tags"), ("language", "", "Languages")])
        self.assertIn('<span class="chosen" data-none="Filters">Filters</span>', self.en)
        self.assertIn('<span class="chosen" data-none="Filtres">Filtres</span>', self.fr)
        self.assertIn('data-one="{n} sélectionnée" data-more="{n} sélectionnées"', self.fr)

    def test_languages(self):
        self.assertRegex(self.en, 'id="g-word-game" [^>]*data-languages="en fr"')
        hub, words = build_hub.load_json(os.path.join(ROOT, "hub.json")), build_hub.load_words("en")
        tool = {"id": "t", "category": "tool", "shelves": [], "themes": [], "languages": ["fr", "de"]}
        game = {"id": "g", "category": "game", "shelves": [], "themes": [], "languages": ["en", "fr-CA"]}
        found = build_hub.filter_sections([tool, game], "en", words, hub)
        # A tool is counted for the languages it has, but one that only tools have isn't a choice.
        self.assertEqual(re.findall(r'value="(\w+)">.*?<span class="many">(\d)<', found[0]), [("en", "1"), ("fr", "2")])
        self.assertEqual(build_hub.plain("Ελληνικά ខ្មែរ"), "ελληνικα ខ្មែរ")      # accents only, as hub.js does

    def test_tags(self):
        # From the manifest's themes, and hub-required for every Server Game.
        self.assertRegex(self.en, 'id="g-word-game" [^>]*data-tags="puzzles"')
        self.assertRegex(self.en, 'id="g-map-game" [^>]*data-tags="hub-required"')
        self.assertRegex(self.en, 'id="g-found-game" [^>]*data-tags=""')
        self.assertEqual([i["themes"] for i in self.items if i["id"] == "map-game"], [["hub-required"]])

    def test_games_that_need_the_hub_come_last(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "s")
            entries = [CATALOGUE["entries"][1], CATALOGUE["entries"][0]]
            build_hub.build(out, build_hub.LocalSource(REPOS), warn=lambda m: None, catalogue={"entries": entries})
            page = open(os.path.join(out, "index.html"), encoding="utf-8").read()
        self.assertLess(page.index('id="g-word-game"'), page.index('id="g-map-game"'))

    def test_every_page_has_the_same_menu_and_footer(self):
        names = {"en": ["Games and tools", "Use offline", "Make your own", "Plans", "About"],
                 "fr": ["Jeux et outils", "Hors ligne", "Créer un jeu", "Projets (en anglais)", "À propos"]}
        for (code, name), page in self.pages.items():
            menu, drops = re.search(r'<ul id="menu-links">(.*?)<li class="drops">(.*?)</ul>', page, re.S).groups()
            self.assertEqual(re.findall(r">([^<>\n]+)</a>", menu), names[code], (code, name))
            self.assertEqual(menu.count('aria-current="page"'), 1)
            foot = re.search(r'<footer class="foot">(.*?)</footer>', page, re.S).group(1)
            for link in ("https://togetherings.org/", "https://github.com/togetherings-org",
                         "https://github.com/togetherings-org/plans/issues/new/choose"):
                self.assertIn('href="%s"' % link, foot)
            self.assertLess(foot.index("gc-views"), foot.index("https://togetherings.org/"))
            # Two drop-downs end the menu: our websites, in the page's language, and the languages.
            fr = "" if code == "en" else "fr/"
            self.assertEqual(re.findall(r"<summary>(?:<svg.*?</svg>)?([^<]+)</summary>", drops),
                             ["Our websites", "English"] if code == "en" else ["Nos sites", "Français"])
            self.assertEqual(re.findall(r'<a href="(https:[^"]+)"', drops),
                             ["https://faya.games/" + fr, "https://faya.spot/site/" + fr, "https://togetherings.org/" + fr])
            self.assertEqual(re.findall(r'<a href="https://([^"]+)" aria-current="true">', drops), ["faya.games/" + fr])
            self.assertEqual(re.findall(r'lang="\w\w" lang="(\w\w)"( aria-current="true")?>', drops),
                             [(c, ' aria-current="true"' if c == code else "") for c in ("en", "fr")])
            self.assertEqual(page.count("goatcounter.com/count"), 1)

    def test_a_project_can_stay_off_the_front_page(self):
        entry = {"repo": "ours", "kind": "listing", "category": "tool", "languages": ["en"], "title": {"en": "Ours"}, "release": False}
        for front in (True, False):
            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, "s")
                build_hub.build(out, build_hub.LocalSource(REPOS), warn=lambda m: None,
                                catalogue={"entries": CATALOGUE["entries"] + [dict(entry, front=front)]})
                with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                    self.assertEqual('id="g-ours"' in f.read(), front)
                with open(os.path.join(out, "catalogue.json"), encoding="utf-8") as f:       # the plans page still needs it
                    self.assertIn("ours", [i["id"] for i in json.load(f)["items"]])

    def test_every_link_inside_the_site_works(self):
        games = re.compile(r"^/(word-game|kit-repo|found-game|edugame-hub|edugame-kit|plans)/")
        for (code, name), page in self.pages.items():
            place = os.path.join(self.out, "" if code == "en" else code, name)
            ids = set(re.findall(r'\bid="([^"]+)"', page))
            for link in re.findall(r'(?:href|src)="([^"]+)"', page):
                if re.match(r"https?:|//|mailto:", link) or games.match(link) or re.search(r"plans/(#[\w-]+)?$", link):
                    continue
                path, _, part = link.partition("#")
                if not path:
                    self.assertIn(part, ids, (code, name))
                    continue
                full = os.path.normpath(os.path.join(place, path))
                self.assertTrue(os.path.isfile(os.path.join(full, "index.html") if os.path.isdir(full) else full),
                                (code, name, link))

    def test_both_languages_have_the_same_pages(self):
        """The French pages have the same parts and links as the English ones, in the same order (bold words apart)."""
        folder = os.path.join(ROOT, "pages")
        self.assertEqual(sorted(os.listdir(os.path.join(folder, "en"))), sorted(os.listdir(os.path.join(folder, "fr"))))
        shape = {}
        for code in ("en", "fr"):
            for name in ("offline", "make", "about"):
                with open(os.path.join(folder, code, name + ".html"), encoding="utf-8") as f:
                    text = re.sub(r"(https://(?:faya\.spot/site|togetherings\.org)/)fr/", r"\1", f.read())     # those websites' French pages
                shape[code, name] = re.findall(r"<(?!/|b>)(\w+)|href=\"([^\"]+)\"|(\{\w+\})|(<!-- \w+)", text)
        for name in ("offline", "make", "about"):
            self.assertEqual(shape["en", name], shape["fr", name], name)

    def test_downloads_come_from_the_release(self):
        page, fr = self.pages["en", "offline"], self.pages["fr", "offline"]
        base = "https://github.com/togetherings-org/word-game/releases/download/v1.1.0/"
        self.assertIn('href="%sword-game-all-languages-1.1.0.zip"' % base, page)
        self.assertIn('href="%sword-game-standalone-1.1.0.zip"' % base, page)
        self.assertIn("2.0 MB", page)
        self.assertIn("2,0&nbsp;Mo", fr)
        self.assertNotIn("icons.zip", page)
        self.assertIn("Download coming soon", page)                  # found-game has no release
        self.assertNotIn("Map {nothing}", page)                      # a Server Game isn't in the list
        # Kiwix is "coming soon" until a game's release has a Kiwix file.
        self.assertIn("Coming soon", page)
        self.assertNotIn('id="kiwix"', page)
        self.assertNotIn("<!--", re.sub(r"<!-- Visits.*?-->", "", page))
        files = {"a-1.0.zip": 5, "a-1.0-icons.zip": 1, "a_1.0.zim": 9}
        found = build_hub.release_files(files, "https://x/", "a")
        self.assertEqual({k: v["url"] for k, v in found.items()}, {"zip": "https://x/a-1.0.zip", "zim": "https://x/a_1.0.zim"})

    def test_the_roadmaps_menu_and_footer(self):
        with open(os.path.join(self.out, "shared.json"), encoding="utf-8") as f:
            plans = json.load(f)["plans"]
        self.assertIn('<a href="/plans/" aria-current="page">Plans</a>', plans["menu"])
        self.assertIn('href="/make/"', plans["menu"])
        self.assertIn('href="/site.css"', plans["head"])
        self.assertIn("goatcounter.com/count", plans["head"])
        self.assertIn('id="gc-views"', plans["footer"])
        self.assertNotRegex("".join(plans.values()), r'(?:href|src)="(?!/|https:)')   # works from any address

    def test_long_descriptions_are_cut_between_words(self):
        self.assertEqual(build_hub.in_short("Find places. More."), "Find places.")
        # A card has each word of the description once: opening Details shows the rest in place of the "…".
        self.assertEqual(build_hub.about_text("Find <places>."), '<p class="about">Find &lt;places&gt;.</p>')
        self.assertEqual(build_hub.about_text("Find places. More."),
                         '<p class="about">Find places.<span class="rest"> More.</span></p>')
        long = build_hub.about_text("word " * 40 + "end.")
        self.assertRegex(long, r'^<p class="about">(word )+word<span class="cut">…</span><span class="rest"> word.* end\.</span></p>$')
        self.assertEqual(long.count("word"), 40)
        short = build_hub.in_short("word " * 40)
        self.assertLess(len(short), 97)
        self.assertTrue(short.endswith("word…"))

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

    def test_links(self):
        self.assertIn('href="/word-game/"', self.en)          # its own site
        self.assertIn('href="/word-game/?lang=fr"', self.fr)
        self.assertIn('https://github.com/togetherings-org/word-game/releases/latest', self.en)
        self.assertIn('<p class="needs">Edugame Hub required</p>', self.en)
        self.assertNotIn("/map-game/", self.en)                # a Server Game has no site
        self.assertNotIn("map-game/releases", self.en)         # and no release yet
        self.assertNotIn("Try next", self.en)
        self.assertIn('<a href="plans/#word-game">What&#x27;s next</a>', self.en)
        self.assertIn('<a href="../plans/#word-game" hreflang="en">La suite (en anglais)</a>', self.fr)
        self.assertIn('href="../hub.css"', self.fr)
        self.assertIn('src="../icons/word-game.svg"', self.fr)
        self.assertTrue(os.path.exists(os.path.join(self.out, "icons", "word-game.svg")))

    def test_what_a_listing_is_based_on(self):
        hub, words = build_hub.load_json(os.path.join(ROOT, "hub.json")), build_hub.load_words("fr")
        entry = {"repo": "ours", "kind": "listing", "category": "tool", "languages": ["en"], "title": {"en": "Ours"}, "icon": "others/calibre-web.png",
                 "based_on": {"name": "Theirs", "url": "https://example.org/theirs"}, "release": False}
        self.assertEqual(build_hub.check_entry(entry, hub, "x"), [])
        item = build_hub.load_item(entry, hub, build_hub.LocalSource(REPOS), None)
        self.assertIn('<a href="https://example.org/theirs">Basé sur Theirs</a>', build_hub.card(item, "fr", words, hub, "../"))
        self.assertIn("based_on must be", build_hub.check_entry(dict(entry, based_on="Theirs"), hub, "x")[0])
        self.assertTrue(os.path.isfile(os.path.join(self.out, "others", "calibre-web.png")))
        self.assertFalse(os.path.exists(os.path.join(self.out, "others", "README.md")))      # only the pictures
        # Every picture there says whose it is.
        with open(os.path.join(ROOT, "site", "others", "README.md"), encoding="utf-8") as f:
            credits = f.read()
        for name in os.listdir(os.path.join(self.out, "others")):
            self.assertIn("`%s`" % name, credits)

    def test_a_listing_with_a_page_on_another_website(self):
        hub, words = build_hub.load_json(os.path.join(ROOT, "hub.json")), build_hub.load_words("fr")
        entry = {"repo": "ours", "kind": "listing", "category": "tool", "languages": ["en"], "title": {"en": "Ours"}, "release": False,
                 "page": {"en": "https://faya.spot/site/ours/", "fr": "https://faya.spot/site/fr/ours/"},
                 "plans": "https://faya.spot/site/plans/#ours"}
        self.assertEqual(build_hub.check_entry(entry, hub, "x"), [])
        item = build_hub.load_item(entry, hub, build_hub.LocalSource(REPOS), None)
        card = build_hub.card(item, "fr", words, hub, "../")
        self.assertIn('<h3 class="card-title"><a href="https://faya.spot/site/fr/ours/">Ours</a></h3>', card)
        self.assertIn('<a class="button" href="https://faya.spot/site/fr/ours/">', card)
        self.assertIn('<a href="https://faya.spot/site/plans/#ours" hreflang="en">', card)
        self.assertEqual(build_hub.public_catalogue([item], hub)["items"][0]["site"], "https://faya.spot/site/ours/")
        for bad in ({"page": "https://faya.spot/site/ours/"}, {"page": {"en": "https://faya.spot/site/ours/"}}, {"plans": "here"}):
            self.assertEqual(len(build_hub.check_entry(dict(entry, **bad), hub, "x")), 1)

    def test_languages_listed_once_each(self):
        self.assertIn("English, Français", self.en)
        self.assertNotIn("English, English", self.en)

    def test_json_ld(self):
        graph = ld_of(self.en)["@graph"]
        self.assertEqual(graph[0]["@type"], "WebSite")
        games = [g for g in graph if "LearningResource" in g.get("@type", [])]
        self.assertEqual([g["name"] for g in games], ["Word game", "Map game", "Found game"])
        self.assertEqual([g["learningResourceType"] for g in games], ["game", "game", "lesson"])
        self.assertEqual(games[2]["@type"], "LearningResource")
        word = games[0]
        self.assertEqual(word["url"], "https://faya.games/word-game/")
        self.assertEqual(word["inLanguage"], ["en", "en-GB", "fr"])
        self.assertEqual(word["version"], "1.1.0")
        self.assertEqual(word["license"], "https://opensource.org/license/mit")
        self.assertEqual(word["description"], "Guess the word </script> & more.")   # escaped in the page...
        self.assertEqual(self.en.count("</script>"), self.en.count("<script"))      # ...so it can't end the block
        self.assertEqual(ld_of(self.fr)["@graph"][1]["name"], "Jeu de mots")
        self.assertEqual(word["author"]["name"], "Togetherings")
        self.assertEqual(word["author"]["url"], "https://togetherings.org/")

    def test_other_files(self):
        data = json.load(open(os.path.join(self.out, "catalogue.json"), encoding="utf-8"))
        self.assertEqual(data["items"][0]["site"], "https://faya.games/word-game/")
        self.assertEqual(data["items"][0]["kolibri"]["categories"], ["reading_and_writing"])
        sitemap = open(os.path.join(self.out, "sitemap.xml"), encoding="utf-8").read()
        self.assertIn("<loc>https://faya.games/fr/</loc>", sitemap)
        self.assertIn("<loc>https://faya.games/word-game/</loc>", sitemap)
        self.assertIn("<loc>https://faya.games/fr/make/</loc>", sitemap)
        self.assertEqual(sitemap.count("/plans/</loc>"), 1)

    def test_a_renamed_games_old_address_goes_to_the_new_one(self):
        with tempfile.TemporaryDirectory() as out:
            hub = {"moved": {"old-game": "word-game"}, "languages": ["en", "fr"], "url": "https://faya.games/"}
            manifest = json.dumps({"languages": ["en", "fr"], "packages": [{"id": "one"}]}).encode()
            source = type("Source", (), {"read": lambda self, repo, path: manifest})()
            build_hub.write_moved(out, hub, source)
            for place in ("", "en/", "fr/", "en/one/", "fr/one/"):
                with open(os.path.join(out, "old-game", place, "index.html"), encoding="utf-8") as f:
                    self.assertIn('content="0; url=https://faya.games/word-game/%s"' % place, f.read())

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
        """The files stay at /brand/, and Togetherings' website gets the page, with its own menu and footer."""
        folder = os.path.join(self.out, "brand")
        for place, address in ((folder, "https://togetherings.org/logos/"), (os.path.join(self.out, "fr", "brand"), "https://togetherings.org/fr/logos/")):
            with open(os.path.join(place, "index.html"), encoding="utf-8") as f:
                self.assertIn('content="0; url=%s"' % address, f.read())
        with zipfile.ZipFile(os.path.join(folder, "togetherings-brand.zip")) as z:
            self.assertEqual(sorted(z.namelist()), sorted(
                "togetherings-brand/" + n for n in os.listdir(os.path.join(ROOT, "site", "brand"))))
        for code, (place, text) in self.logos.items():
            self.assertIn('<html lang="%s" class="teal">' % code, text)
            self.assertIn("<p>its menu, %s</p>" % code, text)
            self.assertNotRegex(text, r"\{\w+\}")
            links = [u for u in re.findall(r'(?:href|src)="([^"]+)"', text.split("<main", 1)[1])
                     if not re.match(r"https?:|//", u)]
            shown = {u.rsplit("/", 1)[1] for u in links if u.endswith((".svg", "-512.png"))}
            here = {n for n in os.listdir(os.path.join(ROOT, "site", "brand")) if n.endswith((".svg", "-512.png"))}
            self.assertEqual(shown, here, "the page shows every logo")
            for link in links:   # every file and page it links to is on the site
                self.assertTrue(os.path.isfile(os.path.join(self.togetherings, link.lstrip("/"))), link)
            self.assertEqual(len(re.findall('class="swatch"', text)), 9 + 9 + 3 + 6 + 4 * 12 * 2)
            self.assertEqual(len(re.findall(r'<details class="fold">\n<summary>[^<]+</summary>\n<p>[^<]+</p>\n<table', text)), 4)
        self.assertTrue(os.path.isfile(os.path.join(self.togetherings, "logos", "hub.css")))

    def test_each_group_has_its_colours(self):
        self.assertIn('<html lang="en" class="plum">', self.en)
        self.assertIn('<html lang="en" class="navy">', self.pages["en", "make"])
        page = self.logos["en"][1]
        order = [page.index("<h2>" + t) for t in ("The Togetherings logo", "The Faya Games logo", "The Faya Spot logo",
                                                       "The Edugame logos")]
        self.assertEqual(order, sorted(order))
        self.assertEqual(page.count('<table class="colours">'), 4)

        def light(c):
            parts = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            parts = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in parts]
            return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
        for group in ("teal", "plum", "navy", "sun"):
            colours = build_hub.site_colours(group)
            for text, behind in (("ink", "bg"), ("ink", "card"), ("ink", "chip"), ("muted", "bg"),
                                 ("muted", "card"), ("link", "bg"), ("link", "card"), ("on-accent", "accent"),
                                 ("on-head", "head")):
                for mode in (0, 1):
                    a, b = sorted((light(colours[text][mode]), light(colours[behind][mode])))
                    self.assertGreaterEqual((b + 0.05) / (a + 0.05), 4.5, (group, text, behind, mode))

    def test_every_page_has_the_theme_chooser(self):
        for (code, name), page in self.pages.items():
            self.assertEqual(page.count('id="theme"'), 1)
            self.assertIn('<label for="theme">%s</label>' % {"en": "Theme", "fr": "Thème"}[code], page)
            # The theme is set after the last stylesheet and before anything shows.
            self.assertLess(page.rindex('rel="stylesheet"'), page.index("window.fayaTheme"))
            self.assertLess(page.index("window.fayaTheme"), page.index('<nav class="menu"'))
            self.assertLess(page.index('id="theme"'), page.index('fayaTheme(document'))
        with open(os.path.join(self.out, "shared.json"), encoding="utf-8") as f:
            plans = json.load(f)["plans"]
        self.assertIn("window.fayaTheme", plans["menu"])
        self.assertIn('id="theme"', plans["footer"])

    def test_every_page_has_the_snow(self):
        for (code, name), page in self.pages.items():
            root = "../" * ((code != "en") + (name != ""))
            self.assertEqual(page.count('<script src="%ssnow.js" defer></script>' % root), 1)
            # Its box is in the theme chooser's line, hidden until snow.js shows it in December.
            line = re.search(r'<p class="theme" hidden>.*</p>', page).group()
            self.assertIn('<label class="snow" hidden><input type="checkbox" id="snow" autocomplete="off"> %s</label>'
                          % {"en": "Snow", "fr": "Neige"}[code], line)
        self.assertTrue(os.path.exists(os.path.join(self.out, "snow.js")))
        with open(os.path.join(self.out, "shared.json"), encoding="utf-8") as f:
            plans = json.load(f)["plans"]
        self.assertIn('<script src="/snow.js" defer></script>', plans["head"])
        self.assertIn('id="snow"', plans["footer"])

    def test_dark_colours_are_where_the_chooser_finds_them(self):
        for name in ("site.css", "hub.css"):
            with open(os.path.join(ROOT, "site", name), encoding="utf-8") as f:
                css = re.sub(r"/\*.*?\*/", "", f.read(), flags=re.S)
            self.assertEqual(css.count("prefers-color-scheme"), css.count("\n@media (prefers-color-scheme: dark) {"), name)

    def test_teal_has_its_own_background(self):
        teal, plum = build_hub.site_colours("teal"), build_hub.site_colours("plum")
        self.assertNotEqual(teal["bg"][0], plum["bg"][0])
        self.assertEqual(teal["bg"][1], plum["bg"][1])

    def test_footer_shows_this_pages_views(self):
        self.assertIn('<p id="gc-views" style="display:none">Views for this page: <span class="gc-views-n"></span> &middot; '
                      '<a href="https://togetherings.goatcounter.com/">Stats by GoatCounter</a></p>', self.en)
        self.assertIn('<p id="gc-views" style="display:none">Vues de cette page&nbsp;: <span class="gc-views-n"></span> '
                      '&middot; <a href="https://togetherings.goatcounter.com/">Statistiques par GoatCounter</a></p>', self.fr)
        for page in self.pages.values():
            self.assertIn('base + "counter/" + encodeURIComponent(path) + ".json"', page)
            self.assertIn("?start=2026-01-01", page)      # asks again after a 0, which GoatCounter keeps for four hours
            self.assertLess(page.index('id="gc-views"'), page.index('getElementById("gc-views")'))

    def test_no_placeholders_left(self):
        for page in self.pages.values():
            leftover = set(re.findall(r"\{[a-z_]+\}", page)) - {"{name}", "{nothing}", "{n}"}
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
        self.assertTrue(self.problems(minutes=10))
        self.assertTrue(self.problems(colour="#fff"))
        self.assertTrue(self.problems(subtitle="Plain text"))
        self.assertTrue(self.problems(category="course"))
        self.assertTrue(self.problems(kind="listing"))              # a listing needs a category
        self.assertTrue(self.problems(listed="no"))
        self.assertTrue(self.problems(kind="listing", category="tool"))      # nor without its languages
        self.assertTrue(self.problems(kind="listing", category="tool", languages=["xx"]))
        self.assertTrue(self.problems(languages=["en"]))            # a game's are in its manifest
        self.assertEqual(self.problems(kind="listing", category="tool", languages=["en", "pt-BR"]), [])
        self.assertEqual(self.problems(kind="listing", category="make"), [])

    def test_no_goatcounter_code_no_counting(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "s")
            build_hub.build(out, build_hub.LocalSource(REPOS), None, warn=lambda m: None, catalogue=CATALOGUE)
            for page in ("index.html", os.path.join("fr", "index.html")):
                text = open(os.path.join(out, page), encoding="utf-8").read()
                self.assertNotIn("goatcounter", text)
                self.assertNotIn("gc-views", text)

    def test_bad_goatcounter_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(build_hub.HubError):
                build_hub.build(os.path.join(tmp, "s"), build_hub.LocalSource(REPOS), "Not A Code",
                                warn=lambda m: None, catalogue=CATALOGUE)


if __name__ == "__main__":
    unittest.main()
