# togetherings-org.github.io
"""Build the hub site (togetherings-org.github.io) from the catalogue and each repository's manifest.

    python tools/build_hub.py -o _site                 read the repositories on GitHub
    python tools/build_hub.py -o _site --from DIR      read local copies (DIR/<repo>/...), for tests

What comes from where:
- hub.json: the site's name (the suite name: change it here only), who makes it, its address, its languages, and the
  shelves (subjects) and themes (some of them tags) the games are sorted into.
- catalogue.json: one entry per game, tool, or kit, with what the manifests don't have yet (subtitle,
  shelves, themes, Kolibri's labels, players). A manifest's own "catalogue" section, when
  it has one, replaces the entry's fields.
- Each repository (main branch, or hub.json's "ref"): the manifest (edugame.json or edugame-hub.json) for
  the kind of game, languages, version, icon, and colour; lang/<code>.json for the title and description in
  each language; .github/workflows/pages.yml to know the game has its own site at /<repo>/.
- GitHub's releases: the latest release and its files, for the download links.
- pages/<language>/<page>.html: the words of the Use offline, Make your own, and About pages.

The pages describe every game with schema.org's LearningResource in JSON-LD, for search engines. The build
also writes catalogue.json, the same data in one file, for other tools (a Kolibri channel, the games page), and
shared.json, the menu, footer, and snow for the roadmap, which the plans repository builds.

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
# (a tool or kit with no manifest).
KINDS = ("game", "listing")
# What each thing is: hub.json's "categories" (lesson, game, tool), and "make" for things to make your own games with.
MAKE = "make"
ENTRY_KEYS = {"repo", "id", "manifest", "kind", "category", "shelves", "themes", "subtitle", "kolibri", "players",
              "title", "description", "languages", "release", "listed", "icon", "color", "plans", "based_on", "page", "front"}
# What a manifest's "catalogue" section may set (the rest comes from the manifest itself).
MANIFEST_CATALOGUE_KEYS = {"category", "shelves", "themes", "subtitle", "kolibri", "players", "listed"}
# Where a repository found on its own (not in catalogue.json) may have its manifest.
MANIFEST_PATHS = ("edugame.json", "game/edugame.json")

# Each language's name in itself. The cards list a game's languages once each (en and en-GB are English), and the front
# page's filters list them in this order.
AUTONYMS = {
    "en": "English", "fr": "Français", "es": "Español", "pt": "Português", "sw": "Kiswahili",
    "id": "Bahasa Indonesia", "kri": "Krio", "ar": "العربية", "de": "Deutsch", "ha": "Hausa", "yo": "Yorùbá",
    "be": "Беларуская", "ca": "Català", "cs": "Čeština", "da": "Dansk", "el": "Ελληνικά", "fa": "فارسی", "fi": "Suomi",
    "gl": "Galego", "hu": "Magyar", "it": "Italiano", "ja": "日本語", "km": "ខ្មែរ", "ko": "한국어", "nl": "Nederlands",
    "no": "Norsk", "pl": "Polski", "ru": "Русский", "sk": "Slovenčina", "sl": "Slovenščina", "sv": "Svenska",
    "tr": "Türkçe", "uk": "Українська", "vi": "Tiếng Việt", "zh": "中文",
}

GOATCOUNTER_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,49}$")


class HubError(Exception):
    pass


# ---------------------------------------------------------------- where the repositories are read from

class LocalSource:
    """Local copies of the repositories: DIR/<repo>/<path>. DIR/releases.json may map repo -> latest tag, or
    {"tag": ..., "files": {name: size}}."""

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
        """The latest release's tag and files ({name: size}), or (None, {})."""
        found = self.releases.get(repo)
        return (found["tag"], found.get("files", {})) if isinstance(found, dict) else (found, {})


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
        found = json.loads(data) if data else {}
        return found.get("tag_name"), {f["name"]: f["size"] for f in found.get("assets", [])}


# ---------------------------------------------------------------- reading the catalogue

def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_hub(hub):
    problems = []
    for key in ("name", "maker", "maker_url", "email", "url", "github", "feedback", "languages", "sites", "categories",
                "shelves", "themes"):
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
    for theme in hub["themes"]:
        if not isinstance(theme.get("tag", False), bool):
            problems.append("hub.json: theme %r: tag must be true or false." % theme["id"])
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
    if entry.get("kind") == "listing" and entry.get("category") != MAKE and not entry.get("languages"):
        problems.append("%s: a listing on the front page needs its languages, or the language filter hides it." % where)
    if "languages" in entry:
        if entry.get("kind") != "listing":
            problems.append("%s: only a listing's languages go here (a game's are in its manifest)." % where)
        problems += ["%s: language %r has no name in build_hub.py's AUTONYMS." % (where, c)
                     for c in entry["languages"] if base_language(c) not in AUTONYMS]
    for key in ("listed", "front"):
        if not isinstance(entry.get(key, True), bool):
            problems.append("%s: %s must be true or false." % (where, key))
    if not isinstance(entry.get("plans", True), bool) and not str(entry["plans"]).startswith("https://"):
        problems.append("%s: plans must be true, false, or the address of its plans." % where)
    if "page" in entry and (not isinstance(entry["page"], dict) or set(entry["page"]) != set(hub["languages"])
                            or not all(str(a).startswith("https://") for a in entry["page"].values())):
        problems.append('%s: page must have an address for each language, like {"en": "https://...", "fr": "https://..."}.' % where)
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
    if "based_on" in entry and (not isinstance(entry["based_on"], dict) or set(entry["based_on"]) != {"name", "url"}):
        problems.append('%s: based_on must be like {"name": "...", "url": "https://..."}.' % where)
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
    item = {"id": item_id, "repo": repo, "kind": kind, "shelves": [], "themes": [], "kolibri": {},
            "repo_url": "https://github.com/%s/%s" % (hub["github"], repo)}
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
        item["languages"] = entry.get("languages", [])
        for key in ("icon", "color", "based_on", "page", "front"):        # a listing's icon is one of this site's own files, like brand/edugame-kit.svg
            if key in entry:
                item[key] = entry[key]
        # A kit or tool with its own site (docs, an example) has it at /<repo>/ too.
        if source.read(repo, ".github/workflows/pages.yml") is not None:
            item["site"] = "/%s/" % repo

    for key in ("shelves", "themes", "kolibri", "players"):
        if key in fields:
            item[key] = fields[key]
    # A theme with a "type" is for every game of that type (hub-required: the ones that run on Edugame Hub).
    item["themes"] = item["themes"] + [t["id"] for t in hub["themes"]
                                       if t.get("type") == item["type"] and t["id"] not in item["themes"]]
    item["category"] = fields.get("category") or (MAKE if kind == "listing" else "game")
    # The subject: the shelves whose Kolibri categories the game has, unless it names its shelves itself.
    if "shelves" not in fields and item["category"] != MAKE:
        mine = set(item["kolibri"].get("categories", []))
        item["shelves"] = [s["id"] for s in hub["shelves"] if mine & set(s.get("kolibri", []))]
    # The subtitle: a "subtitle" word in the game's lang files, else the catalogue's.
    item["subtitle"] = {c: words_by_code.get(c, {}).get("subtitle") or text_of(fields.get("subtitle"), c)
                        for c in hub["languages"]}
    if entry.get("plans", True):         # its row on the plans page, which has the same id
        plans = entry.get("plans", True)
        item["plans"] = plans if isinstance(plans, str) else "%splans/#%s" % (hub["url"], item_id)
    if entry.get("release", True):
        tag, files = source.latest_release(repo)
        if tag:
            item["release"] = tag
            item["download"] = "%s/releases/latest" % item["repo_url"]
            if item["id"] == repo:
                item["files"] = release_files(files, "%s/releases/download/%s/" % (item["repo_url"], tag), repo)
    return item


def release_files(files, address, repo):
    """The files of a release that the Use offline page offers: {"zip": ..., "standalone": ..., "zim": ...}, each with its
    address and size. The zip has every language: Edugame Kit names it <game>-all-languages-<version>.zip, or
    <game>-<version>.zip for a game with one zip, and the copy for one computer <game>-standalone-<version>.zip."""
    zips = [n for n in files if n.endswith(".zip")]
    named = lambda pattern: next((n for n in sorted(zips) if re.search(pattern, n)), None)
    chosen = {
        "zip": named(r"-all-languages-") or named(r"^%s-v?\d[\d.]*\.zip$" % re.escape(repo))
               or (zips[0] if len(zips) == 1 else None),
        "standalone": named(r"-standalone-"),
        "zim": next((n for n in sorted(files) if n.endswith(".zim")), None),
    }
    return {k: {"url": address + n, "size": files[n]} for k, n in chosen.items() if n}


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
    return [i for i in (load_item(e, hub, source, warn) for e in entries) if i]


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
                warn("%s: found on its own, with no catalogue section in %s yet, so it's a game with no subject." % (repo, path))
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


def base_language(code):
    """The language without its country or keyboard: en for en-GB."""
    return code.split("-")[0].lower()


def language_names(codes):
    return list(dict.fromkeys(AUTONYMS.get(base_language(code), code) for code in codes))


def name_of(group, item_id, code, hub):
    for g in hub[group]:
        if g["id"] == item_id:
            return g[code]
    return item_id


def plain(text):
    """Lower case without accents, for the search box (hub.js does the same to what's typed)."""
    return re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", text.lower()))


def in_short(text, longest=95):
    """The first sentence of a description, cut between words when it's long: opening Details shows the rest of it."""
    first = re.split(r"(?<=[.!?])\s", text or "", maxsplit=1)[0]
    if len(first) <= longest:
        return first
    return re.sub(r"[\s,;:]+\S*$", "", first[:longest + 1]).rstrip(" ,;:") + "…"


def about_text(about):
    """A card's description: the short one, and what opening Details puts in place of its "…" (hub.css)."""
    short = in_short(about)
    if short == about:
        return '<p class="about">%s</p>' % esc(about)
    start = short[:-1] if short.endswith("…") else short
    cut = '<span class="cut">…</span>' if short.endswith("…") else ""
    return '<p class="about">%s%s<span class="rest">%s</span></p>' % (esc(start), cut, esc(about[len(start):]))


def card(item, code, words, hub, root):
    """A lesson, game, or tool on the front page: a small card on a computer, and a tile on a phone (hub.css)."""
    title, subtitle, about = item["title"][code], item["subtitle"].get(code, ""), item["description"][code]
    subjects = [name_of("shelves", s, code, hub) for s in item["shelves"]]
    langs = language_names(item["languages"])
    # The shelves' ids too, so "maths" finds what's under "Math and time".
    search = " ".join([title, subtitle, about] + subjects + item["shelves"]
                      + [name_of("themes", t, code, hub) for t in item["themes"]] + langs)
    tags = [t["id"] for t in hub["themes"] if t.get("tag") and t["id"] in item["themes"]]
    lang_param = "" if code == "en" else "?lang=" + code
    listing = item["type"] == "listing"
    link = item["site"] + ("" if listing else lang_param) if item.get("site") else item["repo_url"]
    if item.get("page"):                 # its page on another website, like faya.spot/site
        link = item["page"][code]
    if item.get("icon"):
        picture = '<img class="icon" src="%s%s" alt="" width="48" height="48">' % (root, esc(item["icon"]))
    else:
        picture = '<span class="icon letter" aria-hidden="true">%s</span>' % esc(title[:1])
    out = ['<li class="item%s" id="g-%s" data-type="%s" data-shelves="%s" data-tags="%s" data-languages="%s" '
           'data-search="%s"%s>' % (
               " has-subject" if subjects else "", item["id"], item["category"], esc(" ".join(item["shelves"])),
               esc(" ".join(tags)), esc(" ".join(dict.fromkeys(map(base_language, item["languages"])))),
               esc(plain(search)), ' style="--c: %s"' % esc(item["color"]) if item.get("color") else ""),
           '<div class="card-top">%s<div>' % picture,
           '<h3 class="card-title"><a href="%s">%s</a></h3>' % (esc(link), esc(title))]
    if subjects:
        out.append('<p class="subject">%s</p>' % esc(", ".join(subjects)))
    if subtitle:
        out.append('<p class="subtitle">%s</p>' % esc(subtitle))
    out.append("</div></div>")
    if about:
        out.append(about_text(about))
    if item["type"] == "server":
        out.append('<p class="needs">%s</p>' % esc(words["needs_hub"]))

    out.append('<div class="actions">')
    if item.get("site") or item.get("page"):
        out.append('<a class="button" href="%s">%s</a>' % (esc(link), esc(words["learn_more" if listing else "play"])))
    if langs:
        shown = langs if len(langs) < 4 else langs[:2] + [fill(words["and_more"], n=len(langs) - 2)]
        out.append('<span class="langs">%s</span>' % esc(", ".join(shown)))
    out.append('<details><summary>%s<span class="sr">: %s</span></summary>' % (esc(words["details"]), esc(title)))
    facts = []
    if item["type"] in ("scored", "saved"):
        facts.append(words["kind_" + item["type"]])
    if item.get("players"):
        facts.append(words["players_" + item["players"]])
    if item.get("release") and item["id"] == item["repo"]:
        facts.append(fill(words["version"], v=item["release"].lstrip("v")))
    if facts:
        out.append('<p class="needs">%s</p>' % " · ".join(esc(f) for f in facts))
    if langs:
        out.append('<p class="needs">%s: %s</p>' % (esc(words["languages"]), esc(", ".join(langs))))
    links = ['<a href="%s">%s</a>' % (esc(item["repo_url"]), esc(words["source"]))]
    if item.get("download"):
        links.insert(0, '<a href="%s">%s</a>' % (esc(item["download"]), esc(words["download"])))
    if item.get("based_on"):             # someone else's project that this is a version of
        links.append('<a href="%s">%s</a>' % (esc(item["based_on"]["url"]), esc(fill(words["based_on"], name=item["based_on"]["name"]))))
    if item.get("plans"):
        links.append('<a href="%s"%s>%s</a>' % (esc(item["plans"].replace(hub["url"], root, 1)),
                                                '' if code == "en" else ' hreflang="en"', esc(words["whats_next"])))
    out.append("<p>%s</p>" % " · ".join(links))
    out.append("</details></div></li>")
    return "\n".join(out)


def json_ld(items, code, words, hub):
    """schema.org: the site, and a LearningResource for every game and tool."""
    url = hub["url"] + ("" if code == "en" else code + "/")
    graph = [{"@type": "WebSite", "@id": hub["url"] + "#site", "name": hub["name"], "url": url,
              "inLanguage": code, "description": words["intro"]}]
    org = {"@type": "Organization", "name": hub["maker"], "url": hub["maker_url"],
           "sameAs": "https://github.com/" + hub["github"]}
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
    return ('<p id="gc-views" style="display:none">%s <span class="gc-views-n"></span> &middot; '
            '<a href="https://%s.goatcounter.com/">%s</a></p>\n' % (label, code, esc(words["stats_by"])))


VIEWS_SCRIPT = """<script>
  // Shows this page's views from GoatCounter's public counter, with a link to this page on the dashboard.
  // Stays hidden if the counter can't be read (no script, an ad blocker, or a page with no views yet).
  // GoatCounter keeps each answer for four hours, and that includes the 0 a new page gets on its first visit. So after a 0 it asks
  // once more, with a start date from before the website: that's a new question, and by then this visit has been counted.
  (function () {
    var box = document.getElementById("gc-views"), tries = 0;
    if (!box || !window.XMLHttpRequest) return;
    function show(since) {
      var gc = window.goatcounter, tag = document.querySelector("script[data-goatcounter]");
      if (!gc || !gc.get_data || !tag) {
        if (++tries < 50) setTimeout(function () { show(since); }, 200);
        return;
      }
      var base = tag.getAttribute("data-goatcounter").replace(/count$/, ""), path = gc.get_data().p;
      var x = new XMLHttpRequest();
      x.open("GET", base + "counter/" + encodeURIComponent(path) + ".json" + (since || ""));
      x.onload = function () {
        var n;
        try { n = String(JSON.parse(x.responseText).count).replace(/[^0-9]/g, ""); } catch (e) { return; }
        if (x.status !== 200 || !Number(n)) {
          if (n && !since) setTimeout(function () { show("?start=2026-01-01"); }, 15000);
          return;
        }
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


# The menu, in order: each page's name (its words are menu_<name>), its folder, and its colours in site.css. The roadmap
# is built by the plans repository, in English only.
PAGES = (("home", "", "plum"), ("offline", "offline/", "plum"), ("make", "make/", "navy"), ("plans", "plans/", "plum"),
         ("about", "about/", "plum"))

# The menu folds behind a button on small screens, and its drop-downs close when something else is pressed. Without JavaScript the
# links are always shown, and the drop-downs still open and close.
MENU_SCRIPT = """<script>
  (function () {
    var menu = document.querySelector(".menu"), button = menu.querySelector("button");
    var drops = Array.prototype.slice.call(menu.querySelectorAll(".drop"));
    function shut(but) { drops.forEach(function (d) { if (d !== but) d.open = false; }); }
    function set(open) {
      menu.classList.toggle("open", open);
      button.setAttribute("aria-expanded", String(open));
      button.textContent = button.getAttribute(open ? "data-close" : "data-open");
    }
    menu.classList.add("folds");
    button.addEventListener("click", function () { set(!menu.classList.contains("open")); });
    // Before the browser opens a drop-down, so there is never more than one open.
    document.addEventListener("click", function (e) { shut(drops.filter(function (d) { return d.contains(e.target); })[0]); });
    menu.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      var open = drops.filter(function (d) { return d.open; })[0];
      if (open) { shut(); open.querySelector("summary").focus(); }
      else if (menu.classList.contains("open")) { set(false); button.focus(); }
    });
  })();
</script>
"""


# The theme: auto (the device's, as without JavaScript), light, or dark, kept in this browser. It turns the stylesheets' dark
# rules on or off, so each colour is listed once. It comes first in the body: after every stylesheet, and before anything
# shows, so a page never flashes the other theme. The chooser is in the footer.
THEME_SCRIPT = """<script>
  (function () {
    var KEY = "faya-theme", dark = [];
    function each(list, use) { Array.prototype.forEach.call(list || [], use); }
    each(document.styleSheets, function (sheet) {
      try {
        each(sheet.cssRules, function (rule) {
          if (rule.media && /prefers-color-scheme: *dark/.test(rule.media.mediaText)) dark.push([rule, rule.media.mediaText]);
        });
      } catch (e) { /* a stylesheet that can't be read keeps the device's theme */ }
    });
    function saved() {
      try { return localStorage.getItem(KEY) || "auto"; } catch (e) { return "auto"; }
    }
    function show(theme) {
      dark.forEach(function (d) { d[0].media.mediaText = theme === "dark" ? "all" : theme === "light" ? "not all" : d[1]; });
    }
    show(saved());
    window.fayaTheme = function (select) {
      function update() { select.value = saved(); if (!select.value) select.value = "auto"; show(select.value); }
      update();
      select.addEventListener("change", function () {
        show(select.value);
        try {
          if (select.value === "auto") localStorage.removeItem(KEY); else localStorage.setItem(KEY, select.value);
        } catch (e) { /* not kept, but this page still changes */ }
      });
      // Changed in another tab, or on the page someone came back from.
      window.addEventListener("storage", update);
      window.addEventListener("pageshow", function (e) { if (e.persisted) update(); });
    };
  })();
</script>
"""


def theme_chooser(words):
    """The footer's list of themes, which only shows once its script runs, and the snow's box, which site/snow.js shows
    in December."""
    return ('<p class="theme" hidden><label class="snow" hidden><input type="checkbox" id="snow" autocomplete="off"> %s</label>'
            '<label for="theme">%s</label> <select id="theme" autocomplete="off">%s</select></p>\n' % (
                esc(words["snow"]), esc(words["theme"]), "".join('<option value="%s">%s</option>' % (k, esc(words[w])) for k, w in (
                    ("auto", "theme_auto"), ("light", "colour_light"), ("dark", "colour_dark")))),
            '<script>\n  document.querySelector(".theme").hidden = false;\n'
            '  fayaTheme(document.getElementById("theme"));\n</script>\n')


def snow_script(root):
    """December's snow (site/snow.js), for a page whose way back to the top is ``root``."""
    return '<script src="%ssnow.js" defer></script>\n' % root


def folder_of(name, code):
    """A page's folder on the site, from its top: "fr/make/"."""
    return ("" if code == "en" else code + "/") + dict((n, f) for n, f, group in PAGES)[name]


def menu(current, code, hub, words, root):
    """The menu every page has. ``root`` is the way from the page to the top of the site ("../"), or "/"."""
    address = lambda name, c: esc((root + ("plans/" if name == "plans" else folder_of(name, c))) or "./")
    links = []
    for name, folder, group in PAGES:
        other = name == "plans" and code != "en"
        links.append('<li><a href="%s"%s%s>%s</a></li>' % (
            address(name, code), ' aria-current="page"' if name == current else "",
            ' hreflang="en"' if other else "", esc(words["menu_" + name])))
    links.append(drop_downs(hub, words, code, root, None if current == "plans" else {c: address(current, c) for c in hub["languages"]}))
    return THEME_SCRIPT + ('<nav class="menu" aria-label="{label}"><div class="wrap">\n'
            '<a class="home" href="{home}"><img src="{root}brand/faya-games-clear.svg" alt="" width="36" height="36">{name}</a>\n'
            '<button type="button" aria-expanded="false" aria-controls="menu-links" data-open="{open}" data-close="{close}">'
            '{open}</button>\n<ul id="menu-links">\n{links}\n</ul>\n</div></nav>\n').format(
                label=esc(words["menu"]), home=address("home", code), root=root, name=esc(hub["name"]),
                open=esc(words["menu"]), close=esc(words["menu_close"]), links="\n".join(links)) + MENU_SCRIPT


GLOBE = ('<svg viewBox="0 0 20 20" aria-hidden="true" focusable="false"><g fill="none" stroke="currentColor" stroke-width="1.6">'
         '<circle cx="10" cy="10" r="8"/><ellipse cx="10" cy="10" rx="3.6" ry="8"/><path d="M2 10h16"/></g></svg>')


def drop_downs(hub, words, code, root, languages):
    """The end of the menu: our websites (hub.json's sites, in order), and the languages ({code: this page's address in it}, or None
    for a page that only has one). faya.spot/site and togetherings.org have the same ones: change them together."""
    sites = "\n".join('<a href="%s"%s><img src="%s" alt="" width="42" height="42"><span><b>%s</b><small>%s</small></span></a>' % (
        esc(s[code]), ' aria-current="true"' if s["name"] == hub["name"] else "", esc(root + s["icon"]), esc(s["name"]),
        esc(s["about"][code])) for s in hub["sites"])
    out = '<details class="drop"><summary>%s</summary><div class="panel">\n%s\n</div></details>' % (esc(words["sites"]), sites)
    if languages:
        out += '\n<details class="drop languages"><summary>%s%s</summary><div class="panel">\n%s\n</div></details>' % (
            GLOBE, esc(words["language_name"]), "\n".join('<a href="%s" hreflang="%s" lang="%s"%s>%s</a>' % (
                place, c, c, ' aria-current="true"' if c == code else "", esc(load_words(c)["language_name"]))
                for c, place in languages.items()))
    return '<li class="drops">%s</li>' % out


def footer(hub, words, goatcounter, code="en"):
    """The footer every page has: the theme, this page's views, then who makes the site, its code, and how to reach them."""
    chooser, script = theme_chooser(words)
    maker = '<a href="%s">%s</a>' % (esc(hub["maker_url"]), esc(hub["maker"]))
    return ('<footer class="foot"><div class="wrap">\n%s%s<p>%s · <a href="https://github.com/%s">%s</a> · '
            '<a href="%s">%s</a></p>\n</div></footer>\n%s%s') % (
                chooser, views(goatcounter, words) if goatcounter else "", esc(words["made_by"]).replace("{maker}", maker),
                esc(hub["github"]), esc(words["source_code"]), esc(hub["feedback"]), esc(words["feedback"]),
                script, VIEWS_SCRIPT if goatcounter else "")


def whole_page(current, code, hub, words, goatcounter, title, about, header, main, head="", scripts=()):
    """A page of the website, with everything they share."""
    folder = folder_of(current, code)
    root = "../" * folder.count("/")
    group = dict((n, g) for n, f, g in PAGES)[current]
    links = "\n".join('<link rel="alternate" hreflang="%s" href="%s">' % (c, hub["url"] + folder_of(current, c))
                      for c in hub["languages"])
    return """<!DOCTYPE html>
<html lang="%s" class="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s">
%s
%s<link rel="stylesheet" href="%ssite.css">
<link rel="stylesheet" href="%shub.css">
%s%s</head>
<body>
<a class="skip" href="#main">%s</a>
%s<header class="top"><div class="wrap">
%s
</div></header>
%s
%s%s</body>
</html>
""" % (code, group, esc(title), esc(about), hub["url"] + folder, links, icon_links(root), root, root, head,
       snow_script(root) + (tracker(goatcounter) if goatcounter else ""), esc(words["skip"]), menu(current, code, hub, words, root), header,
       main, footer(hub, words, goatcounter, code),
       "".join('<script src="%s%s"></script>\n' % (root, name) for name in scripts))


def filter_sections(listed, code, words, hub):
    """The front page's filters: a section to open and close for subjects, tags, and languages, with a box to tick for
    each one that something has. Closed, it says how many are ticked in it (hub.js)."""
    # A tool can have dozens of languages. The ones to choose from are those of the lessons and games, so the list stays
    # short: a tool shows for the ones it has too, and the search box finds the rest.
    spoken = {base_language(c) for i in listed if i["category"] != "tool" for c in i["languages"]}
    spoken = [c for c in AUTONYMS if c in spoken] + sorted(spoken - set(AUTONYMS))
    sections = []
    for of, title, is_open, choices in (
            ("subject", "subjects", True, [(s["id"], s[code], "", sum(s["id"] in i["shelves"] for i in listed))
                                           for s in hub["shelves"]]),
            ("tag", "tags", True, [(t["id"], t[code], "", sum(t["id"] in i["themes"] for i in listed))
                                   for t in hub["themes"] if t.get("tag")]),
            ("language", "languages", False, [(c, AUTONYMS.get(c, c), ' lang="%s"' % esc(c), sum(
                c in map(base_language, i["languages"]) for i in listed)) for c in spoken])):
        boxes = ['<label><input type="checkbox" data-of="%s" value="%s"> <span class="what"%s>%s</span> '
                 '<span class="many">%d</span></label>' % (of, esc(value), lang, esc(name), n)
                 for value, name, lang, n in choices if n]
        if boxes:
            sections.append('<details data-of="%s"%s><summary><span class="what">%s</span> <span class="picked" data-one="%s" '
                            'data-more="%s"></span></summary>\n<div role="group" aria-label="%s">\n%s\n</div></details>' % (
                                of, " open" if is_open else "", esc(words[title]), esc(words["selected_one"]),
                                esc(words["selected_more"]), esc(words[title]), "\n".join(boxes)))
    return sections


def front_page(items, code, hub, words, goatcounter):
    """The front page: every lesson, game, and tool, with a switch, subjects and tags to tick, and a search box (hub.js)."""
    root = "" if code == "en" else "../"
    listed = [i for i in items if i["category"] != MAKE and i.get("front", True)]
    # Games that need Edugame Hub come after the ones that can be played right away.
    listed.sort(key=lambda i: i["type"] == "server")
    kinds = [c for c in hub["categories"] if any(i["category"] == c["id"] for i in listed)]
    switch = ['<button type="button" data-type="" aria-pressed="true">%s</button>' % esc(words["all"])]
    switch += ['<button type="button" data-type="%s" aria-pressed="false">%s</button>' % (c["id"], esc(c[code]))
               for c in kinds]
    filters = "\n".join(filter_sections(listed, code, words, hub))
    sections = ['<section class="category" aria-labelledby="c-%s">\n<h2 id="c-%s">%s</h2>\n<ul class="list">\n%s\n</ul>\n'
                '</section>' % (c["id"], c["id"], esc(c[code]), "\n".join(
                    card(i, code, words, hub, root) for i in listed if i["category"] == c["id"]))
                for c in kinds]
    everything = '<button type="button" class="everything"%s>' + esc(words["everything"]) + "</button>"
    header = ('<div class="title"><img src="%sbrand/faya-games-tiles-clear.svg" alt="" width="88" height="88">\n'
              '<h1><span class="name">%s</span> <span class="what">%s</span></h1></div>\n<p class="intro">%s</p>'
              % (root, esc(hub["name"]), esc(words["title"]), esc(words["home_intro"])))
    main = ('<main id="main" class="wrap">\n<div class="tools" hidden>\n'
            '<div class="types" role="group" aria-label="%s">%s</div>\n'
            '<div class="pick"><button type="button" class="open" aria-expanded="false" aria-controls="choices">'
            '<span class="sr" hidden>%s: </span><span class="chosen" data-none="%s">%s</span></button>\n'
            '<div class="choices" id="choices" hidden>\n%s\n</div></div>\n'
            '<label class="sr" for="find">%s</label><input id="find" type="search" placeholder="%s" autocomplete="off">\n'
            '%s\n</div>\n<p id="nothing" class="nothing" role="status" hidden>%s %s</p>\n%s\n</main>'
            % (esc(words["show"]), "".join(switch), *[esc(words["filters"])] * 3, filters,
               esc(words["search"]), esc(words["search"]), everything % " hidden", esc(words["nothing"]), everything % "", "\n".join(sections)))
    ld = '<script type="application/ld+json">\n%s\n</script>\n' % json_ld(items, code, words, hub)
    return whole_page("home", code, hub, words, goatcounter, "%s: %s" % (hub["name"], words["title"]), words["intro"],
                      header, main, head=ld, scripts=("hub.js",))


def megabytes(size, code):
    """A file's size in megabytes, as people write it in each language: "1.9 MB", "1,9 Mo"."""
    text = "%.1f" % max(size / 1048576.0, 0.1)
    return text + " MB" if code == "en" else text.replace(".", ",") + "&nbsp;Mo"


def downloads(items, code, words, root):
    """The Use offline page's list: every game made with Edugame Kit, with its latest release's files."""
    rows = []
    for item in items:
        if item["type"] not in ("scored", "saved"):
            continue
        files = item.get("files", {})
        icon = '<img src="%s%s" alt="" width="40" height="40">' % (root, esc(item["icon"])) if item.get("icon") else ""
        row = ["<li>%s<b>%s</b>" % (icon, esc(item["title"][code]))]
        link = lambda kind, word, quiet: (
            '<a class="button%s" href="%s">%s<span class="sr">: %s</span></a> <span>%s</span>' % (
                quiet, esc(files[kind]["url"]), esc(words[word]), esc(item["title"][code]),
                megabytes(files[kind]["size"], code)))
        if "zip" in files:
            row.append(link("zip", "download", ""))
            row += [link(k, "download_" + k, " quiet") for k in ("standalone", "zim") if k in files]
        else:
            row.append("<span>%s</span>" % esc(words["download_soon"]))
        rows.append(" ".join(row) + "</li>")
    return '<ul class="get">\n%s\n</ul>' % "\n".join(rows)


def words_page(name, items, code, hub, words, goatcounter):
    """The Use offline, Make your own, and About pages: pages/<language>/<name>.html, with {placeholders} filled in.
    <!-- if zim --> ... <!-- else --> ... <!-- end --> shows one part when a release has a Kiwix file, or the other."""
    with open(os.path.join(ROOT, "pages", code, name + ".html"), encoding="utf-8") as f:
        text = f.read()
    zim = any("zim" in i.get("files", {}) for i in items if i["type"] in ("scored", "saved"))
    text = re.sub(r"<!-- if zim -->\n?(.*?)<!-- else -->\n?(.*?)<!-- end -->\n?", lambda m: m.group(1 if zim else 2), text,
                  flags=re.S)
    root = "../" if code == "en" else "../../"
    servers = [esc(i["title"][code]) for i in items if i["type"] == "server"]
    values = {"name": esc(hub["name"]), "maker": esc(hub["maker"]), "email": esc(hub["email"]), "root": root,
              "github": "https://github.com/" + esc(hub["github"]), "feedback": esc(hub["feedback"]),
              "home": root + ("" if code == "en" else code + "/"), "downloads": downloads(items, code, words, root),
              "server_games": (", ".join(servers[:-1]) + ("," if code == "en" and len(servers) > 2 else "")
                               + " %s " % words["and"] + servers[-1]) if len(servers) > 1 else "".join(servers)}
    main = re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)], text)
    group_logo = {"make": "edugame-clear", "about": "faya-games-tiles-clear"}.get(name)
    title = fill(words[name + "_title"], name=hub["name"])
    intro = fill(words[name + "_intro"], name=hub["name"], maker=hub["maker"])
    logo = '<img src="%sbrand/%s.svg" alt="" width="88" height="88">\n' % (root, group_logo) if group_logo else ""
    header = '<div class="title">%s<h1>%s</h1></div>\n<p class="intro">%s</p>' % (logo, esc(title), esc(intro))
    page_title = title if hub["name"] in title else "%s: %s" % (hub["name"], title)
    return whole_page(name, code, hub, words, goatcounter, page_title, intro, header,
                      '<main id="main" class="wrap words">\n%s</main>' % main, scripts=("hub.js",))


def shared_parts(hub, goatcounter):
    """shared.json: what the roadmap (built by the plans repository) puts in its page, so it has the same menu, footer,
    colours, and visit counter as this site."""
    words = load_words("en")
    return {"plans": {"head": icon_links("/") + '<link rel="stylesheet" href="/site.css">\n'
                              + snow_script("/") + (tracker(goatcounter) if goatcounter else ""),
                      "menu": menu("plans", "en", hub, words, "/"), "footer": footer(hub, words, goatcounter)}}


BRAND_ZIP = "togetherings-brand.zip"
# Where the Logos page is, on Togetherings' website. /brand/ here goes on to it.
LOGOS = {"en": "https://togetherings.org/logos/", "fr": "https://togetherings.org/fr/logos/"}
# The Logos page's sections: the words' key, its colours in site.css (a class), the versions (the file's name, which is an
# .svg and a -512.png, its words, and its size on the page: one number for a square, or its width and height).
# The site's colours for each (SITE_COLOURS) are in a folded table. A version named -clear has no background: the
# page shows it on the group's colour.
BRAND_SETS = (
    ("brand_maker", "teal", (("togetherings", "brand_rounded", 128), ("togetherings-square", "brand_square", 128),
                             ("togetherings-small", "brand_small", 64),
                             ("togetherings-small-square", "brand_small_square", 64))),
    ("brand_suite", "plum", (("faya-games", "brand_main", 128), ("faya-games-square", "brand_main_square", 128),
                             ("faya-games-clear", "brand_clear", 112),
                             ("faya-games-small", "brand_plain", 64),
                             ("faya-games-small-square", "brand_plain_square", 64),
                             ("faya-games-tiles", "brand_tiles", 128),
                             ("faya-games-tiles-square", "brand_tiles_square", 128),
                             ("faya-games-tiles-clear", "brand_tiles_clear", 112),
                             ("faya-games-wide", "brand_wide", (192, 108)),
                             ("faya-games-wide-square", "brand_wide_square", (192, 108)),
                             ("faya-games-wide-clear", "brand_wide_clear", (181, 96)))),
    ("brand_spot", "sun", (("faya-mascot", "brand_mascot_alone", 128), ("faya-mascot-circle", "brand_mascot_circle", 128),
                           ("faya-mascot-rounded", "brand_mascot_rounded", 128),
                           ("faya-mascot-square", "brand_mascot_square", 128))),
    ("brand_edugame", "navy", (("edugame", "brand_edugame_logo", 128), ("edugame-square", "brand_edugame_square", 128),
                               ("edugame-clear", "brand_edugame_clear", 112),
                               ("edugame-template", "brand_template", 128),
                               ("edugame-template-square", "brand_template_square", 128),
                               ("edugame-kit", "brand_kit", 128), ("edugame-kit-square", "brand_kit_square", 128),
                               ("edugame-hub", "brand_hub", 128), ("edugame-hub-square", "brand_hub_square", 128))),
)
# What each of the site's colours is for (words: "colour_head" and so on), in the tables' order.
SITE_COLOURS = ("head", "on-head", "bg", "card", "edge", "ink", "muted", "line", "link", "accent", "on-accent", "chip")


def site_colours(group):
    """The colours a group's pages use, from site.css: {"head": (light, dark), ...}."""
    with open(os.path.join(ROOT, "site", "site.css"), encoding="utf-8") as f:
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


def logos_page(code, hub, words, shared, colours):
    """Togetherings' Logos page (togetherings.org/logos/, and /fr/logos/): the logos' files (the maker, the suite, Faya Spot, and
    Edugame) and colours, which to use, and one zip of them all. ``shared``: that website's head, menu, and footer."""
    fill = lambda key: esc(words[key]).replace("{maker}", esc(hub["maker"])).replace("{name}", esc(hub["name"]))
    card_of = lambda name, key, size: (
        '<li class="card"><div class="logo{o}"><img src="{f}{n}.svg" alt="" width="{w}" height="{h}"></div>\n'
        '<h3 class="card-title">{t}</h3>\n<p>{u}</p>\n<p class="links"><a href="{f}{n}.svg" download>{svg}</a>\n'
        '<a href="{f}{n}-512.png" download>{png}</a></p></li>'.format(
            f="/logos/", n=name, o=" on-colour" if name.endswith("-clear") else "",
            w=size[0] if isinstance(size, tuple) else size, h=size[1] if isinstance(size, tuple) else size,
            t=esc(words[key]), u=esc(words[key + "_use"]), svg=esc(words["brand_svg"]),
            png=esc(words["brand_png_wide" if isinstance(size, tuple) else "brand_png"])))
    sections = []
    swatch = lambda c: '<span class="swatch" style="background:%s"></span><code>%s</code>' % (c, c)
    for key, group, versions in BRAND_SETS:
        sections.append('<section class="%s">' % group)
        sections.append('<h2>%s</h2>\n<p>%s</p>\n<ul class="cards">\n%s\n</ul>'
                        % (fill(key), fill(key + "_what"), "\n".join(card_of(*v) for v in versions)))
        sections.append('<h3>%s</h3>\n<p>%s</p>\n<ul class="swatches">\n%s\n</ul>' % (
            esc(words["brand_colours"]), esc(words[key + "_colours"]),
            "\n".join("<li>%s</li>" % swatch(c) for c in colours[key])))
        rows = "\n".join('<tr><th scope="row">%s</th><td>%s</td><td>%s</td></tr>'
                         % (esc(words["colour_" + role]), swatch(light), swatch(dark))
                         for role, (light, dark) in site_colours(group).items())
        # The tables are long, so each one is folded.
        sections.append('<details class="fold">\n<summary>%s</summary>\n<p>%s</p>\n'
                        '<table class="colours">\n<thead><tr><th scope="col">%s</th><th scope="col">%s</th>'
                        '<th scope="col">%s</th></tr></thead>\n<tbody>\n%s\n</tbody>\n</table>\n</details>'
                        % (esc(words["brand_site_colours"]), fill(key + "_site"), esc(words["colour_for"]),
                           esc(words["colour_light"]), esc(words["colour_dark"]), rows))
        sections.append("</section>")
    title = fill("brand_title")
    main = """<main id="main" class="wrap brand">
<p class="all"><a class="button" href="/logos/%s" download>%s</a></p>
<p>%s</p>
%s
<h2>%s</h2>
<p>%s</p>
<p><code>%s</code></p>
</main>""" % (BRAND_ZIP, esc(words["brand_zip"]), esc(words["brand_rules"]), "\n".join(sections),
             esc(words["brand_linking"]), esc(words["brand_linking_how"]), esc(hub["url"] + "brand/faya-games.svg"))
    return """<!DOCTYPE html>
<html lang="%s" class="teal">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s, %s</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s">
%s
%s<link rel="stylesheet" href="/logos/hub.css">
</head>
<body>
<a class="skip" href="#main">%s</a>
%s<header class="top"><div class="wrap">
<div class="title"><img src="/logos/togetherings.svg" alt="" width="88" height="88">
<h1>%s</h1></div>
<p class="intro">%s</p>
</div></header>
%s
%s</body>
</html>
""" % (code, title, esc(hub["maker"]), fill("brand_intro"), LOGOS[code],
       "\n".join('<link rel="alternate" hreflang="%s" href="%s">' % place for place in LOGOS.items()),
       shared["head"], esc(words["skip"]), shared["menu"], title, fill("brand_intro"), main, shared["footer"])


def write_brand(folder):
    """The logos' files, and a zip of them: at /brand/ here, where other websites and every README show them from, and beside
    Togetherings' Logos page. Returns where they came from."""
    source = os.path.join(ROOT, "site", "brand")
    shutil.copytree(source, folder, ignore=shutil.ignore_patterns("*.md"), dirs_exist_ok=True)
    with zipfile.ZipFile(os.path.join(folder, BRAND_ZIP), "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(os.listdir(source)):
            # A fixed date, so the same files always make the same zip.
            info = zipfile.ZipInfo("togetherings-brand/" + name, (2020, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            with open(os.path.join(source, name), "rb") as f:
                z.writestr(info, f.read(), zipfile.ZIP_DEFLATED)
    return source


def write_logos(out_dir, hub, shared):
    """Togetherings' Logos page, in the folder its website is built in: logos/ and fr/logos/. ``shared``: what that website's pages
    share, {"logos": {"en": {"head", "menu", "footer"}, "fr": ...}} (its shared.json)."""
    source = write_brand(os.path.join(out_dir, "logos"))
    shutil.copy(os.path.join(ROOT, "site", "hub.css"), os.path.join(out_dir, "logos", "hub.css"))
    colours = {key: brand_colours(source, [v[0] for v in versions]) for key, group, versions in BRAND_SETS}
    for code in hub["languages"]:
        place = os.path.join(out_dir, "" if code == "en" else code, "logos")
        os.makedirs(place, exist_ok=True)
        with open(os.path.join(place, "index.html"), "w", encoding="utf-8") as f:
            f.write(logos_page(code, hub, load_words(code), shared["logos"][code], colours))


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
                                   "shelves", "themes", "kolibri", "repo_url")}
        for k in ("plans", "players", "version", "release", "color", "license"):
            if i.get(k):
                entry[k] = i[k]
        for k in ("site", "icon"):
            if i.get(k):
                entry[k] = hub["url"].rstrip("/") + "/" + i[k].lstrip("/")
        if i.get("page"):
            entry["site"] = i["page"]["en"]
        if i.get("download"):
            entry["download"] = i["download"]
        out.append(entry)
    return {"name": hub["name"], "url": hub["url"], "categories": hub["categories"], "shelves": hub["shelves"],
            "themes": hub["themes"],
            "items": out}


def moved_page(url):
    """A page that sends people on to `url` straight away, and has the link for a browser that doesn't."""
    u = html.escape(url)
    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>%s</title>\n'
            '<meta http-equiv="refresh" content="0; url=%s">\n<link rel="canonical" href="%s">\n</head>\n'
            '<body><p><a href="%s">%s</a></p></body>\n</html>\n' % (u, u, u, u, u))


def write_moved(out_dir, hub, source):
    """hub.json's "moved" ({"old name": "new name"}): a game whose repository was renamed. GitHub sends the
    repository's old address on, but not its site's, so this site has the old address: the front page, each
    language's, and each package's."""
    for old, new in hub.get("moved", {}).items():
        data = source.read(new, "edugame.json")
        manifest = json.loads(data) if data else {}
        places = [""]
        for code in manifest.get("languages", hub["languages"]):
            places.append(code + "/")
            places += ["%s/%s/" % (code, p["id"]) for p in manifest.get("packages", [])]
        for place in places:
            folder = os.path.join(out_dir, old, *place.split("/"))
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
                f.write(moved_page("%s%s/%s" % (hub["url"], new, place)))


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
    for name in ("site.css", "hub.css", "hub.js", "snow.js"):
        shutil.copy(os.path.join(ROOT, "site", name), os.path.join(out_dir, name))
    # The logos, at /brand/ for this site and for anything that links to them there. The page about them moved.
    write_brand(os.path.join(out_dir, "brand"))
    for code in hub["languages"]:
        place = os.path.join(out_dir, "" if code == "en" else code, "brand")
        os.makedirs(place, exist_ok=True)
        with open(os.path.join(place, "index.html"), "w", encoding="utf-8") as f:
            f.write(moved_page(LOGOS[code]))
    # Icons of the projects that ours are versions of (site/others/README.md says whose they are).
    shutil.copytree(os.path.join(ROOT, "site", "others"), os.path.join(out_dir, "others"), ignore=shutil.ignore_patterns("*.md"))
    for code in hub["languages"]:
        folder = out_dir if code == "en" else os.path.join(out_dir, code)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
            f.write(front_page(items, code, hub, load_words(code), goatcounter))
        for name in ("offline", "make", "about"):
            place = os.path.join(out_dir, *folder_of(name, code).split("/"))
            os.makedirs(place, exist_ok=True)
            with open(os.path.join(place, "index.html"), "w", encoding="utf-8") as f:
                f.write(words_page(name, items, code, hub, load_words(code), goatcounter))
    write_moved(out_dir, hub, source)
    with open(os.path.join(out_dir, "shared.json"), "w", encoding="utf-8") as f:
        json.dump(shared_parts(hub, goatcounter), f, ensure_ascii=False, indent=1)
    with open(os.path.join(out_dir, "catalogue.json"), "w", encoding="utf-8") as f:
        json.dump(public_catalogue(items, hub), f, ensure_ascii=False, indent=1)
    # The sitemap lists the hub's pages and every game's own site, all under this address.
    urls = [hub["url"] + folder_of(name, c) for name, folder, group in PAGES
            for c in (["en"] if name == "plans" else hub["languages"])]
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
    parser.add_argument("--logos", metavar="FILE", help="write only Togetherings' Logos page, into its website's folder (--out), with "
                                                        "the menu and footer in this file (that website's shared.json)")
    args = parser.parse_args(argv)
    hub = load_json(os.path.join(ROOT, "hub.json"))
    if args.logos:
        write_logos(args.out, hub, load_json(args.logos))
        print("Wrote the Logos page in %s." % args.out)
        return 0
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
