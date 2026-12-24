"""Draws the profile panels in assets/ from public GitHub data.

    pip install fonttools pillow
    python scripts/build_profile.py

Every panel is a self-contained SVG: text is stored as outlines, so nothing is
loaded from another server when the README is viewed.
"""
import base64
import datetime as dt
import html
import io
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

USER = "andrefarizi"
NAME = "Andre Al Farizi Sebayang"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"

GREETINGS = ["Halo, saya Andre Al Farizi Sebayang", "Welcome to my GitHub profile"]

# Logos: Simple Icons (CC0) and Devicon (MIT). Add an entry to stack.json to add a tile.
STACK = json.loads((Path(__file__).resolve().parent / "stack.json").read_text(encoding="utf-8"))

BG, INNER, LINE = "#081222", "#0c1a30", "#1f3d68"
TEXT, MUTED, SOFT = "#e4efff", "#8fabd0", "#7cc0ff"
ACCENT = "#4a98ff"
LEVELS = ["#14253f", "#1c4a87", "#2b70cc", "#559fff", "#b3d8ff"]

FACES = {
    "h": "ArchivoSemiExpanded-ExtraBold.ttf",
    "b": "HankenGrotesk-Regular.ttf",
    "s": "HankenGrotesk-Bold.ttf",
    "m": "JetBrainsMono-Regular.ttf",
    "n": "JetBrainsMono-Bold.ttf",
}
_fonts = {}


def face(key):
    if key not in _fonts:
        font = TTFont(FONTS / FACES[key])
        _fonts[key] = (font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm)
    return _fonts[key]


def width(text, key, size):
    glyphs, cmap, upm = face(key)
    return sum(glyphs[cmap[ord(c)]].width for c in text) * size / upm


class Svg:
    def __init__(self, w, h, label):
        self.w, self.h, self.label = w, h, label
        self.defs, self.css, self.body = {}, [], []

    def add(self, markup):
        self.body.append(markup)

    def glyph(self, key, char):
        gid = f"{key}{ord(char):x}"
        if gid not in self.defs:
            glyphs, cmap, _ = face(key)
            pen = SVGPathPen(glyphs, ntos=lambda v: str(round(v)))
            glyphs[cmap[ord(char)]].draw(pen)
            self.defs[gid] = f'<path id="{gid}" d="{pen.getCommands()}"/>'
        return gid

    def text(self, x, y, text, key="b", size=16, fill=TEXT, anchor="start", extra=""):
        glyphs, cmap, upm = face(key)
        if anchor != "start":
            x -= width(text, key, size) / (1 if anchor == "end" else 2)
        out, pen_x = [], 0
        for c in text:
            if c != " ":
                out.append(f'<use href="#{self.glyph(key, c)}" x="{round(pen_x)}"/>')
            pen_x += glyphs[cmap[ord(c)]].width
        k = size / upm
        self.add(f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({k:.4f} {-k:.4f})" {extra}>{"".join(out)}</g>')
        return pen_x * k

    def dots(self, x, y):
        for i, tone in enumerate(("#ff5f57", "#febc2e", "#28c840")):
            self.add(f'<circle cx="{x + i * 18}" cy="{y}" r="5.5" fill="{tone}"/>')

    def frame(self, title=None, right=None, dots=True):
        w, h = self.w, self.h
        self.add(f'<rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="14" fill="{BG}" stroke="url(#edge)" stroke-width="3"/>')
        if title:
            self.add(f'<path d="M3 40H{w-3}" stroke="{LINE}"/>')
            if dots:
                self.dots(24, 21.5)
            self.text(w / 2 if dots else 24, 26, title, "m", 13, MUTED, "middle" if dots else "start")
        if right:
            self.text(w - 24, 26, right, "m", 13, MUTED, "end")

    def window(self, title):
        """Glass window: dark title bar with dots over a blue body. Fill panels on it with url(#pane)."""
        w, h = self.w, self.h
        self.defs["body"] = ('<linearGradient id="body" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#1a4c8c"/><stop offset=".5" stop-color="#123763"/><stop offset="1" stop-color="#1d4fa0"/></linearGradient>'
                             '<linearGradient id="pane" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0c2447"/><stop offset="1" stop-color="#091a34"/></linearGradient>'
                             f'<clipPath id="win"><rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="18"/></clipPath>')
        self.add(f'<g clip-path="url(#win)"><rect width="{w}" height="{h}" fill="url(#body)"/><rect width="{w}" height="42" fill="{BG}"/></g>'
                 f'<path d="M2 42H{w - 2}" stroke="{SOFT}" stroke-opacity=".7" stroke-width="1.5"/>'
                 f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="18" fill="none" stroke="{SOFT}" stroke-width="2.4"/>')
        self.dots(24, 22)
        self.text(w / 2, 26.5, title, "m", 13, TEXT, "middle")

    def save(self, name):
        edge = ('<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#5db0ff"/>'
                '<stop offset=".45" stop-color="#1d4f94"/><stop offset="1" stop-color="#2f7ff0"/></linearGradient>')
        still = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
               f'role="img" aria-label="{html.escape(self.label)}"><title>{html.escape(self.label)}</title>'
               f'<style>{"".join(self.css)}{still}</style><defs>{edge}{"".join(self.defs.values())}</defs>'
               f'{"".join(self.body)}</svg>')
        (ASSETS / name).write_text(svg, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- data

def fetch(url):
    headers = {"User-Agent": "profile-readme"}
    if "api.github.com" in url and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as res:
                return res.read().decode("utf-8")
        except urllib.error.HTTPError as err:
            if attempt == 3 or err.code not in (403, 429, 500, 502, 503, 504):
                raise
            # Rate limited or a hiccup: wait as long as GitHub asks, at most about a minute.
            reset = err.headers.get("X-RateLimit-Reset") if err.headers.get("X-RateLimit-Remaining") == "0" else None
            wait = int(err.headers.get("Retry-After") or 0) or (int(reset) - time.time() + 2 if reset else 5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
            wait = 5 * (attempt + 1)
        time.sleep(min(65, max(1, wait)))


def search_totals(main_lang):
    """Commit and pull request totals. The search API is strict, so the last good result is kept as a fallback."""
    saved = ROOT / "assets" / "totals.json"
    try:
        url = f"https://api.github.com/search/commits?q=author:{USER}&sort=author-date&per_page=100&page="
        by_commit = {}
        for page_no in range(1, 11):
            found = json.loads(fetch(url + str(page_no)))
            for item in found["items"]:
                lang = main_lang.get(item["repository"]["full_name"])
                if lang:
                    by_commit[lang] = by_commit.get(lang, 0) + 1
            if page_no * 100 >= found["total_count"]:
                break
        pulls = json.loads(fetch(f"https://api.github.com/search/issues?q=author:{USER}+type:pr&per_page=1"))["total_count"]
        totals = {"commits": found["total_count"], "pulls": pulls, "by_commit": by_commit}
        saved.write_text(json.dumps(totals, indent=1) + "\n", encoding="utf-8", newline="\n")
        return totals
    except (urllib.error.URLError, TimeoutError) as err:
        detail = err.read().decode("utf-8", "replace")[:200] if isinstance(err, urllib.error.HTTPError) else ""
        print(f"::warning::Search totals kept from the last run: {err} {detail}".replace("\n", " "))
        return json.loads(saved.read_text(encoding="utf-8"))


def load_data():
    page = fetch(f"https://github.com/users/{USER}/contributions")
    cells = re.findall(r'data-date="([\d-]+)" id="([^"]+)" data-level="(\d)"', page)
    tips = dict(re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contribution', page))
    if len(cells) < 300 or len(tips) < 300:
        raise SystemExit("Contribution calendar could not be read, assets left unchanged.")
    days = sorted((dt.date.fromisoformat(d), int(tips[i].replace(",", "").replace("No", "0")), int(lv)) for d, i, lv in cells)

    repos = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100"))
    own = [r for r in repos if not r["fork"] and r["name"] != USER]
    sizes, main_lang = {}, {}
    for r in own:
        parts = {}
        for lang, size in json.loads(fetch(r["languages_url"])).items():
            lang = {"Blade": "PHP", "Jupyter Notebook": "Jupyter"}.get(lang, lang)
            parts[lang] = parts.get(lang, 0) + size
        if not parts:
            continue
        # HTML and CSS only count as the main language when a repo has little else.
        code = {k: v for k, v in parts.items() if k not in ("HTML", "CSS") and v >= .1 * sum(parts.values())}
        main_lang[r["full_name"]] = max(code or parts, key=(code or parts).get)
        for lang, size in parts.items():
            sizes[lang] = sizes.get(lang, 0) + size
    skip = {"HTML", "CSS", "Jupyter"}
    ranked = sorted(((n, s) for n, s in sizes.items() if n not in skip), key=lambda p: -p[1])

    by_repo = {}
    for lang in main_lang.values():
        by_repo[lang] = by_repo.get(lang, 0) + 1

    longest = run = 0
    for _, n, _ in days:
        run = run + 1 if n else 0
        longest = max(longest, run)
    current = 0
    for _, n, _ in reversed(days if days[-1][1] else days[:-1]):
        if not n:
            break
        current += 1
    return {
        "days": days, "total": sum(n for _, n, _ in days), "active": sum(n > 0 for _, n, _ in days),
        "longest": longest, "current": current, "best": max(days, key=lambda d: d[1]),
        "repos": len(repos), "langs": [n for n, _ in ranked],
        "by_repo": by_repo, **search_totals(main_lang),
    }


# ---------------------------------------------------------------- panels

BLOCKS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "N": ("10001", "11001", "11001", "10101", "10011", "10011", "10001"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
}


def block_frame(word, yaws, cols, rows, unit, cw, ch, gap, depth, pitch):
    """One frame of solid block letters, each turned by its own angle.

    Returns rows of characters: f front face, s side wall, u underside, space for nothing.
    """
    from math import cos, sin
    span = len(word) * 5 + (len(word) - 1) * gap
    steps = 14
    grid = [[" "] * cols for _ in range(rows)]
    for r in range(rows):
        y0 = (r + .5) * ch / unit - .45
        for c in range(cols):
            x0 = (c + .5) * cw / unit - (cols * cw / unit - span) / 2
            best = None
            for i, letter in enumerate(word):
                mid = i * (5 + gap) + 2.5
                if abs(x0 - mid) > 3.6:
                    continue
                shape, was = BLOCKS[letter], None
                for k in range(steps + 1):
                    z = depth * (k / steps - .5)
                    # Undo the turn of this letter to find which block the eye meets at this depth.
                    x = (x0 - mid - z * sin(yaws[i])) / cos(yaws[i]) + 2.5
                    y = y0 + (z + depth / 2) * -pitch
                    cell = (int(x // 1), int(y // 1))
                    if 0 <= cell[0] < 5 and 0 <= cell[1] < 7 and shape[cell[1]][cell[0]] == "1":
                        if best is None or k < best[0]:
                            best = (k, "f" if k == 0 else "u" if was and was[1] != cell[1] else "s")
                        break
                    was = cell
            if best:
                grid[r][c] = best[1]
    return ["".join(row) for row in grid]


def header(narrow):
    from math import pi, sin
    w = 420 if narrow else 860
    pad = 22 if narrow else 30
    cw, ch = (3.2, 5) if narrow else (5.6, 8.6)
    cols = int((w - 2 * pad) / cw)
    word, gap, depth, pitch = "ANDRE", 1.5, 1.7, .32
    unit = (w - 2 * pad) / (len(word) * 5 + (len(word) - 1) * gap + 1.2)
    rows = int(8.1 * unit / ch) + 1
    top = 58
    base = top + rows * ch
    h = round(base + 58)
    s = Svg(w, h, f"{NAME}. {GREETINGS[1]}.")
    s.frame(f"{USER}@github: ~", dots=False)

    # Characters are pattern fills, so a whole frame is only a few short paths.
    k = (cw / .6) / 1000
    looks = {"f": ("$", "#b9dcff"), "s": ("=", ACCENT), "u": ("*", "#2f74cf")}
    for name, (char, tone) in looks.items():
        s.defs[f"p{name}"] = (f'<pattern id="p{name}" width="{cw}" height="{ch}" patternUnits="userSpaceOnUse">'
                              f'<use href="#{s.glyph("n", char)}" fill="{tone}" transform="translate(0 {ch * .82:.2f}) scale({k:.5f} {-k * .92:.5f})"/></pattern>')
    frames, loop3d = 48, 4.8
    s.css.append(f"@keyframes fr{{0%{{visibility:visible}}{100 / frames:.4f}%,100%{{visibility:hidden}}}}.fr{{animation:fr {loop3d}s step-end infinite}}")
    x1 = w - 2 * pad + 60
    s.css.append(f"@keyframes wipe{{0%{{transform:translateX(-{x1}px)}}100%{{transform:none}}}}.wipe{{animation:wipe 1.5s linear .2s both}}"
                 f"@keyframes ray{{0%{{opacity:0}}1%,92%{{opacity:1}}100%{{opacity:0}}}}.ray{{animation:ray 1.5s linear .2s both}}")
    s.defs["wp"] = f'<clipPath id="wp"><rect class="wipe" x="-20" y="0" width="{x1}" height="{rows * ch:.1f}"/></clipPath>'
    s.add(f'<g transform="translate({pad} {top})"><g clip-path="url(#wp)">')
    for f in range(frames):
        # The swing travels through the word: every letter follows the one before it.
        yaws = [.62 * sin(2 * pi * (f / frames - i * .11)) for i in range(len(word))]
        grid = block_frame(word, yaws, cols, rows, unit, cw, ch, gap, depth, pitch)
        s.add(f'<g class="fr" visibility="{"visible" if f == 0 else "hidden"}" style="animation-delay:{loop3d * (f / frames - 1):.2f}s">')
        for name in looks:
            runs = "".join(f"M{m.start() * cw:.4g} {r * ch:.4g}h{len(m[0]) * cw:.4g}v{ch}h-{len(m[0]) * cw:.4g}z"
                           for r, line in enumerate(grid) for m in re.finditer(name + "+", line))
            if runs:
                s.add(f'<path fill="url(#p{name})" d="{runs}"/>')
        s.add("</g>")
    s.add(f'</g><g class="ray" opacity="0"><g class="wipe">')
    for dx, thick, alpha in ((0, 2.2, 1), (-7, 1.4, .75), (-13, 1, .45)):
        s.add(f'<rect x="{x1 - 20 + dx}" y="-6" width="{thick}" height="{rows * ch + 6:.0f}" fill="#eaf5ff" fill-opacity="{alpha}"/>')
    s.add("</g></g></g>")

    size = 14 if narrow else 19
    adv = size * 0.6
    y = base + 34
    s.text(pad, y, "$", "n", size, ACCENT)
    x0 = pad + 2 * adv
    loop, n = 12, len(GREETINGS)
    s.defs["tc"] = f'<clipPath id="tc"><rect x="{x0 - 2:.1f}" y="{y - size * 1.1:.1f}" width="{w - pad - x0:.1f}" height="{size * 1.6:.1f}"/></clipPath>'
    s.add('<g clip-path="url(#tc)">')
    for i, phrase in enumerate(GREETINGS):
        a, seg = 100 * i / n, 100 / n
        full = len(phrase) * adv
        steps = f"animation-timing-function:steps({len(phrase)})"
        # A cover slides right to type the phrase and back to erase it. It rests
        # at the end of the first phrase, so a still frame shows readable text.
        rest = full if i == 0 else 0
        hide, show = f"transform:translateX({-rest:.1f}px)", f"transform:translateX({full - rest:.1f}px)"
        s.css.append(
            f"@keyframes v{i}{{0%{{opacity:{int(i == 0)}}}{a:.2f}%{{opacity:1}}{a + seg - .01:.2f}%{{opacity:1}}"
            f"{a + seg:.2f}%,100%{{opacity:0}}}}.v{i}{{animation:v{i} {loop}s step-end infinite}}"
            f"@keyframes q{i}{{0%,{a:.2f}%{{{hide};{steps}}}{a + seg * .38:.2f}%,{a + seg * .84:.2f}%{{{show};{steps}}}"
            f"{a + seg * .98:.2f}%,100%{{{hide}}}}}.q{i}{{animation:q{i} {loop}s linear infinite}}")
        s.add(f'<g class="v{i}" opacity="{int(i == 0)}">')
        s.text(x0, y, phrase, "m", size, TEXT)
        s.add(f'<g transform="translate({rest:.1f} 0)"><g class="q{i}">'
              f'<rect x="{x0:.1f}" y="{y - size:.1f}" width="{w}" height="{size * 1.4:.1f}" fill="{BG}"/>'
              f'<rect x="{x0 + 1:.1f}" y="{y - size * .85:.1f}" width="{adv:.1f}" height="{size * 1.1:.1f}" fill="{SOFT}"/>'
              '</g></g></g>')
    s.add("</g>")
    s.save(f"header{'-narrow' if narrow else ''}.svg")


def refresh_avatar():
    """Keeps assets/avatar.jpg in step with the GitHub profile picture. The old file stays if the download fails."""
    try:
        with urllib.request.urlopen(f"https://github.com/{USER}.png?size=240", timeout=30) as res:
            picture = Image.open(io.BytesIO(res.read())).convert("RGB").resize((216, 216), Image.LANCZOS)
        picture.save(ASSETS / "avatar.jpg", quality=88)
    except (OSError, ValueError) as err:
        print(f"::warning::Profile picture kept from the last run: {err}")


def spaced(s, x, y, text, key, size, fill, gap, anchor="start"):
    """Letter-spaced line of text."""
    if anchor == "end":
        x -= sum(width(c, key, size) + gap for c in text) - gap
    for c in text:
        s.text(x, y, c, key, size, fill)
        x += width(c, key, size) + gap


def pills(s, x, y, right, items, size, pad, height, gap):
    x0 = x
    for i, item in enumerate(items):
        pw = width(item, "s", size) + 2 * pad
        if x + pw > right:
            x, y = x0, y + height + gap
        s.add(f'<g class="pill" style="animation-delay:{.6 + i * .18:.2f}s"><rect x="{x:.1f}" y="{y}" width="{pw:.1f}" height="{height}" rx="{height / 2}" '
              f'fill="#10284a" stroke="#4f8fd6" stroke-width="1.4"/>')
        s.text(x + pad, y + height / 2 + size * .35, item, "s", size, TEXT)
        s.add("</g>")
        x += pw + gap
    return y + height


def card(d, narrow):
    w, h, rim = (420, 272, 15) if narrow else (860, 260, 25)
    s = Svg(w, h, f"{NAME}, full stack developer. {d['total']} contributions in the last year.")
    # Thick glass rim: a blue gradient with two soft lights drifting along it, and a dark panel inside.
    s.defs["rim"] = ('<linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#1f5fae"/><stop offset=".5" stop-color="#163f7a"/>'
                     '<stop offset="1" stop-color="#2b4fb8"/></linearGradient>'
                     '<linearGradient id="rl" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#a5d6ff"/><stop offset=".5" stop-color="#3f7fca"/><stop offset="1" stop-color="#86a8ff"/></linearGradient>'
                     '<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0b2142"/><stop offset=".55" stop-color="#081326"/><stop offset="1" stop-color="#0a1834"/></linearGradient>'
                     '<radialGradient id="g1"><stop stop-color="#8fd0ff" stop-opacity=".95"/><stop offset="1" stop-color="#4aa3ff" stop-opacity="0"/></radialGradient>'
                     '<radialGradient id="g2"><stop stop-color="#6f8cff" stop-opacity=".95"/><stop offset="1" stop-color="#4a63ff" stop-opacity="0"/></radialGradient>'
                     '<linearGradient id="ln"><stop stop-color="#a5d6ff" stop-opacity="0"/><stop offset=".55" stop-color="#a5d6ff" stop-opacity=".75"/><stop offset="1" stop-color="#a5d6ff" stop-opacity="0"/></linearGradient>'
                     f'<clipPath id="rc"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="26"/></clipPath>')
    gx = w * .24
    s.css.append(f"@keyframes ga{{0%,100%{{transform:none}}50%{{transform:translateX({w * .6:.0f}px)}}}}@keyframes gb{{0%,100%{{transform:none}}50%{{transform:translateX(-{w * .6:.0f}px)}}}}"
                 ".ga{animation:ga 9s ease-in-out infinite}.gb{animation:gb 9s ease-in-out infinite}"
                 "@keyframes pill{0%{opacity:0;transform:translateY(8px)}100%{opacity:1;transform:none}}.pill{animation:pill .5s ease-out both}")
    s.add(f'<g clip-path="url(#rc)"><rect width="{w}" height="{h}" fill="url(#rim)"/>'
          f'<ellipse class="ga" cx="{gx:.0f}" cy="{rim * .5}" rx="{w * .2:.0f}" ry="{rim * 2.6}" fill="url(#g1)"/>'
          f'<ellipse class="gb" cx="{w - gx:.0f}" cy="{h - rim * .5}" rx="{w * .22:.0f}" ry="{rim * 2.6}" fill="url(#g2)"/></g>')
    s.add(f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="26" fill="none" stroke="url(#rl)" stroke-width="1.6"/>'
          f'<rect x="{rim}" y="{rim}" width="{w - 2 * rim}" height="{h - 2 * rim}" rx="20" fill="url(#glass)" fill-opacity=".96" stroke="url(#rl)" stroke-opacity=".75" stroke-width="1.4"/>')

    cx, cy, rad = (64, 68, 32) if narrow else (108, 105, 52)
    photo = base64.b64encode((ASSETS / "avatar.jpg").read_bytes()).decode()
    s.defs["face"] = f'<clipPath id="face"><circle cx="{cx}" cy="{cy}" r="{rad}"/></clipPath>'
    s.add(f'<image x="{cx - rad}" y="{cy - rad}" width="{2 * rad}" height="{2 * rad}" clip-path="url(#face)" href="data:image/jpeg;base64,{photo}"/>'
          f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="none" stroke="{SOFT}" stroke-width="{2.5 if narrow else 3.5}"/>')
    langs = d["langs"][:4]
    if narrow:
        s.add('<path d="M112 35Q214 17 320 34" fill="none" stroke="url(#ln)" stroke-width="1.4"/>')
        spaced(s, 112, 48, f"@{USER}", "n", 13, SOFT, 1.6)
        s.text(111, 77, "Andre Al Farizi", "h", 26)
        s.text(111, 105, "Sebayang", "h", 26)
        s.text(32, 136, "Full stack developer, web and mobile", "b", 16, SOFT)
        pills(s, 32, 153, w - 24, langs, 13.5, 13, 30, 8)
        nw = s.text(32, 233, f"{d['total']:,}", "h", 32, SOFT)
        spaced(s, 44 + nw, 230, "CONTRIBUTIONS", "s", 12, MUTED, 2)
    else:
        s.add('<path d="M186 58Q330 28 480 54" fill="none" stroke="url(#ln)" stroke-width="1.6"/>')
        spaced(s, 186, 74, f"@{USER}", "n", 15.5, SOFT, 2.6)
        s.text(184, 117, NAME, "h", 37)
        s.text(186, 149, "Full stack developer, web and mobile", "b", 19, SOFT)
        pills(s, 56, 176, w - 56, langs, 15, 20, 36, 14)
        # The total sits in the vertical middle of the card, centred over its label.
        label = "CONTRIBUTIONS"
        across = sum(width(c, "s", 11.5) + 2 for c in label) - 2
        s.text(w - 56 - across / 2, h / 2 + 4, f"{d['total']:,}", "h", 46, SOFT, "middle")
        spaced(s, w - 56, h / 2 + 28, label, "s", 11.5, MUTED, 2, "end")
    s.save(f"card{'-narrow' if narrow else ''}.svg")


TOKENS = re.compile(r"""(?P<str>f?"[^"]*")|(?P<kw>\b(?:class|def)\b)|(?P<self>\bself\b)|(?P<fn>\b(?:Andre|__init__|say_hi|print)\b)|(?P<rest>.)""")
INK = {"str": "#a9d4ff", "kw": ACCENT, "self": MUTED, "fn": SOFT, "rest": TEXT}


def about(narrow):
    source = Path(__file__).resolve().parent / ("andre_narrow.py" if narrow else "andre.py")
    lines = source.read_text(encoding="utf-8").rstrip("\n").split("\n")
    w = 420 if narrow else 860
    gutter, row = (42, 20) if narrow else (60, 23)
    size = min(14.6, (w - gutter - 22) / (.6 * max(map(len, lines))))
    adv = size * .6
    top = 68
    h = top + row * len(lines) + 12
    s = Svg(w, h, "andre.py. " + " ".join(" ".join(lines).split()))
    s.frame("andre.py", None if narrow else "Python")
    s.css.append("@keyframes ln{0%{opacity:0;transform:translateX(-6px)}100%{opacity:1;transform:none}}.ln{animation:ln .35s ease-out both}"
                 "@keyframes bl{0%,50%{opacity:1}50.1%,100%{opacity:0}}.bl{animation:bl 1.1s linear infinite}")
    for i, line in enumerate(lines):
        y = top + i * row + row * .55
        s.text(gutter - 16, y, str(i + 1), "m", size - 1.5, "#4d6a92", "end")
        s.add(f'<g class="ln" style="animation-delay:{i * .07:.2f}s">')
        runs, at = [], 0
        for token in TOKENS.finditer(line):
            kind = token.lastgroup
            if runs and runs[-1][0] == kind:
                runs[-1][2] += token.group()
            else:
                runs.append([kind, token.start(), token.group()])
        for kind, start, text in runs:
            if text.strip():
                s.text(gutter + start * adv, y, text, "n" if kind == "kw" else "m", size, INK[kind])
        s.add("</g>")
    end = gutter + (len(lines[-1]) + .3) * adv
    s.add(f'<rect class="bl" x="{end:.1f}" y="{y - size * .82:.1f}" width="{adv:.1f}" height="{size * 1.1:.1f}" fill="{SOFT}"/>')
    s.save(f"about{'-narrow' if narrow else ''}.svg")


def scan(d, narrow):
    rows_ = [
        ("Subject", NAME), ("Role", "Full stack developer"),
        ("Campus", "Universitas Sumatera Utara"), ("Major", "Information Technology"),
        ("Focus", "Web, mobile, database"), ("Languages", ", ".join(d["langs"][:3])),
        ("Repositories", str(d["repos"])), ("Contributions", f"{d['total']:,}"),
        ("Active days", f"{d['active']} in the last year"), ("Longest streak", f"{d['longest']} days"),
        ("Contact", f"github.com/{USER}"),
    ]
    w = 420 if narrow else 860
    edge, gap, top = (14, 12, 54) if narrow else (20, 14, 60)
    cw, ch = 3.4, 5.6
    lw = w - 2 * edge if narrow else 390
    photo = Image.open(Path(__file__).resolve().parent / "portrait.png")
    cols = int((lw - 24) / cw)
    rows = round(cols * cw * photo.height / photo.width / ch)
    lh = round(38 + rows * ch + 8)
    rx, ry = (edge, top + lh + gap) if narrow else (edge + lw + gap, top)
    rw, rh = w - edge - rx, 46 + 27 * len(rows_) if narrow else lh
    h = ry + rh + edge
    s = Svg(w, h, "Profile scan. " + "; ".join(f"{a}: {b}" for a, b in rows_))

    s.window("./profile-scan --live" if narrow else f"{USER}@github ~ $ ./profile-scan --live")
    s.css.append("@keyframes live{0%,100%{opacity:1}50%{opacity:.25}}.live{animation:live 1.6s ease-in-out infinite}")
    live = w - 22 - width("LIVE", "n", 12)
    s.text(live, 26.5, "LIVE", "n", 12, SOFT)
    s.add(f'<circle class="live" cx="{live - 11:.1f}" cy="22.3" r="3.6" fill="{SOFT}"/>')
    for x, y, pw, ph, name in ((edge, top, lw, lh, "VISUAL.MAP"), (rx, ry, rw, rh, "SYSTEM.INFO")):
        s.add(f'<rect x="{x}" y="{y}" width="{pw}" height="{ph}" rx="12" fill="url(#pane)" stroke="{SOFT}" stroke-opacity=".85" stroke-width="1.6"/>')
        s.text(x + 16, y + 23, name, "n", 12, "#b9dcff")

    k = (cw / .6) / 1000
    ramp = ".:=+*#@"
    tones = ["#3a78c2", "#4a98ff", "#86c5ff", "#f0f7ff"]
    tone_of, alpha = (band.resize((cols, rows), Image.BOX) for band in photo.split())
    # Neighbouring equal characters become one pattern-filled strip, which keeps the scan light to animate.
    strips = {}
    for r in range(rows):
        for c in range(cols):
            if alpha.getpixel((c, r)) < 128:
                continue
            v = min(1, max(0, (tone_of.getpixel((c, r)) - 40) / 195))
            # Dark hair and shirt keep a dim character so the outline stays visible.
            char = ramp[min(6, 1 + round(v * 5.4))]
            tone = 0 if v < .25 else 1 if v < .48 else 2 if v < .8 else 3
            line = strips.setdefault((char, tone), [])
            if line and line[-1][0] == r and line[-1][1] + line[-1][2] == c:
                line[-1][2] += 1
            else:
                line.append([r, c, 1])
    px, py = edge + (lw - cols * cw) / 2, top + 38
    # The scan only travels down: the portrait appears exactly where the line has passed,
    # fades out once the line reaches the bottom, and the next scan starts from the top.
    span = lh
    off = span + 60
    down = 4 + 78 * (span + 4) / (off + 4)
    s.defs["sl"] = (f'<linearGradient id="sl" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{SOFT}" stop-opacity="0"/><stop offset="1" stop-color="{SOFT}" stop-opacity=".38"/></linearGradient>'
                    f'<clipPath id="seen"><rect class="scan" x="{edge}" y="{top - off - 20}" width="{lw}" height="{off + 20}" transform="translate(0 {off})"/></clipPath>'
                    f'<clipPath id="area"><rect x="{edge + 1}" y="{top + 1}" width="{lw - 2}" height="{lh - 2}" rx="11"/></clipPath>')
    s.css.append(f"@keyframes scan{{0%,4%{{transform:translateY(-4px)}}82%,94%{{transform:translateY({off}px)}}94.01%,100%{{transform:translateY(-4px)}}}}"
                 f"@keyframes face{{0%,{down + 2:.1f}%{{opacity:1}}{down + 10:.1f}%,94%{{opacity:0}}94.02%,100%{{opacity:1}}}}"
                 ".scan{animation:scan 7s linear infinite}.face{animation:face 7s linear infinite}")
    s.add(f'<g clip-path="url(#seen)"><g class="face"><g transform="translate({px:.1f} {py:.1f})">')
    for n, ((char, tone), line) in enumerate(strips.items()):
        s.defs[f"v{n}"] = (f'<pattern id="v{n}" width="{cw}" height="{ch}" patternUnits="userSpaceOnUse">'
                           f'<use href="#{s.glyph("n", char)}" fill="{tones[tone]}" transform="translate(0 {ch * .8:.2f}) scale({k:.5f} {-k:.5f})"/></pattern>')
        s.add(f'<path fill="url(#v{n})" d="' + "".join(f"M{c * cw:.4g} {r * ch:.4g}h{size * cw:.4g}v{ch}h-{size * cw:.4g}z" for r, c, size in line) + '"/>')
    s.add("</g></g></g>")

    size = 12.5 if narrow else 13.5
    row_h = 27 if narrow else (rh - 50) / len(rows_)
    for i, (a, b) in enumerate(rows_):
        yy = ry + 40 + row_h * (i + .5) + 1
        s.text(rx + 16, yy, a, "n", size, SOFT)
        s.text(rx + (134 if narrow else 146), yy, b, "m", size, TEXT)
    s.add(f'<g clip-path="url(#area)"><g class="scan" transform="translate(0 {off})">'
          f'<rect x="{edge}" y="{top - 48}" width="{lw}" height="48" fill="url(#sl)"/>'
          f'<rect x="{edge}" y="{top - 1}" width="{lw}" height="2" fill="#e4f2ff"/></g></g>')
    s.save(f"scan{'-narrow' if narrow else ''}.svg")


# Groups that share a line on wide screens. Every line is stretched to full width.
STACK_ROWS = [["Programming languages"], ["Frameworks"], ["Markup and style", "Libraries and runtime"],
              ["Database"], ["Data and ML", "Platforms and APIs"], ["Tools"]]


def stack(narrow):
    w, pad, gap, between = (420, 20, 8, 0) if narrow else (860, 28, 9, 24)
    height, icon, head = 78, 30, 26
    edge = "#4583c9"
    groups = {}
    for item in STACK:
        groups.setdefault(item["group"], []).append(item)
    s = Svg(w, 0, "Tech stack. " + ". ".join(f"{g}: {', '.join(i['name'] for i in items)}" for g, items in groups.items()))
    s.css.append("@keyframes tile{0%{opacity:0;transform:translateY(8px)}100%{opacity:1;transform:none}}.tile{animation:tile .5s ease-out both}"
                 f"@keyframes lit{{0%,6%,100%{{stroke:{edge}}}3%{{stroke:#e4f2ff}}}}.lit{{animation:lit 9s linear infinite}}")

    def draw(item, x, y, tile, order):
        s.add(f'<g class="tile" style="animation-delay:{order * .05:.2f}s">'
              f'<rect class="lit" style="animation-delay:{1.5 + order * .3:.1f}s" x="{x:.1f}" y="{y:.1f}" width="{tile:.1f}" height="{height}" rx="10" fill="url(#pane)" stroke="{edge}" stroke-width="1.3"/>')
        # Logos keep their own colours: full artwork where there is one, otherwise the brand colour.
        if "art" in item:
            bx, by, bw, bh = item["box"]
            k = icon / max(bw, bh)
            s.add(f'<g transform="translate({x + (tile - bw * k) / 2 - bx * k:.2f} {y + 14 + (icon - bh * k) / 2 - by * k:.2f}) scale({k:.4f})">{item["art"]}</g>')
        else:
            drawn = icon * item.get("zoom", 1)
            k = drawn / item["size"]
            s.add(f'<path transform="translate({x + (tile - drawn) / 2:.1f} {y + 14 + (icon - drawn) / 2:.1f}) scale({k:.4f})" fill="{item["fill"]}" d="{item["path"]}"/>')
        size = min(13, 13 * (tile - 8) / width(item["name"], "b", 13))
        s.text(x + tile / 2, y + 63, item["name"], "b", size, TEXT, "middle")
        s.add("</g>")

    y = 74
    lines = [[g] for line in STACK_ROWS for g in line] if narrow else STACK_ROWS
    for r, line in enumerate(lines):
        count = 4 if narrow else sum(len(groups[g]) for g in line)
        tile = (w - 2 * pad - gap * (count - len(line)) - between * (len(line) - 1)) / count
        x, rows = pad, 1
        for g in line:
            s.text(x, y, g, "s", 16, "#dceeff")
            for i, item in enumerate(groups[g]):
                row, col = divmod(i, count)
                draw(item, x + col * (tile + gap), y + 12 + row * (height + gap), tile, r + row + col)
            rows = max(rows, -(-len(groups[g]) // count))
            x += len(groups[g]) * (tile + gap) - gap + between
        y += 12 + rows * (height + gap) - gap + head + 8
    s.h = round(y - head - 8 + pad)
    body, s.body = s.body, []
    s.window("ls stack/")
    s.text(w - 24, 26.5, f"{len(STACK)} entries", "m", 13, MUTED, "end")
    s.body += body
    s.save(f"stack{'-narrow' if narrow else ''}.svg")


def activity(d, narrow):
    w = 420 if narrow else 860
    pad = 24 if narrow else 30
    first = d["days"][0][0]
    offset = (first.weekday() + 1) % 7
    weeks = {}
    for i, (day, n, lv) in enumerate(d["days"]):
        weeks.setdefault((i + offset) // 7, []).append((day, n, lv))
    weeks = [weeks[k] for k in sorted(weeks)]
    if narrow:
        weeks = weeks[-26:]
    pitch = (w - 2 * pad + 3) / len(weeks)
    cell = pitch - 3
    top = 112
    bottom = top + 7 * pitch
    h = round(bottom + 62)
    s = Svg(w, h, f"Contribution activity: {d['total']} contributions in the last year. A jet flies past and fires at the busiest days.")
    s.frame()
    s.text(pad, 42, "Contribution activity", "h", 21)
    sub = f"{d['total']:,} contributions in the last year"
    s.text(pad, 66, sub + (", last 26 weeks shown" if narrow else ""), "b", 15, MUTED)
    if not narrow:
        lx = w - pad - 34 - 5 * 15
        s.text(lx - 6, 42, "Less", "b", 13, MUTED, "end")
        for i, c in enumerate(LEVELS):
            s.add(f'<rect x="{lx + i * 15}" y="31" width="12" height="12" rx="2" fill="{c}"/>')
        s.text(w - pad, 42, "More", "b", 13, MUTED, "end")

    # The jet flies right for the first half of the loop and back for the second.
    # Every target shares one timeline per level or row, shifted by a negative delay.
    dur, shot = 20, .35
    x_of = lambda i: pad + i * pitch
    busiest = sorted(((n, wi, day) for wi, wk in enumerate(weeks) for day, n, _ in wk if n), reverse=True)
    targets, used = {}, set()
    for n, wi, day in busiest:
        way = 0 if (wi, 0) not in used else 1
        if len(targets) % 2 and (wi, 1) not in used:
            way = 1
        if (wi, way) in used or len(targets) >= (16 if narrow else 28):
            continue
        used.add((wi, way))
        across = wi / (len(weeks) - 1)
        targets[day] = dur * (across / 2 if way == 0 else 1 - across / 2)
    for lv in range(1, 5):
        s.css.append(f"@keyframes h{lv}{{0%{{fill:#fff}}3%,34%{{fill:{LEVELS[0]}}}40%,99.9%{{fill:{LEVELS[lv]}}}100%{{fill:#fff}}}}.h{lv}{{animation:h{lv} {dur}s linear infinite}}")
    jet_y = bottom + 26
    hit = 100 * shot / dur
    for row in range(7):
        rise = jet_y - 10 - (top + row * pitch) - cell / 2
        s.css.append(f"@keyframes b{row}{{0%{{opacity:1;transform:none}}{hit:.2f}%{{opacity:1;transform:translateY({-rise:.1f}px)}}{hit + .01:.2f}%,100%{{opacity:0;transform:translateY({-rise:.1f}px)}}}}.b{row}{{animation:b{row} {dur}s linear infinite}}")
    month, last_x = None, -99
    shots = []
    for wi, wk in enumerate(weeks):
        x = x_of(wi)
        if wk[0][0].month != month and x - last_x > 30 and x < w - pad - 20:
            last_x = x
            s.text(x, top - 10, wk[0][0].strftime("%b"), "b", 12.5, MUTED)
        month = wk[0][0].month
        for day, n, lv in wk:
            row = (day.weekday() + 1) % 7
            y = top + row * pitch
            box = f'x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2" fill="{LEVELS[lv]}"'
            if day in targets:
                fired = targets[day]
                s.add(f'<rect class="h{lv}" style="animation-delay:{fired + shot - 2 * dur:.2f}s" {box}/>')
                shots.append(f'<rect class="b{row}" style="animation-delay:{fired - 2 * dur:.2f}s" x="{x + cell / 2 - 1:.1f}" y="{jet_y - 14:.1f}" width="2" height="8" rx="1" fill="#d8ecff" opacity="0"/>')
            else:
                s.add(f'<rect {box}/>')
    s.add("".join(shots))
    a, b = x_of(0) + cell / 2, x_of(len(weeks) - 1) + cell / 2
    s.css.append(f"@keyframes jet{{0%,100%{{transform:none}}50%{{transform:translateX({b - a:.1f}px)}}}}.jet{{animation:jet {dur}s linear infinite}}"
                 "@keyframes fl{50%{transform:scaleY(.5)}}.fl{animation:fl .18s linear infinite;transform-origin:0 9px}")
    s.add(f'<g class="jet"><g transform="translate({a:.1f} {jet_y:.1f})"><path class="fl" d="M-2.5 9L0 18L2.5 9Z" fill="#559fff"/>'
          '<path d="M0 -13L2.6 -4L12 6V9L3 6.5L2.4 10H-2.4L-3 6.5L-12 9V6L-2.6 -4Z" fill="#e4efff"/></g></g>')
    s.save(f"activity{'-narrow' if narrow else ''}.svg")


def day_range(days, length_of):
    """First and last date of the longest or the current run of active days."""
    best = run = []
    for day, n, _ in days:
        run = run + [day] if n else []
        if len(run) >= max(1, len(best)):
            best = run
        if length_of == "current" and n == 0 and day != days[-1][0]:
            best = []
    if not best:
        return "no active run"
    a, b = best[0], best[-1]
    return f"{a.day} {a:%b}" if a == b else f"{a.day} {a:%b} to {b.day} {b:%b}"


def stats(d, narrow):
    w, h = (420, 440) if narrow else (860, 250)
    rows_ = [("Commits", f"{d['commits']:,}"), ("Pull requests", str(d["pulls"])),
             ("Public repositories", str(d["repos"])), ("Active days", str(d["active"]))]
    s = Svg(w, h, "Stats: " + ", ".join(f"{a} {b}" for a, b in rows_) + f". Current streak {d['current']} days, longest streak {d['longest']} days.")
    s.frame()
    pad = 24 if narrow else 30
    right = w - pad if narrow else 330
    s.text(pad, 44, "Stats", "h", 21)
    for i, (a, b) in enumerate(rows_):
        y = 86 + i * 38
        s.text(pad, y, a, "b", 16, MUTED)
        s.text(right, y, b, "s", 18, TEXT, "end")
        if i < 3:
            s.add(f'<path d="M{pad} {y + 14}H{right}" stroke="{LINE}" stroke-opacity=".6"/>')
    s.add(f'<path d="M{pad} 226H{w - pad}" stroke="{LINE}"/>' if narrow else f'<path d="M365 30V{h - 30}" stroke="{LINE}"/>')
    cx, cy, rad = (w / 2, 310, 50) if narrow else (612, 104, 54)
    side = 138 if narrow else 160
    first, last = d["days"][0][0], d["days"][-1][0]
    share = d["current"] / max(1, d["longest"])
    around = 2 * 3.14159 * rad
    s.css.append(f"@keyframes ring{{0%{{stroke-dashoffset:{around * share:.1f}}}100%{{stroke-dashoffset:0}}}}.ring{{animation:ring 1.4s cubic-bezier(.2,.7,.2,1) both}}")
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="none" stroke="{LEVELS[1]}" stroke-width="8"/>')
    if share:
        s.add(f'<circle class="ring" cx="{cx}" cy="{cy}" r="{rad}" fill="none" stroke="{SOFT}" stroke-width="8" stroke-linecap="round" '
              f'stroke-dasharray="{around * share:.1f} {around * 2:.1f}" transform="rotate(-90 {cx} {cy})"/>')
    s.text(cx, cy + 13, str(d["current"]), "h", 36, TEXT, "middle")
    label = cy + rad + 34
    s.text(cx, label, "Current streak", "s", 16, SOFT, "middle")
    s.text(cx, label + 22, day_range(d["days"], "current"), "b", 13.5, MUTED, "middle")
    # Left ring: one segment per month, brighter for busier months. Right ring: the
    # longest streak is the full circle that the current streak is measured against.
    small = 44 if narrow else 48
    months_ = {}
    for day, n, _ in d["days"]:
        months_[(day.year, day.month)] = months_.get((day.year, day.month), 0) + n
    peak = max(months_.values()) or 1
    s.css.append("@keyframes seg{0%{opacity:0}100%{opacity:1}}.seg{animation:seg .4s ease-out both}")
    for i, key in enumerate(sorted(months_)):
        n, one = months_[key], 1 / len(months_)
        tone = LEVELS[min(4, 1 + round(3 * (n / peak) ** .5))] if n else LEVELS[0]
        s.add(f'<path class="seg" style="animation-delay:{i * .1:.1f}s" fill="{tone}" d="{arc(cx - side, cy, small - 4, small + 4, i * one + .006, (i + 1) * one - .006)}"/>')
    full = 2 * 3.14159 * small
    s.css.append(f"@keyframes full{{0%{{stroke-dashoffset:{full:.1f}}}100%{{stroke-dashoffset:0}}}}.full{{animation:full 1.8s cubic-bezier(.2,.7,.2,1) both}}")
    s.add(f'<circle cx="{cx + side}" cy="{cy}" r="{small}" fill="none" stroke="{LEVELS[1]}" stroke-width="8"/>')
    if d["longest"]:
        s.add(f'<circle class="full" cx="{cx + side}" cy="{cy}" r="{small}" fill="none" stroke="{ACCENT}" stroke-width="8" '
              f'stroke-dasharray="{full:.1f} {full:.1f}" transform="rotate(-90 {cx + side} {cy})"/>')
    for x, value, name, note in ((cx - side, f"{d['total']:,}", "Contributions", f"since {first:%b %Y}"),
                                 (cx + side, str(d["longest"]), "Longest streak", day_range(d["days"], "longest"))):
        size = min(28, 28 * 1.35 * small / width(value, "h", 28))
        s.text(x, cy + size * .36, value, "h", size, TEXT, "middle")
        s.text(x, label, name, "s", 14 if narrow else 16, SOFT, "middle")
        s.text(x, label + 22, note, "b", 13.5, MUTED, "middle")
    s.save(f"stats{'-narrow' if narrow else ''}.svg")


SLICES = ["#d8ebff", "#8fc6ff", "#4a98ff", "#2a6bc8", "#1f4a88"]
REST = "#4b5d78"


def arc(cx, cy, r0, r1, a0, a1):
    from math import cos, pi, sin
    pt = lambda r, a: f"{cx + r * sin(2 * pi * a):.2f} {cy - r * cos(2 * pi * a):.2f}"
    big = int(a1 - a0 > .5)
    return f"M{pt(r1, a0)}A{r1} {r1} 0 {big} 1 {pt(r1, a1)}L{pt(r0, a1)}A{r0} {r0} 0 {big} 0 {pt(r0, a0)}Z"


def languages(d, narrow):
    w, h = (420, 520) if narrow else (860, 268)
    charts = [("Top languages by repo", d["by_repo"], "repos"), ("Top languages by commit", d["by_commit"], "commits")]
    s = Svg(w, h, ". ".join(f"{t}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda p: -p[1])) for t, c, _ in charts))
    s.frame()
    s.css.append("@keyframes sl{0%{opacity:0}100%{opacity:1}}.sl{animation:sl .5s ease-out both}")
    for i, (title, counts, unit) in enumerate(charts):
        ox, oy = (24, i * 254) if narrow else (30 + i * 415, 0)
        ranked = sorted(counts.items(), key=lambda p: (-p[1], p[0]))
        top = ranked[:5]
        if len(ranked) > 5:
            top.append(("Other", sum(v for _, v in ranked[5:])))
        total = sum(v for _, v in top)
        s.text(ox, oy + 44, title, "h", 19)
        cx, cy = ox + 296, oy + 152
        at = 0
        for j, (name, v) in enumerate(top):
            color = REST if name == "Other" else SLICES[j]
            y = oy + 84 + j * 28
            s.add(f'<rect x="{ox}" y="{y - 11}" width="13" height="13" rx="3" fill="{color}"/>')
            s.text(ox + 23, y, name, "b", 15.5)
            s.text(ox + 176, y, str(v), "s", 15, TEXT, "end")
            s.add(f'<path class="sl" style="animation-delay:{j * .12:.2f}s" d="{arc(cx, cy, 44, 74, at, min(at + v / total, at + .9999))}" fill="{color}" stroke="{BG}" stroke-width="2.5"/>')
            at += v / total
        s.text(cx, cy + 4, str(total), "h", 22, TEXT, "middle")
        s.text(cx, cy + 22, unit, "b", 13, MUTED, "middle")
    s.add(f'<path d="M24 264H{w - 24}" stroke="{LINE}"/>' if narrow else f'<path d="M422 30V{h - 30}" stroke="{LINE}"/>')
    s.save(f"languages{'-narrow' if narrow else ''}.svg")


def months(d, narrow):
    w, h = (420, 280) if narrow else (860, 290)
    pad = 24 if narrow else 30
    totals = {}
    for day, n, _ in d["days"]:
        totals[(day.year, day.month)] = totals.get((day.year, day.month), 0) + n
    keys = sorted(totals)
    values = [totals[k] for k in keys]
    peak = max(values)
    step = next(q for q in (5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000) if peak / q <= 4)
    ceil = step * -(-peak // step)
    x0, x1, y0, y1 = pad + 34, w - pad - 14, h - 48, 92
    px = [x0 + (x1 - x0) * i / (len(keys) - 1) for i in range(len(keys))]
    py = [y0 - (y0 - y1) * v / ceil for v in values]
    name = lambda k: dt.date(k[0], k[1], 1).strftime("%b")
    s = Svg(w, h, "Contributions per month: " + ", ".join(f"{name(k)} {k[0]} {v}" for k, v in zip(keys, values)))
    s.frame()
    s.text(pad, 44, "Contributions per month", "h", 21)
    for q in range(0, ceil + 1, step):
        y = y0 - (y0 - y1) * q / ceil
        s.add(f'<path d="M{x0} {y:.1f}H{x1}" stroke="{LINE}" stroke-opacity="{1 if q == 0 else .55}"/>')
        s.text(x0 - 10, y + 4.5, str(q), "b", 13, MUTED, "end")
    # Monotone curve: never rises above or dips below the monthly values.
    n = len(px)
    gx = px[1] - px[0]
    m = [(py[i + 1] - py[i]) / gx for i in range(n - 1)]
    slope = [m[0]] + [0 if m[i - 1] * m[i] <= 0 else 2 * m[i - 1] * m[i] / (m[i - 1] + m[i]) for i in range(1, n - 1)] + [m[-1]]
    line = f"M{px[0]:.1f} {py[0]:.1f}" + "".join(
        f"C{px[i] + gx / 3:.1f} {py[i] + slope[i] * gx / 3:.1f} {px[i + 1] - gx / 3:.1f} {py[i + 1] - slope[i + 1] * gx / 3:.1f} {px[i + 1]:.1f} {py[i + 1]:.1f}" for i in range(n - 1))
    s.defs["reveal"] = f'<clipPath id="reveal"><rect class="rv" x="{x0 - 6}" y="0" width="{x1 - x0 + 40}" height="{h}"/></clipPath>'
    s.css.append(f"@keyframes rv{{0%{{transform:translateX({x0 - x1 - 46}px)}}100%{{transform:none}}}}.rv{{animation:rv 2s ease-out both}}")
    s.add(f'<g clip-path="url(#reveal)"><path d="{line}L{px[-1]:.1f} {y0}L{px[0]:.1f} {y0}Z" fill="{ACCENT}" fill-opacity=".16"/>'
          f'<path d="{line}" fill="none" stroke="{ACCENT}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
    top = values.index(peak)
    s.add(f'<circle cx="{px[top]:.1f}" cy="{py[top]:.1f}" r="5" fill="{SOFT}" stroke="{BG}" stroke-width="2"/></g>')
    s.text(px[top] - (12 if top > n / 2 else -12), py[top] + 5, f"{peak:,} in {name(keys[top])}", "s", 15, TEXT, "end" if top > n / 2 else "start")
    for i in range(0, n, 2):
        s.text(px[i], y0 + 24, name(keys[i]) + (f" {keys[i][0]}" if i == 0 and not narrow else ""), "b", 13, MUTED, "middle")
    s.save(f"months{'-narrow' if narrow else ''}.svg")


if __name__ == "__main__":
    data = load_data()
    refresh_avatar()
    for small in (False, True):
        header(small)
        card(data, small)
        about(small)
        scan(data, small)
        stack(small)
        activity(data, small)
        stats(data, small)
        languages(data, small)
        months(data, small)
    print({k: v for k, v in data.items() if k != "days"})
