# togetherings-org.github.io
"""Build the hub site (togetherings-org.github.io) from the catalogue and each repository's manifest.

    python tools/build_hub.py -o _site                 read the repositories on GitHub
    python tools/build_hub.py -o _site --from DIR      read local copies (DIR/<repo>/...), for tests

What comes from where:
- hub.json: the site's name (the suite name: change it here only), who makes it, its address, its languages, and the
  shelves (subjects) and themes the games are sorted into.
- catalogue.json: one entry per game, tool, or kit, with what the manifests don't have yet (subtitle,
  shelves, themes, Kolibri's labels, players, "try next" links). A manifest's own "catalogue" section, when
  it has one, replaces the entry's fields.
- Each repository (main branch, or hub.json's "ref"): the manifest (edugame.json or edugame-hub.json) for
  the kind of game, languages, version, icon, and colour; lang/<code>.json for the title and description in
  each language; .github/workflows/pages.yml to know the game has its own site at /<repo>/.
- GitHub's releases: the latest release, for the download link.

The pages describe every game with schema.org's LearningResource in JSON-LD, for search engines. The build
also writes catalogue.json, the same data in one file, for other tools (a Kolibri channel, the games page).

Standard library only.
"""

import argparse
import html
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# Kolibri's labels (le-utils, le_utils/constants/labels), by their constant names in lower case. Kolibri's
# Learn page filters by these, and a channel made with ricecooker uses them.
KOLIBRI_LABELS = {
    "categories": {
        "algebra", "anthropology", "arithmetic", "arts", "astronomy", "biology", "calculus", "chemistry",
        "civic_education", "computer_science", "current_events", "daily_life", "dance", "digital_literacy",
        "diversity", "drama", "earth_science", "entrepreneurship", "environment", "financial_literacy",
        "for_teachers", "foundations", "foundations_logic_and_critical_thinking", "geometry", "guides",
        "history", "industry_and_sector_specific", "language_learning", "learning_skills", "lesson_plans",
        "literacy", "literature", "logic_and_critical_thinking", "mathematics", "mechanical_engineering",
        "media_literacy", "mental_health", "music", "numeracy", "physics", "political_science",
        "professional_skills", "programming", "public_health", "reading_and_writing", "reading_comprehension",
        "school", "sciences", "skills_training", "social_sciences", "sociology", "statistics",
        "technical_and_vocational_training", "tools_and_software_training", "visual_art", "web_design", "work",
        "writing",
    },
    "levels": {"basic_skills", "lower_primary", "lower_secondary", "preschool", "professional", "tertiary",
               "upper_primary", "upper_secondary", "work_skills"},
    "activities": {"create", "explore", "listen", "practice", "read", "reflect", "watch"},
    "needs": {"for_beginners", "internet", "materials", "other_supplies", "paper_pencil", "peers", "people",
              "prior_knowledge", "special_software", "teacher"},
    "accessibility": {"alt_text", "audio_description", "captions_subtitles", "high_contrast", "sign_language",
                      "tagged_pdf"},
}

PLAYERS = ("solo", "group", "both")
# "game": described by its manifest (edugame.json or edugame-hub.json). "listing": described here, in catalogue.json
# (a tool or kit with no manifest). "kit" is the old name for a listing in "Make your own".
KINDS = ("game", "listing", "kit")
# What each thing is: hub.json's "categories" (lesson, game, tool), and "make" for things to make your own games with.
MAKE = "make"
ENTRY_KEYS = {"repo", "id", "manifest", "kind", "category", "shelves", "themes", "subtitle", "kolibri", "players",
              "minutes", "try_next", "title", "description", "release", "listed"}
# What a manifest's "catalogue" section may set (the rest comes from the manifest itself).
MANIFEST_CATALOGUE_KEYS = {"category", "shelves", "themes", "subtitle", "kolibri", "players", "minutes", "try_next",
                           "listed"}
# Where a repository found on its own (not in catalogue.json) may have its manifest.
MANIFEST_PATHS = ("edugame.json", "game/edugame.json")

# Each language's name in itself. The cards list a game's languages once each (en and en-GB are English).
AUTONYMS = {
    "en": "English", "fr": "Français", "es": "Español", "pt": "Português", "sw": "Kiswahili",
    "id": "Bahasa Indonesia", "kri": "Krio", "ar": "العربية", "de": "Deutsch", "ha": "Hausa", "yo": "Yorùbá",
}

GOATCOUNTER_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,49}$")


class HubError(Exception):
    pass


# ---------------------------------------------------------------- where the repositories are read from

class LocalSource:
    """Local copies of the repositories: DIR/<repo>/<path>. DIR/releases.json may map repo -> latest tag."""

    def __init__(self, root):
        self.root = root
        path = os.path.join(root, "releases.json")
        self.releases = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}

    def repos(self):
        return sorted(d for d in os.listdir(self.root) if os.path.isdir(os.path.join(self.root, d)))

    def read(self, repo, path):
        full = os.path.join(self.root, repo, *path.split("/"))
        if not os.path.isfile(full):
            return None
        with open(full, "rb") as f:
            return f.read()

    def latest_release(self, repo):
        return self.releases.get(repo)


class GitHubSource:
    """The repositories on GitHub, at one branch (raw files), and their latest releases (GitHub's API)."""

    def __init__(self, owner, ref="main", token=None):
        self.owner, self.ref, self.token = owner, ref, token

    def _get(self, url, api=False):
        headers = {"User-Agent": "togetherings-hub"}
        if api:
            headers["Accept"] = "application/vnd.github+json"
            if self.token:
                headers["Authorization"] = "Bearer " + self.token
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise HubError("%s answered %s" % (url, e.code))

    def repos(self):
        """The organization's public repositories, without forks and archived ones."""
        data = self._get("https://api.github.com/orgs/%s/repos?type=public&per_page=100" % self.owner, api=True)
        return sorted(r["name"] for r in json.loads(data or b"[]") if not r.get("fork") and not r.get("archived"))

    def read(self, repo, path):
        return self._get("https://raw.githubusercontent.com/%s/%s/%s/%s" % (self.owner, repo, self.ref, path))

    def latest_release(self, repo):
        data = self._get("https://api.github.com/repos/%s/%s/releases/latest" % (self.owner, repo), api=True)
        return json.loads(data)["tag_name"] if data else None


# ---------------------------------------------------------------- reading the catalogue

def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_hub(hub):
    problems = []
    for key in ("name", "maker", "url", "github", "languages", "categories", "shelves", "themes"):
        if key not in hub:
            problems.append("hub.json needs %r." % key)
    if problems:
        raise HubError("\n".join(problems))
    if not hub["url"].endswith("/"):
        problems.append("hub.json's url must end with /.")
    for group in ("categories", "shelves", "themes"):
        for item in hub[group]:
            for code in hub["languages"]:
                if not item.get(code):
                    problems.append("hub.json: %s %r has no name in %s." % (group, item.get("id"), code))
    for shelf in hub["shelves"]:
        for name in shelf.get("kolibri", []):
            if name not in KOLIBRI_LABELS["categories"]:
                problems.append("hub.json: shelf %r: %r isn't one of Kolibri's categories." % (shelf["id"], name))
    if problems:
        raise HubError("\n".join(problems))


def check_entry(entry, hub, where):
    """Problems with one entry's own fields (the catalogue's or a manifest's catalogue section)."""
    problems = []
    shelves = {s["id"] for s in hub["shelves"]}
    themes = {t["id"] for t in hub["themes"]}
    for key in entry:
        if key not in ENTRY_KEYS:
            problems.append("%s: unknown field %r." % (where, key))
    if entry.get("kind", "game") not in KINDS:
        problems.append("%s: kind must be one of %s." % (where, ", ".join(KINDS)))
    categories = [c["id"] for c in hub["categories"]] + [MAKE]
    if "category" in entry and entry["category"] not in categories:
        problems.append("%s: category must be one of %s." % (where, ", ".join(categories)))
    if entry.get("kind") == "listing" and entry.get("category") not in categories:
        problems.append("%s: a listing needs a category (%s)." % (where, ", ".join(categories)))
    if "listed" in entry and not isinstance(entry["listed"], bool):
        problems.append("%s: listed must be true or false." % where)
    for s in entry.get("shelves", []):
        if s not in shelves:
            problems.append("%s: no shelf %r in hub.json." % (where, s))
    for t in entry.get("themes", []):
        if t not in themes:
            problems.append("%s: no theme %r in hub.json." % (where, t))
    if "shelves" in entry and not entry["shelves"]:
        problems.append("%s: shelves can't be empty (leave it out: the subjects come from Kolibri's categories)." % where)
    for group, names in (entry.get("kolibri") or {}).items():
        if group not in KOLIBRI_LABELS:
            problems.append("%s: kolibri labels are %s, not %r." % (where, ", ".join(sorted(KOLIBRI_LABELS)), group))
            continue
        for n in names:
            if n not in KOLIBRI_LABELS[group]:
                problems.append("%s: %r isn't one of Kolibri's %s." % (where, n, group))
    if "players" in entry and entry["players"] not in PLAYERS:
        problems.append("%s: players must be one of %s." % (where, ", ".join(PLAYERS)))
    if "minutes" in entry and not (isinstance(entry["minutes"], int) and 0 < entry["minutes"] < 600):
        problems.append("%s: minutes must be a whole number of minutes." % where)
    for key in ("subtitle", "title", "description"):
        if key in entry and not isinstance(entry[key], dict):
            problems.append('%s: %s must be like {"en": "...", "fr": "..."}.' % (where, key))
    return problems


def words_in(folder, source, repo, code):
    """A game's lang/<code>.json, or {}."""
    data = source.read(repo, (folder + "/" if folder else "") + "lang/%s.json" % code)
    return json.loads(data) if data else {}


def text_of(value, code, fallback="en"):
    """A {"en": ..., "fr": ...} value in one language, falling back to English."""
    if isinstance(value, dict):
        return value.get(code) or value.get(fallback) or ""
    return value or ""


def load_item(entry, hub, source, warn):
    """One catalogue entry, filled in from its repository. None when its manifest isn't on the branch yet."""
    repo = entry["repo"]
    item_id = entry.get("id") or repo
    kind = entry.get("kind", "game")
    if kind == "kit":                    # the old name: a listing in "Make your own"
        kind = "listing"
        entry = dict(entry, category=entry.get("category", MAKE))
    item = {"id": item_id, "repo": repo, "kind": kind, "shelves": [], "themes": [], "kolibri": {},
            "try_next": [], "repo_url": "https://github.com/%s/%s" % (hub["github"], repo)}
    fields = dict(entry)
    words_by_code = {}

    manifest = None
    if kind == "game":
        path = entry.get("manifest", "edugame.json")
        data = source.read(repo, path)
        if data is None:
            warn("%s: no %s in %s yet, so it isn't on the hub." % (item_id, path, repo))
            return None
        manifest = json.loads(data)
        own = manifest.get("catalogue")
        if own:
            where = "%s's %s catalogue section" % (repo, path)
            extra = [k for k in own if k not in MANIFEST_CATALOGUE_KEYS]
            problems = ["%s: %r isn't set there (only %s)." % (where, k, ", ".join(sorted(MANIFEST_CATALOGUE_KEYS)))
                        for k in extra]
            fields.update(own)
            problems += check_entry(fields, hub, where)
            if problems:
                raise HubError("\n".join(problems))
            if own.get("listed") is False:
                warn("%s: its catalogue section says listed: false, so it isn't on the hub." % item_id)
                return None
        folder = os.path.dirname(path)
        item["type"] = manifest.get("type", "saved")
        item["version"] = manifest.get("version")
        item["license"] = manifest.get("license")
        item["color"] = manifest.get("color")
        langs = manifest.get("languages") or [manifest.get("language", "en")]
        item["languages"] = langs
        item["title"], item["description"] = {}, {}
        for code in hub["languages"]:
            w = words_in(folder, source, repo, code)        # {} when the game has no lang/<code>.json
            words_by_code[code] = w
            item["title"][code] = w.get("title") or manifest.get("title") or entry.get("title", {}).get(code)
            item["description"][code] = w.get("description") or manifest.get("description") or ""
        if not item["title"]["en"]:
            raise HubError("%s: no title in %s's lang/en.json or manifest." % (item_id, repo))
        for code in hub["languages"]:
            item["title"][code] = item["title"][code] or item["title"]["en"]
            item["description"][code] = item["description"][code] or item["description"]["en"]
        icon = manifest.get("icon")
        if icon and os.path.splitext(icon)[1].lower() in (".svg", ".png"):
            data = source.read(repo, (folder + "/" if folder else "") + icon)
            if data:
                item["icon_bytes"] = data
                item["icon"] = "icons/%s%s" % (item_id, os.path.splitext(icon)[1].lower())
        # A game made with Edugame Kit that publishes its own site has it at /<repo>/.
        if item["type"] != "server" and source.read(repo, ".github/workflows/pages.yml") is not None:
            item["site"] = "/%s/" % repo
    else:
        item["type"] = "listing"
        item["title"] = {c: text_of(entry.get("title"), c) for c in hub["languages"]}
        item["description"] = {c: text_of(entry.get("description"), c) for c in hub["languages"]}
        item["languages"] = []
        # A kit or tool with its own site (docs, an example) has it at /<repo>/ too.
        if source.read(repo, ".github/workflows/pages.yml") is not None:
            item["site"] = "/%s/" % repo

    for key in ("shelves", "themes", "kolibri", "players", "minutes", "try_next"):
        if key in fields:
            item[key] = fields[key]
    item["category"] = fields.get("category") or (MAKE if kind == "listing" else "game")
    # The subject: the shelves whose Kolibri categories the game has, unless it names its shelves itself.
    if "shelves" not in fields and item["category"] != MAKE:
        mine = set(item["kolibri"].get("categories", []))
        item["shelves"] = [s["id"] for s in hub["shelves"] if mine & set(s.get("kolibri", []))]
    # The subtitle: a "subtitle" word in the game's lang files, else the catalogue's.
    item["subtitle"] = {c: words_by_code.get(c, {}).get("subtitle") or text_of(fields.get("subtitle"), c)
                        for c in hub["languages"]}
    if entry.get("release", True):
        tag = source.latest_release(repo)
        if tag:
            item["release"] = tag
            item["download"] = "%s/releases/latest" % item["repo_url"]
    return item


def load_catalogue(hub, catalogue, source, warn):
    problems = []
    ids = set()
    for n, entry in enumerate(catalogue["entries"], 1):
        where = "catalogue.json entry %d (%s)" % (n, entry.get("id") or entry.get("repo"))
        if "repo" not in entry:
            problems.append("%s: needs a repo." % where)
            continue
        problems += check_entry(entry, hub, where)
        key = (entry.get("id") or entry["repo"], entry.get("kind", "game"))
        if key in ids:
            problems.append("%s: listed twice." % where)
        ids.add(key)
    if problems:
        raise HubError("\n".join(problems))
    entries = list(catalogue["entries"]) + discover(catalogue, source, warn)
    items = [i for i in (load_item(e, hub, source, warn) for e in entries) if i]
    games = {i["id"] for i in items if i["kind"] == "game"}
    for item in items:
        missing = [t for t in item["try_next"] if t not in games]
        for t in missing:
            warn("%s: try next %r isn't on the hub (yet), so it's left out." % (item["id"], t))
        item["try_next"] = [t for t in item["try_next"] if t in games and t != item["id"]]
    return items


def discover(catalogue, source, warn):
    """Entries for repositories that catalogue.json doesn't name but that have a manifest (a game made with the
    kit): every new game of the organization's is on the hub without a change here."""
    named = {e["repo"] for e in catalogue["entries"]}
    found = []
    for repo in source.repos():
        if repo in named:
            continue
        for path in MANIFEST_PATHS:
            data = source.read(repo, path)
            if data is None:
                continue
            entry = {"repo": repo}
            if path != "edugame.json":
                entry["manifest"] = path
            if not json.loads(data).get("catalogue"):
                warn("%s: found on its own, with no catalogue section in %s yet, so it's under More." % (repo, path))
            found.append(entry)
            break
    return found


# ---------------------------------------------------------------- the pages

def esc(text):
    return html.escape(text or "", quote=True)


def fill(template, **values):
    for k, v in values.items():
        template = template.replace("{%s}" % k, str(v))
    return template


def language_names(codes):
    names = []
    for code in codes:
        base = code.split("-")[0].lower()
        name = AUTONYMS.get(base, code)
        if name not in names:
            names.append(name)
    return names


def name_of(group, item_id, code, hub):
    for g in hub[group]:
        if g["id"] == item_id:
            return g[code]
    return item_id


def plain(text):
    """Lower case without accents, for the search box (hub.js does the same to what's typed)."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def card(item, code, words, hub, items_by_id, first_seen, level=3):
    title = item["title"][code]
    subtitle = item["subtitle"].get(code, "")
    themes = item["themes"]
    search = " ".join([title, subtitle, item["description"][code]]
                      + [name_of("shelves", s, code, hub) for s in item["shelves"]]
                      + [name_of("themes", t, code, hub) for t in themes]
                      + language_names(item["languages"]))
    anchor = "g-" + item["id"]
    attrs = ' data-themes="%s" data-shelves="%s" data-search="%s"' % (
        esc(" ".join(themes)), esc(" ".join(item["shelves"])), esc(plain(search)))
    if anchor not in first_seen:
        attrs = ' id="%s"' % anchor + attrs
        first_seen.add(anchor)
    style = ' style="--c: %s"' % esc(item["color"]) if item.get("color") else ""
    lang_param = "" if code == "en" else "?lang=" + code
    main_link = (item["site"] + ("" if item["type"] == "listing" else lang_param)) if item.get("site") else item["repo_url"]

    if item.get("icon"):
        picture = '<img class="icon" src="%s%s" alt="" width="56" height="56">' % ("{root}", esc(item["icon"]))
    else:
        picture = '<span class="icon letter" aria-hidden="true">%s</span>' % esc(title[:1])
    out = ['<li class="card"%s%s>' % (attrs, style),
           '<div class="card-top">%s<div>' % picture,
           '<h%d class="card-title"><a href="%s">%s</a></h%d>' % (level, esc(main_link), esc(title), level)]
    if subtitle:
        out.append('<p class="subtitle">%s</p>' % esc(subtitle))
    out.append('</div></div>')
    if item["description"][code]:
        out.append('<p class="desc">%s</p>' % esc(item["description"][code]))

    facts = []
    if item["type"] in ("scored", "saved", "server"):
        facts.append(words["kind_" + item["type"]])
    if item.get("players"):
        facts.append(words["players_" + item["players"]])
    if item.get("minutes"):
        facts.append(fill(words["minutes"], n=item["minutes"]))
    if item.get("release") and item["id"] == item["repo"]:
        facts.append(fill(words["version"], v=item["release"].lstrip("v")))
    if facts:
        out.append('<p class="facts">%s</p>' % " · ".join(esc(f) for f in facts))
    langs = language_names(item["languages"])
    if langs:
        out.append('<p class="langs"><span class="label">%s:</span> %s</p>'
                   % (esc(words["languages"]), esc(", ".join(langs))))
    if themes:
        out.append('<p class="chips">%s</p>' % "".join(
            '<span class="chip">%s</span>' % esc(name_of("themes", t, code, hub)) for t in themes))

    links = []
    if item.get("site") and item["type"] == "listing":
        links.append('<a class="button" href="%s">%s</a>' % (esc(item["site"]), esc(words["learn_more"])))
    elif item.get("site"):
        links.append('<a class="button" href="%s">%s</a>' % (esc(item["site"] + lang_param), esc(words["play"])))
    if item.get("download"):
        word = words["get"] if item["type"] in ("server", "listing") else words["download"]
        cls = "button" if not item.get("site") else "button quiet"
        links.append('<a class="%s" href="%s">%s</a>' % (cls, esc(item["download"]), esc(word)))
    links.append('<a class="source" href="%s">%s</a>' % (esc(item["repo_url"]), esc(words["source"])))
    out.append('<p class="links">%s</p>' % " ".join(links))

    if item["try_next"]:
        nexts = ", ".join('<a href="#g-%s">%s</a>' % (esc(t), esc(items_by_id[t]["title"][code]))
                          for t in item["try_next"])
        out.append('<p class="next"><span class="label">%s:</span> %s</p>' % (esc(words["try_next"]), nexts))
    out.append('</li>')
    return "\n".join(out)


def json_ld(items, code, words, hub):
    """schema.org: the site, and a LearningResource for every game and tool."""
    url = hub["url"] + ("" if code == "en" else code + "/")
    graph = [{"@type": "WebSite", "@id": hub["url"] + "#site", "name": hub["name"], "url": url,
              "inLanguage": code, "description": words["intro"]}]
    org = {"@type": "Organization", "name": hub["maker"], "url": "https://github.com/" + hub["github"]}
    for item in items:
        if item["category"] == MAKE or item["kind"] != "game":
            continue
        thing = {
            "@type": ["LearningResource", "Game"] if item["category"] == "game" else "LearningResource",
            "name": item["title"][code],
            "description": item["description"][code],
            "url": hub["url"].rstrip("/") + item["site"] if item.get("site") else item["repo_url"],
            "sameAs": item["repo_url"],
            "inLanguage": item["languages"],
            "learningResourceType": item["category"],
            "interactivityType": "active",
            "isAccessibleForFree": True,
            "about": [name_of("shelves", s, code, hub) for s in item["shelves"]],
            "author": org,
        }
        if item["subtitle"].get(code):
            thing["alternativeHeadline"] = item["subtitle"][code]
        if item["themes"]:
            thing["keywords"] = [name_of("themes", t, code, hub) for t in item["themes"]]
        if item.get("license") == "MIT":
            thing["license"] = "https://opensource.org/license/mit"
        if item.get("icon"):
            thing["image"] = hub["url"] + item["icon"]
        if item.get("release") and item["id"] == item["repo"]:
            thing["version"] = item["release"].lstrip("v")
        if item.get("minutes"):
            thing["timeRequired"] = "PT%dM" % item["minutes"]
        if item.get("players") == "solo":
            thing["numberOfPlayers"] = {"@type": "QuantitativeValue", "value": 1}
        elif item.get("players") in ("group", "both"):
            thing["numberOfPlayers"] = {"@type": "QuantitativeValue", "minValue": 1 if item["players"] == "both" else 2}
        if item["kolibri"].get("levels"):
            thing["educationalLevel"] = item["kolibri"]["levels"]
        graph.append(thing)
    text = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)
    return text.replace("</", "<\\/")


def tracker(code):
    return ('<!-- Visits are counted with GoatCounter (no cookies). -->\n'
            '<script data-goatcounter="https://%s.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>\n'
            % code)


def views(code, words):
    """The footer's line with this page's views, filled in and shown by VIEWS_SCRIPT once GoatCounter answers. The
    words before the number end in a colon (with a no-break space before it in French)."""
    label = esc(words["views_for_page"]).replace(" :", "&nbsp;:")
    return (' <span id="gc-views" style="display:none">%s <span class="gc-views-n"></span> &middot; '
            '<a href="https://%s.goatcounter.com/">%s</a></span>' % (label, code, esc(words["stats_by"])))


VIEWS_SCRIPT = """<script>
  // Shows this page's views from GoatCounter's public counter, with a link to this page on the dashboard.
  // Stays hidden if the counter can't be read (no script, an ad blocker, or a page with no views yet).
  (function () {
    var box = document.getElementById("gc-views"), tries = 0;
    if (!box || !window.XMLHttpRequest) return;
    function show() {
      var gc = window.goatcounter, tag = document.querySelector("script[data-goatcounter]");
      if (!gc || !gc.get_data || !tag) {
        if (++tries < 50) setTimeout(show, 200);
        return;
      }
      var base = tag.getAttribute("data-goatcounter").replace(/count$/, ""), path = gc.get_data().p;
      var x = new XMLHttpRequest();
      x.open("GET", base + "counter/" + encodeURIComponent(path) + ".json");
      x.onload = function () {
        var n;
        try { n = String(JSON.parse(x.responseText).count).replace(/[^0-9]/g, ""); } catch (e) { return; }
        if (x.status !== 200 || !n) return;
        var lang = document.documentElement.lang || "en";
        box.querySelector(".gc-views-n").textContent = Number(n).toLocaleString(lang);
        box.querySelector("a").href = base + "?filter=" + encodeURIComponent("at:start at:end in:path " + path);
        box.style.display = "";
      };
      x.send();
    }
    show();
  })();
</script>
"""


def icon_links(root):
    """The browser tab's icon and phones' home screen icon, for a page whose way back to the top is ``root``."""
    return ('<link rel="icon" href="{0}brand/faya-mascot.svg" type="image/svg+xml">\n'
            '<link rel="icon" href="{0}brand/favicon-32.png" sizes="32x32" type="image/png">\n'
            '<link rel="apple-touch-icon" href="{0}brand/apple-touch-icon.png">\n').format(root)


def page(items, code, hub, words, goatcounter):
    root = "" if code == "en" else "../"
    items_by_id = {i["id"]: i for i in items}
    listed = [i for i in items if i["category"] != MAKE]
    kits = [i for i in items if i["category"] == MAKE]
    first_seen = set()

    # Lessons, games, and tools, each by subject (the shelves); tools are few, so they're one list.
    sections_html = []
    nav = []
    for category in hub["categories"]:
        mine = [i for i in listed if i["category"] == category["id"]]
        if not mine:
            continue
        cid = "c-" + category["id"]
        nav.append('<li><a href="#%s">%s</a></li>' % (esc(cid), esc(category[code])))
        groups = []
        if category["id"] == "tool":
            cards = "\n".join(card(i, code, words, hub, items_by_id, first_seen) for i in mine)
            groups.append('<div class="shelf">\n<ul class="cards">\n%s\n</ul>\n</div>' % cards)
        else:
            for shelf in hub["shelves"] + [{"id": "more", code: words["more"]}]:
                if shelf["id"] == "more":
                    on_shelf = [i for i in mine if not i["shelves"]]
                else:
                    on_shelf = [i for i in mine if shelf["id"] in i["shelves"]]
                if not on_shelf:
                    continue
                sid = "s-%s-%s" % (category["id"], shelf["id"])
                cards = "\n".join(card(i, code, words, hub, items_by_id, first_seen, level=4) for i in on_shelf)
                groups.append('<div class="shelf" id="%s" data-shelf="%s" aria-labelledby="h-%s">\n'
                              '<h3 id="h-%s">%s</h3>\n<ul class="cards">\n%s\n</ul>\n</div>'
                              % (sid, esc(shelf["id"]), sid, sid, esc(shelf[code]), cards))
        sections_html.append('<section class="category" id="%s" aria-labelledby="h-%s">\n<h2 id="h-%s">%s</h2>\n%s\n'
                             '</section>' % (cid, cid, cid, esc(category[code]), "\n".join(groups)))
    if kits:
        nav.append('<li><a href="#make">%s</a></li>' % esc(words["make_own"]))

    used_shelves = [sh for sh in hub["shelves"] if any(sh["id"] in i["shelves"] for i in listed)]
    shelf_buttons = ['<button type="button" data-shelf="" aria-pressed="true">%s</button>' % esc(words["all"])]
    shelf_buttons += ['<button type="button" data-shelf="%s" aria-pressed="false">%s</button>'
                      % (esc(sh["id"]), esc(sh[code])) for sh in used_shelves]
    used_themes = [t for t in hub["themes"] if any(t["id"] in i["themes"] for i in listed)]
    theme_buttons = ['<button type="button" data-theme="" aria-pressed="true">%s</button>' % esc(words["all"])]
    theme_buttons += ['<button type="button" data-theme="%s" aria-pressed="false">%s</button>'
                      % (esc(t["id"]), esc(t[code])) for t in used_themes]

    kit_cards = "\n".join(card(k, code, words, hub, items_by_id, first_seen) for k in kits)
    others = [c for c in hub["languages"] if c != code]
    switch = " · ".join('<a href="%s%s" hreflang="%s" lang="%s">%s</a>'
                        % (root, "" if c == "en" else c + "/", c, c, esc(load_words(c)["language_name"]))
                        for c in others)
    alternates = "\n".join('<link rel="alternate" hreflang="%s" href="%s%s">'
                           % (c, hub["url"], "" if c == "en" else c + "/") for c in hub["languages"])
    title = "%s: %s" % (hub["name"], words["title"])

    body = """<!DOCTYPE html>
<html lang="{code}" class="plum">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{intro}">
<link rel="canonical" href="{canonical}">
{alternates}
{icons}<link rel="stylesheet" href="{root}hub.css">
<script type="application/ld+json">
{ld}
</script>
{tracker}</head>
<body>
<a class="skip" href="#games">{skip}</a>
<header class="top">
<div class="wrap">
<p class="switch" aria-label="{other_language}">{switch}</p>
<div class="title"><img src="{root}brand/faya-games.svg" alt="" width="80" height="80">
<h1><span class="name">{name}</span> <span class="what">{heading}</span></h1></div>
<p class="intro">{intro}</p>
<p class="where">{where}</p>
</div>
</header>
<main id="games" class="wrap">
<nav class="browse" aria-label="{browse}">
<ul class="subjects">
{nav}
</ul>
<div class="tools" hidden>
<div class="themes subject-filter" role="group" aria-label="{by_subject}">
<span class="small">{by_subject}:</span> {shelf_buttons}
</div>
<div class="themes theme-filter" role="group" aria-label="{themes_word}">
<span class="small">{themes_word}:</span> {theme_buttons}
</div>
<div class="find">
<label for="find">{search}</label>
<input id="find" type="search" placeholder="{search_hint}" autocomplete="off">
<button type="button" id="surprise">{surprise}</button>
</div>
</div>
</nav>
<p id="nothing" class="nothing" hidden>{nothing}</p>
{shelves}
<section class="category kits navy" id="make" aria-labelledby="h-make">
<h2 id="h-make">{make_own}</h2>
<p>{make_own_intro}</p>
<ul class="cards">
{kit_cards}
</ul>
</section>
</main>
<footer class="wrap foot"><p>{footer}</p></footer>
<script src="{root}hub.js"></script>
{views_script}</body>
</html>
"""
    footer = esc(words["footer"]).replace(
        "{name}", '<a href="https://github.com/%s">%s</a>' % (esc(hub["github"]), esc(hub["maker"])))
    footer += ' <a href="brand/">%s</a>' % esc(words["brand_link"])
    if goatcounter:
        footer += views(goatcounter, words)
    values = {
        "code": code, "title": esc(title), "intro": esc(words["intro"]), "where": esc(words["where"]),
        "canonical": hub["url"] + ("" if code == "en" else code + "/"), "alternates": alternates, "root": root,
        "icons": icon_links(root),
        "ld": json_ld(items, code, words, hub), "tracker": tracker(goatcounter) if goatcounter else "",
        "skip": esc(words["skip"]), "other_language": esc(words["other_language"]), "switch": switch,
        "name": esc(hub["name"]), "heading": esc(words["title"]), "browse": esc(words["browse"]),
        "by_subject": esc(words["by_subject"]), "nav": "\n".join(nav), "themes_word": esc(words["themes"]),
        "shelf_buttons": " ".join(shelf_buttons),
        "theme_buttons": " ".join(theme_buttons), "search": esc(words["search"]),
        "search_hint": esc(words["search_hint"]), "surprise": esc(words["surprise"]),
        "nothing": esc(words["nothing"]), "shelves": "\n".join(sections_html), "make_own": esc(words["make_own"]),
        "make_own_intro": esc(words["make_own_intro"]), "kit_cards": kit_cards, "footer": footer,
        "views_script": VIEWS_SCRIPT if goatcounter else "",
    }
    # Fill the page in one pass, so text from the catalogue is never read as a {placeholder}.
    out = re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)] if m.group(1) in values else m.group(0), body)
    return out.replace('src="{root}', 'src="%s' % root)


BRAND_ZIP = "togetherings-brand.zip"
# The brand page's sections: the words' key, its colours in hub.css (a class), the versions (the file's name, which is an
# .svg and a -512.png, its words, and its size on the page), and the site's colours to show in a table (SITE_COLOURS).
BRAND_SETS = (
    ("brand_maker", "teal", (("togetherings", "brand_rounded", 128), ("togetherings-square", "brand_square", 128),
                             ("togetherings-small", "brand_small", 64),
                             ("togetherings-small-square", "brand_small_square", 64)), True),
    ("brand_suite", "plum", (("faya-games", "brand_main", 128), ("faya-games-square", "brand_main_square", 128),
                             ("faya-games-small", "brand_plain", 64),
                             ("faya-games-small-square", "brand_plain_square", 64),
                             ("faya-games-tiles", "brand_tiles", 128),
                             ("faya-games-tiles-square", "brand_tiles_square", 128)), True),
    ("brand_mascot", "plum", (("faya-mascot", "brand_mascot_alone", 128),
                              ("faya-mascot-circle", "brand_mascot_circle", 128),
                              ("faya-mascot-rounded", "brand_mascot_rounded", 128),
                              ("faya-mascot-square", "brand_mascot_square", 128)), False),
)
# What each of the site's colours is for (words: "colour_head" and so on), in the tables' order.
SITE_COLOURS = ("head", "on-head", "bg", "card", "edge", "ink", "muted", "line", "link", "accent", "on-accent", "chip",
                "flash")


def site_colours(group):
    """The colours a group's pages use, from hub.css: {"head": (light, dark), ...}."""
    with open(os.path.join(ROOT, "site", "hub.css"), encoding="utf-8") as f:
        light, dark = f.read().split("@media (prefers-color-scheme: dark)", 1)
    found = []
    for css in (light, dark):
        colours = {}
        for name in (":root", "." + group):
            block = re.search(r"^ *%s \{(.*?)\}" % re.escape(name), css, re.S | re.M).group(1)
            colours.update(re.findall(r"--([\w-]+): (#[0-9a-f]{6});", block))
        found.append(colours)
    return {key: (found[0][key], found[1][key]) for key in SITE_COLOURS}


def brand_colours(folder, names):
    """The colours in all of a logo's versions, each once, in the order they're drawn. The Togetherings logo draws its
    fire after the people: its page names the fire first."""
    found = []
    for name in names:
        with open(os.path.join(folder, name + ".svg"), encoding="utf-8") as f:
            found += re.findall(r'(?:fill|stroke)="(#[0-9a-fA-F]{6})"', f.read())
    found = list(dict.fromkeys(found))
    return found[:1] + found[-2:] + found[1:-2] if names[0] == "togetherings" else found


def brand_page(code, hub, words, goatcounter, colours):
    """/brand/ (and /fr/brand/): the logos' files (the maker's, the suite's, and its mascot's) and colours, which to
    use, and one zip of them all."""
    root = "../" if code == "en" else "../../"
    fill = lambda key: esc(words[key]).replace("{maker}", esc(hub["maker"])).replace("{name}", esc(hub["name"]))
    address = lambda c: hub["url"] + ("" if c == "en" else c + "/") + "brand/"
    card_of = lambda name, key, size: (
        '<li class="card"><div class="logo"><img src="{f}{n}.svg" alt="" width="{s}" height="{s}"></div>\n'
        '<h3 class="card-title">{t}</h3>\n<p>{u}</p>\n<p class="links"><a href="{f}{n}.svg" download>{svg}</a>\n'
        '<a href="{f}{n}-512.png" download>{png}</a></p></li>'.format(
            f=root + "brand/", n=name, s=size, t=esc(words[key]), u=esc(words[key + "_use"]),
            svg=esc(words["brand_svg"]), png=esc(words["brand_png"])))
    sections = []
    swatch = lambda c: '<span class="swatch" style="background:%s"></span><code>%s</code>' % (c, c)
    for key, group, versions, table in BRAND_SETS:
        sections.append('<section class="%s">' % group)
        sections.append('<h2>%s</h2>\n<p>%s</p>\n<ul class="cards">\n%s\n</ul>'
                        % (fill(key), fill(key + "_what"), "\n".join(card_of(*v) for v in versions)))
        sections.append('<h3>%s</h3>\n<p>%s</p>\n<ul class="swatches">\n%s\n</ul>' % (
            esc(words["brand_colours"]), esc(words[key + "_colours"]),
            "\n".join("<li>%s</li>" % swatch(c) for c in colours[key])))
        sections.append('<h3>%s</h3>\n<p>%s</p>' % (esc(words["brand_site_colours"]), fill(key + "_site")))
        if table:
            rows = "\n".join('<tr><th scope="row">%s</th><td>%s</td><td>%s</td></tr>'
                             % (esc(words["colour_" + role]), swatch(light), swatch(dark))
                             for role, (light, dark) in site_colours(group).items())
            sections.append('<table class="colours">\n<thead><tr><th scope="col">%s</th><th scope="col">%s</th>'
                            '<th scope="col">%s</th></tr></thead>\n<tbody>\n%s\n</tbody>\n</table>'
                            % (esc(words["colour_for"]), esc(words["colour_light"]), esc(words["colour_dark"]), rows))
        sections.append("</section>")
    switch = " · ".join('<a href="%s%sbrand/" hreflang="%s" lang="%s">%s</a>'
                        % (root, "" if c == "en" else c + "/", c, c, esc(load_words(c)["language_name"]))
                        for c in hub["languages"] if c != code)
    alternates = "\n".join('<link rel="alternate" hreflang="%s" href="%s">' % (c, address(c)) for c in hub["languages"])
    title = fill("brand_title")
    footer = '<a href="../">%s</a>' % esc(words["brand_back"]) + (views(goatcounter, words) if goatcounter else "")
    return """<!DOCTYPE html>
<html lang="%(code)s" class="teal">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(intro)s">
<link rel="canonical" href="%(canonical)s">
%(alternates)s
%(icons)s<link rel="stylesheet" href="%(root)shub.css">
%(tracker)s</head>
<body>
<header class="top">
<div class="wrap">
<p class="switch" aria-label="%(other_language)s">%(switch)s</p>
<p class="back"><a href="../">← %(name)s</a></p>
<div class="title"><img src="%(root)sbrand/togetherings.svg" alt="" width="80" height="80">
<h1>%(title)s</h1></div>
<p class="intro">%(intro)s</p>
</div>
</header>
<main class="wrap brand">
<p class="all"><a class="button" href="%(root)sbrand/%(zip)s" download>%(zip_words)s</a></p>
%(sections)s
<h2>%(linking)s</h2>
<p>%(linking_how)s</p>
<p><code>%(example)s</code></p>
</main>
<footer class="wrap foot"><p>%(footer)s</p></footer>
%(views_script)s</body>
</html>
""" % {"code": code, "title": title, "intro": fill("brand_intro"), "canonical": address(code), "alternates": alternates,
       "icons": icon_links(root), "root": root, "tracker": tracker(goatcounter) if goatcounter else "",
       "other_language": esc(words["other_language"]), "switch": switch, "name": esc(hub["name"]),
       "zip": BRAND_ZIP, "zip_words": esc(words["brand_zip"]), "sections": "\n".join(sections),
       "linking": esc(words["brand_linking"]), "linking_how": esc(words["brand_linking_how"]),
       "example": esc(hub["url"] + "brand/faya-games.svg"), "footer": footer,
       "views_script": VIEWS_SCRIPT if goatcounter else ""}


def write_brand(out_dir, hub, goatcounter):
    """/brand/: the logo's files, a zip of them, and a page about them in each language."""
    source = os.path.join(ROOT, "site", "brand")
    folder = os.path.join(out_dir, "brand")
    shutil.copytree(source, folder, ignore=shutil.ignore_patterns("*.md"))
    with zipfile.ZipFile(os.path.join(folder, BRAND_ZIP), "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(os.listdir(source)):
            # A fixed date, so the same files always make the same zip.
            info = zipfile.ZipInfo("togetherings-brand/" + name, (2020, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            with open(os.path.join(source, name), "rb") as f:
                z.writestr(info, f.read(), zipfile.ZIP_DEFLATED)
    colours = {key: brand_colours(source, [v[0] for v in versions]) for key, group, versions, table in BRAND_SETS}
    for code in hub["languages"]:
        place = folder if code == "en" else os.path.join(out_dir, code, "brand")
        os.makedirs(place, exist_ok=True)
        with open(os.path.join(place, "index.html"), "w", encoding="utf-8") as f:
            f.write(brand_page(code, hub, load_words(code), goatcounter, colours))


_WORDS = {}


def load_words(code):
    if code not in _WORDS:
        _WORDS[code] = load_json(os.path.join(ROOT, "words", "%s.json" % code))
    return _WORDS[code]


def check_words(hub):
    english = set(load_words("en"))
    problems = []
    for code in hub["languages"]:
        path = os.path.join(ROOT, "words", "%s.json" % code)
        if not os.path.exists(path):
            problems.append("No words/%s.json." % code)
            continue
        missing = english - set(load_words(code))
        if missing:
            problems.append("words/%s.json is missing %s." % (code, ", ".join(sorted(missing))))
    if problems:
        raise HubError("\n".join(problems))


def public_catalogue(items, hub):
    """catalogue.json on the site: the same data in one file, for other tools."""
    out = []
    for i in items:
        entry = {k: i[k] for k in ("id", "repo", "kind", "category", "type", "title", "subtitle", "description", "languages",
                                   "shelves", "themes", "kolibri", "try_next", "repo_url")}
        for k in ("players", "minutes", "version", "release", "color", "license"):
            if i.get(k):
                entry[k] = i[k]
        for k in ("site", "icon"):
            if i.get(k):
                entry[k] = hub["url"].rstrip("/") + "/" + i[k].lstrip("/")
        if i.get("download"):
            entry["download"] = i["download"]
        out.append(entry)
    return {"name": hub["name"], "url": hub["url"], "categories": hub["categories"], "shelves": hub["shelves"],
            "themes": hub["themes"],
            "items": out}


def build(out_dir, source, goatcounter=None, warn=None, catalogue=None):
    warn = warn or (lambda message: print("Note: " + message, file=sys.stderr))
    hub = load_json(os.path.join(ROOT, "hub.json"))
    check_hub(hub)
    check_words(hub)
    if goatcounter and not GOATCOUNTER_RE.match(goatcounter):
        raise HubError("A GoatCounter code is the part before .goatcounter.com, like 'togetherings'.")
    catalogue = catalogue or load_json(os.path.join(ROOT, "catalogue.json"))
    items = load_catalogue(hub, catalogue, source, warn)

    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(os.path.join(out_dir, "icons"))
    for item in items:
        if item.get("icon_bytes"):
            with open(os.path.join(out_dir, item["icon"]), "wb") as f:
                f.write(item.pop("icon_bytes"))
    for name in ("hub.css", "hub.js"):
        shutil.copy(os.path.join(ROOT, "site", name), os.path.join(out_dir, name))
    # The logos, at /brand/ for this site and for anything that links to it there.
    write_brand(out_dir, hub, goatcounter)
    for code in hub["languages"]:
        folder = out_dir if code == "en" else os.path.join(out_dir, code)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(items, code, hub, load_words(code), goatcounter))
    with open(os.path.join(out_dir, "catalogue.json"), "w", encoding="utf-8") as f:
        json.dump(public_catalogue(items, hub), f, ensure_ascii=False, indent=1)
    # The sitemap lists the hub's pages and every game's own site, all under this address.
    urls = [hub["url"] + ("" if c == "en" else c + "/") + p for p in ("", "brand/") for c in hub["languages"]]
    urls += [hub["url"].rstrip("/") + i["site"] for i in items if i.get("site")]
    with open(os.path.join(out_dir, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.writelines("  <url><loc>%s</loc></url>\n" % html.escape(u) for u in urls)
        f.write("</urlset>\n")
    with open(os.path.join(out_dir, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % hub["url"])
    open(os.path.join(out_dir, ".nojekyll"), "w").close()
    return items


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the hub site from the catalogue and the repositories.")
    parser.add_argument("-o", "--out", default="_site", help="where to write the site (default _site)")
    parser.add_argument("--from", dest="local", help="read local copies of the repositories from this folder")
    parser.add_argument("--goatcounter", default=os.environ.get("GOATCOUNTER_CODE") or None,
                        help="count visits with this GoatCounter code (or set GOATCOUNTER_CODE)")
    args = parser.parse_args(argv)
    hub = load_json(os.path.join(ROOT, "hub.json"))
    source = LocalSource(args.local) if args.local else GitHubSource(
        hub["github"], hub.get("ref", "main"), os.environ.get("GITHUB_TOKEN"))
    try:
        items = build(args.out, source, args.goatcounter)
    except HubError as e:
        print(e, file=sys.stderr)
        return 1
    count = lambda c: sum(i["category"] == c for i in items)
    print("Made the hub in %s: %d lessons, %d games, %d tools, and %d for making your own%s." % (
        args.out, count("lesson"), count("game"), count("tool"), count(MAKE),
        " (counted with GoatCounter: %s)" % args.goatcounter if args.goatcounter else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
