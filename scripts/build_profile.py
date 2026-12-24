"""Draws the profile panels in assets/ from public GitHub data.

    pip install fonttools pillow
    python scripts/build_profile.py

Every panel is a self-contained SVG: text is stored as outlines, so nothing is
loaded from another server when the README is viewed.
"""
import datetime as dt
import html
import json
import os
import re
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

STACK = [
    ("Languages", ["Python", "PHP", "JavaScript", "TypeScript", "Dart", "Kotlin", "Java", "C++", "C"]),
    ("Front end", ["HTML", "CSS", "Bootstrap", "Tailwind CSS", "React", "Next.js", "Vite", "Three.js"]),
    ("Back end", ["Laravel", "Livewire", "Filament", "Node.js", "Express", "Prisma"]),
    ("Mobile", ["Flutter", "Jetpack Compose", "Android"]),
    ("Database", ["Supabase", "Neon", "PostgreSQL", "MySQL", "MariaDB", "SQLite", "SPARQL"]),
    ("Data and ML", ["pandas", "NumPy", "scikit-learn", "Streamlit", "Jupyter"]),
    ("APIs", ["Google Maps", "Midtrans", "Gemini"]),
    ("Tools", ["Git", "GitHub", "Docker", "Nginx", "Vercel", "Figma", "VS Code"]),
]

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

    def frame(self, title=None, right=None):
        w, h = self.w, self.h
        self.add(f'<rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="14" fill="{BG}" stroke="url(#edge)" stroke-width="3"/>')
        if title:
            self.add(f'<path d="M3 40H{w-3}" stroke="{LINE}"/>')
            self.text(24, 26, title, "m", 13, MUTED)
        if right:
            self.text(w - 24, 26, right, "m", 13, MUTED, "end")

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
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as res:
        return res.read().decode("utf-8")


def load_data():
    page = fetch(f"https://github.com/users/{USER}/contributions")
    cells = re.findall(r'data-date="([\d-]+)" id="([^"]+)" data-level="(\d)"', page)
    tips = dict(re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contribution', page))
    if len(cells) < 300 or len(tips) < 300:
        raise SystemExit("Contribution calendar could not be read, assets left unchanged.")
    days = sorted((dt.date.fromisoformat(d), int(tips[i].replace(",", "").replace("No", "0")), int(lv)) for d, i, lv in cells)

    repos = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100"))
    own = [r for r in repos if not r["fork"] and r["name"] != USER]
    sizes = {}
    for r in own:
        for lang, size in json.loads(fetch(r["languages_url"])).items():
            lang = "PHP" if lang == "Blade" else lang
            sizes[lang] = sizes.get(lang, 0) + size
    skip = {"HTML", "CSS", "Jupyter Notebook"}
    ranked = sorted(((n, s) for n, s in sizes.items() if n not in skip), key=lambda p: -p[1])
    total = sum(s for _, s in ranked)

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
        "repos": len(repos), "langs": [(n, 100 * s / total) for n, s in ranked[:6]],
    }


# ---------------------------------------------------------------- panels

def header(narrow):
    w = 420 if narrow else 860
    pad = 22 if narrow else 30
    cw, ch = (4.7, 7) if narrow else (6.2, 9.4)
    cols = int((w - 2 * pad) / cw)
    word = "ANDRE"
    scale = 8
    font = ImageFont.truetype(str(FONTS / FACES["h"]), 400)
    box = font.getbbox(word)
    mask = Image.new("L", (box[2] - box[0], box[3] - box[1]))
    ImageDraw.Draw(mask).text((-box[0], -box[1]), word, 255, font)
    rows = round(mask.height / mask.width * cols * cw / ch)
    mask = mask.resize((cols * scale, rows * scale)).resize((cols, rows), Image.BOX)

    top = 62
    base = top + rows * ch
    h = round(base + 62)
    s = Svg(w, h, f"{NAME}. {GREETINGS[1]}.")
    s.frame(f"{USER}@github: ~")
    k = (cw / 0.6) / 1000
    dur = 9
    s.css.append("@keyframes on{0%{opacity:0}100%{opacity:1}}.c{animation:on .3s linear both}"
                 f"@keyframes sweep{{0%,35%{{transform:translateX(-160px)}}75%,100%{{transform:translateX({w + 40}px)}}}}"
                 f".sw{{animation:sweep {dur}s linear infinite}}")

    def letters(fill, extra=""):
        s.add(f'<g fill="{fill}" {extra}>')
        for c in range(cols):
            col = []
            for r in range(rows):
                v = mask.getpixel((c, r))
                if v > 70:
                    gid = s.glyph("n", "=" if v > 190 else "-")
                    col.append(f'<use href="#{gid}" y="{round(-(r * ch) / k)}"/>')
            if col:
                anim = "" if extra else f' class="c" style="animation-delay:{c * 0.01:.2f}s"'
                s.add(f'<g{anim}><g transform="translate({pad + c * cw:.1f} {top + ch * .8:.1f}) scale({k:.4f} {-k:.4f})">{"".join(col)}</g></g>')
        s.add("</g>")
    letters(ACCENT)
    s.defs["beam"] = ('<linearGradient id="beam"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/>'
                      '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                      f'<mask id="bm" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><rect class="sw" y="0" width="140" height="{h}" fill="url(#beam)"/></mask>')
    letters("#d8ecff", 'mask="url(#bm)"')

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


def chips(s, x, y, right, items, size, gap=8, pad=12, height=30, delay=None):
    x0 = x
    for i, item in enumerate(items):
        cw = width(item, "m", size) + 2 * pad
        if x + cw > right:
            x, y = x0, y + height + gap
        anim = f' class="chip" style="animation-delay:{delay + i * .06:.2f}s"' if delay is not None else ""
        s.add(f'<g{anim}><rect x="{x:.1f}" y="{y}" width="{cw:.1f}" height="{height}" rx="6" fill="{INNER}" stroke="{LINE}"/>')
        s.text(x + pad, y + height / 2 + size * .35, item, "m", size, TEXT)
        s.add("</g>")
        x += cw + gap
    return y + height


def card(d, narrow):
    w, h = (420, 262) if narrow else (860, 214)
    s = Svg(w, h, f"{NAME}, full stack developer. {d['total']} contributions in the last year.")
    s.frame()
    langs = [n for n, _ in d["langs"][:4]]
    if narrow:
        s.text(24, 42, f"@{USER}", "m", 14, SOFT)
        s.text(24, 78, "Andre Al Farizi", "h", 29)
        s.text(24, 110, "Sebayang", "h", 29)
        s.text(24, 140, "Full stack developer, web and mobile", "b", 16, MUTED)
        chips(s, 24, 158, w - 20, langs, 13, pad=10)
        nw = s.text(24, 232, f"{d['total']:,}", "h", 26, SOFT)
        s.text(34 + nw, 232, "contributions in the last year", "b", 16, MUTED)
    else:
        s.text(34, 52, f"@{USER}", "m", 15, SOFT)
        s.text(33, 95, NAME, "h", 34)
        s.text(34, 127, "Full stack developer, web and mobile", "b", 19, MUTED)
        chips(s, 34, 152, 640, langs, 14)
        s.text(w - 34, 95, f"{d['total']:,}", "h", 42, SOFT, "end")
        s.text(w - 34, 122, "contributions", "b", 16, MUTED, "end")
        s.text(w - 34, 143, "in the last year", "b", 16, MUTED, "end")
    s.save(f"card{'-narrow' if narrow else ''}.svg")


def scan(d, narrow):
    rows_ = [
        ("campus", "Universitas Sumatera Utara"), ("major", "Information Technology"),
        ("focus", "Web, mobile, database"),
        ("languages", ", ".join(n for n, _ in d["langs"][:3])),
        ("repositories", str(d["repos"])), ("active days", f"{d['active']} in the last year"),
        ("longest streak", f"{d['longest']} days"), ("contact", f"github.com/{USER}"),
    ]
    w = 420 if narrow else 860
    size = 12.5 if narrow else 14.5
    pw = w - 40 if narrow else 390
    cw, ch = 3.4, 5.6
    cols = int((pw - 24) / cw)
    photo = Image.open(Path(__file__).resolve().parent / "portrait.png")
    rows = round(cols * cw * photo.height / photo.width / ch)
    ph = round(rows * ch + 13)
    row_h = 30 if narrow else (ph - 12) / len(rows_)
    h = 56 + ph + (20 + round(row_h * len(rows_)) if narrow else 0) + 20
    s = Svg(w, h, "Profile scan. " + "; ".join(f"{a}: {b}" for a, b in rows_))
    s.frame("./profile-scan --live", None if narrow else f"{USER}@github")
    s.add(f'<rect x="20" y="56" width="{pw}" height="{ph}" rx="8" fill="{INNER}" stroke="{LINE}"/>')
    k = (cw / .6) / 1000
    ramp = ".:=+*#@"
    tones = ["#3a78c2", "#4a98ff", "#86c5ff", "#f0f7ff"]
    tone_of, alpha = (band.resize((cols, rows), Image.BOX) for band in photo.split())
    layers = {t: [] for t in tones}
    for r in range(rows):
        for c in range(cols):
            if alpha.getpixel((c, r)) < 128:
                continue
            v = min(1, max(0, (tone_of.getpixel((c, r)) - 40) / 195))
            # Dark hair and shirt keep a dim character so the outline stays visible.
            char = ramp[min(6, 1 + round(v * 5.4))]
            tone = tones[0 if v < .25 else 1 if v < .48 else 2 if v < .8 else 3]
            layers[tone].append(f'<use href="#{s.glyph("n", char)}" x="{c * 600}" y="{round(-r * ch / k)}"/>')
    s.add(f'<g transform="translate(32 {69 + ch * .8:.1f}) scale({k:.4f} {-k:.4f})">')
    for tone, uses in layers.items():
        s.add(f'<g fill="{tone}">{"".join(uses)}</g>')
    s.add("</g>")
    s.defs["sl"] = ('<linearGradient id="sl" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#7cc0ff" stop-opacity="0"/>'
                    '<stop offset=".9" stop-color="#7cc0ff" stop-opacity=".32"/><stop offset="1" stop-color="#d8ecff" stop-opacity=".9"/></linearGradient>'
                    f'<clipPath id="pc"><rect x="21" y="57" width="{pw - 2}" height="{ph - 2}" rx="7"/></clipPath>')
    s.css.append(f"@keyframes scan{{0%{{transform:none}}100%{{transform:translateY({ph + 60}px)}}}}.scan{{animation:scan 4.5s linear infinite}}")
    s.add(f'<g clip-path="url(#pc)"><rect class="scan" x="20" y="-4" width="{pw}" height="60" fill="url(#sl)"/></g>')
    x = 24 if narrow else 20 + pw + 28
    y = 56 + ph + 34 if narrow else 56 + row_h * .5 + 11
    for i, (a, b) in enumerate(rows_):
        yy = y + i * row_h
        s.text(x, yy, a, "m", size, MUTED)
        s.text(w - 24, yy, b, "m", size, TEXT, "end")
        if i < len(rows_) - 1:
            s.add(f'<path d="M{x} {yy + row_h * .5 - 5:.1f}H{w - 24}" stroke="{LINE}" stroke-opacity=".6"/>')
    s.save(f"scan{'-narrow' if narrow else ''}.svg")


def stack(narrow):
    w = 420 if narrow else 860
    s = Svg(w, 0, "Tech stack. " + ". ".join(f"{g}: {', '.join(i)}" for g, i in STACK))
    s.css.append("@keyframes chip{0%{opacity:0;transform:translateY(6px)}100%{opacity:1;transform:none}}.chip{animation:chip .5s ease-out both}")
    y = 62
    body = s.body
    for gi, (group, items) in enumerate(STACK):
        if narrow:
            s.text(24, y + 12, group, "s", 16, SOFT)
            y = chips(s, 24, y + 24, w - 20, items, 13, pad=10, delay=gi * .15) + 22
        else:
            s.text(30, y + 21, group, "s", 17, SOFT)
            y = chips(s, 146, y, w - 24, items, 13, gap=7, pad=10, height=32, delay=gi * .15) + 14
            if gi < len(STACK) - 1:
                s.add(f'<path d="M30 {y}H{w - 30}" stroke="{LINE}" stroke-opacity=".6"/>')
                y += 14
    s.h = y + 10
    s.body = []
    s.frame("ls ~/stack", None if narrow else f"{sum(len(i) for _, i in STACK)} entries")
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

    dur, start, end = 16, .04, .80
    x_of = lambda i: pad + i * pitch
    busiest = sorted(((n, wi, day) for wi, wk in enumerate(weeks) for day, n, _ in wk if n), reverse=True)
    targets, used = {}, set()
    for n, wi, day in busiest:
        if wi not in used and len(targets) < (12 if narrow else 20):
            used.add(wi)
            targets[day] = len(targets)
    jet_y = bottom + 26
    month, last_x = None, -99
    shots = []
    for wi, wk in enumerate(weeks):
        x = x_of(wi)
        if wk[0][0].month != month and x - last_x > 30 and x < w - pad - 20:
            month, last_x = wk[0][0].month, x
            s.text(x, top - 10, wk[0][0].strftime("%b"), "b", 12.5, MUTED)
        month = wk[0][0].month
        for day, n, lv in wk:
            y = top + ((day.weekday() + 1) % 7) * pitch
            box = f'x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2"'
            if day in targets:
                i = targets[day]
                t = 100 * (start + (end - start) * wi / (len(weeks) - 1))
                s.css.append(f"@keyframes h{i}{{0%,{t:.2f}%{{fill:{LEVELS[lv]}}}{t + .5:.2f}%{{fill:#fff}}{t + 2.5:.2f}%,93%{{fill:{LEVELS[0]}}}98%,100%{{fill:{LEVELS[lv]}}}}}.h{i}{{animation:h{i} {dur}s linear infinite}}")
                s.add(f'<rect class="h{i}" {box} fill="{LEVELS[lv]}"/>')
                dy = jet_y - 10 - y - cell / 2
                s.css.append(f"@keyframes b{i}{{0%,{t - 2:.2f}%{{opacity:0;transform:none}}{t - 1.9:.2f}%{{opacity:1;transform:none}}{t:.2f}%{{opacity:1;transform:translateY({-dy:.1f}px)}}{t + .1:.2f}%,100%{{opacity:0;transform:translateY({-dy:.1f}px)}}}}.b{i}{{animation:b{i} {dur}s linear infinite}}")
                shots.append(f'<rect class="b{i}" x="{x + cell / 2 - 1:.1f}" y="{jet_y - 14:.1f}" width="2" height="8" rx="1" fill="#d8ecff" opacity="0"/>')
            else:
                s.add(f'<rect {box} fill="{LEVELS[lv]}"/>')
    s.add("".join(shots))
    a, b = x_of(0) + cell / 2, x_of(len(weeks) - 1) + cell / 2
    mid = (a + b) / 2
    s.css.append(f"@keyframes jet{{0%{{transform:translateX({-mid - 30:.1f}px)}}{start * 100:.0f}%{{transform:translateX({a - mid:.1f}px)}}{end * 100:.0f}%{{transform:translateX({b - mid:.1f}px)}}86%,100%{{transform:translateX({w - mid + 40:.1f}px)}}}}.jet{{animation:jet {dur}s linear infinite}}"
                 "@keyframes fl{50%{transform:scaleY(.5)}}.fl{animation:fl .18s linear infinite;transform-origin:0 9px}")
    s.add(f'<g class="jet"><g transform="translate({mid:.1f} {jet_y:.1f})"><path class="fl" d="M-2.5 9L0 18L2.5 9Z" fill="#559fff"/>'
          '<path d="M0 -13L2.6 -4L12 6V9L3 6.5L2.4 10H-2.4L-3 6.5L-12 9V6L-2.6 -4Z" fill="#e4efff"/></g></g>')
    s.save(f"activity{'-narrow' if narrow else ''}.svg")


def signal(d, narrow):
    w = 420 if narrow else 860
    pad = 24 if narrow else 30
    best_day, best_n, _ = d["best"]
    tiles = [("Current streak", f"{d['current']} days"), ("Longest streak", f"{d['longest']} days"),
             ("Active days", str(d["active"])), (f"Best day, {best_day.day} {best_day:%b}", str(best_n))]
    h = 452 if narrow else 286
    s = Svg(w, h, "Code by language: " + ", ".join(f"{n} {p:.0f}%" for n, p in d["langs"]) + ". " + ". ".join(f"{a}: {b}" for a, b in tiles))
    s.frame()
    s.text(pad, 42, "Code by language", "h", 21)
    s.text(pad, 66, "Share of source code, markup and notebooks excluded", "b", 15, MUTED)
    bar_x = pad + 96
    right = w - pad if narrow else 520
    full = right - bar_x - 46
    top_pct = d["langs"][0][1]
    s.css.append("@keyframes grow{0%{transform:scaleX(0)}100%{transform:none}}.g{animation:grow 1.1s cubic-bezier(.2,.7,.2,1) both}")
    for i, (name, pct) in enumerate(d["langs"]):
        y = 92 + i * 28
        bw = max(4, full * pct / top_pct)
        s.text(pad, y + 12, name, "b", 15.5)
        s.add(f'<g transform="translate({bar_x} {y})"><path class="g" style="animation-delay:{i * .08:.2f}s" d="M0 0H{bw - 4:.1f}a4 4 0 0 1 4 4V11a4 4 0 0 1 -4 4H0Z" fill="{ACCENT}"/></g>')
        s.text(bar_x + bw + 9, y + 12, f"{pct:.0f}%", "s", 14.5)
    for i, (label, value) in enumerate(tiles):
        if narrow:
            x, y = pad + (i % 2) * 190, 296 + (i // 2) * 74
        else:
            x, y = 580 + (i % 2) * 136, 96 + (i // 2) * 86
        s.text(x, y, label, "b", 14.5, MUTED)
        s.text(x, y + 32, value, "h", 25, SOFT)
    if narrow:
        s.add(f'<path d="M{pad} 270H{w - pad}" stroke="{LINE}"/>')
    else:
        s.add(f'<path d="M550 88V{h - 34}" stroke="{LINE}"/>')
    s.save(f"signal{'-narrow' if narrow else ''}.svg")


if __name__ == "__main__":
    data = load_data()
    for small in (False, True):
        header(small)
        card(data, small)
        scan(data, small)
        stack(small)
        activity(data, small)
        signal(data, small)
    print({k: v for k, v in data.items() if k != "days"})
