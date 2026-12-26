#!/usr/bin/env python3
"""Génère les SVG animés du profil (aucune dépendance externe)."""
import datetime as dt
import html
import pathlib
import random
import re
import urllib.request

USER = "Hypotew"
# Du plus sombre au plus clair. Changer ces cinq couleurs change tout le profil.
SHADES = ["#0e2a47", "#14508c", "#1f7fd6", "#4fb3ff", "#c4e6ff"]
BG, EMPTY, TEXT, MUTED = "#050a12", "#0d1826", "#eef6ff", "#8ba3bd"

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
MONTHS = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()
MONO = ('ui-monospace,"JetBrains Mono",SFMono-Regular,"SF Mono",Menlo,Consolas,'
        '"DejaVu Sans Mono","Liberation Mono",monospace')

FONT = {
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "Y": ["1...1", "1...1", ".1.1.", "..1..", "..1..", "..1..", "..1.."],
    "P": ["1111.", "1...1", "1...1", "1111.", "1....", "1....", "1...."],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "X": ["1...1", "1...1", ".1.1.", "..1..", ".1.1.", "1...1", "1...1"],
}

# Les chiffres des icônes sont des niveaux de SHADES (1 à 5).
PROJECTS = [
    ("vkeep", "vKeep", ["Verrou de console Linux qui", "photographie les intrus."], "C++ · PAM · Discord",
     ["..44444..", ".44...44.", ".4.....4.", "333333333", "333353333", "333353333", "333355533", "333333333", "222222222"]),
    ("radiovision", "RadioVision 3D", ["L'évolution d'une tumeur en 3D,", "expliquée aux patients."], "React · Three.js",
     ["...333...", ".3344433.", ".3455443.", "334554433", "334444333", "233443332", ".2333332.", ".2223222.", "...222..."]),
    ("polyglint", "Polyglint", ["Un seul style de code pour", "Python, JavaScript et Lua."], "Python · CLI",
     [".........", "........5", ".......55", "......44.", "4....44..", "44..33...", ".4433....", "..33.....", "........."]),
    ("portfolio", "Portfolio", ["Mon site, conçu comme un", "bureau macOS."], "React · Three.js",
     ["222222222", "253423222", "222222222", "3.......3", "3.444...3", "3.444.4.3", "3.....4.3", "3.......3", "333333333"]),
]
STACK = [("langages", "C  C++  Lua  Python  JavaScript  Java"), ("web et 3D", "React  Three.js  Blender"),
         ("jeu vidéo", "Unreal Engine  Source Engine"), ("système", "Arch Linux  Hyprland")]


def cells(points, step, size):
    """Un seul tracé pour une liste de carrés (x, y)."""
    return "".join(f"M{x:g} {y:g}h{size:g}v{size:g}h-{size:g}z" for x, y in points)


def svg(name, w, h, label, css, body):
    doc = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(label)}">
<style>
text{{font-family:{MONO};fill:{TEXT};white-space:pre}}
.m{{fill:{MUTED}}}
@keyframes in{{from{{opacity:0}}}}
{css}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{w}" height="{h}" rx="14" fill="{BG}"/>
{body}
</svg>
'''
    (OUT / f"{name}.svg").write_text(doc, encoding="utf-8")


def hero():
    rnd = random.Random(7)
    grid = (ROOT / "scripts/avatar.txt").read_text().split()
    css = ["@keyframes g{0%,91%,100%{transform:none}92%{transform:translateX(var(--a))}"
           "93.5%{transform:translateX(var(--b))}95%{transform:none}96%{transform:translateX(var(--b))}97%{transform:none}}",
           ".g{animation:g 7s 3s infinite}",
           "@keyframes fly{from{opacity:0;transform:translate(var(--x),var(--y))}}",
           ".f{animation:fly 1.3s cubic-bezier(.16,1,.3,1) backwards}"]
    body, step = [], 7
    for band in range(14):
        groups = {}
        for y in range(band * 4, band * 4 + 4):
            for x, c in enumerate(grid[y]):
                if c != "0":
                    groups.setdefault(rnd.randrange(3), {}).setdefault(int(c), []).append((40 + x * step, 24 + y * step))
        amp = rnd.choice([0, 0, 7, -7, 14, -21, 21])
        inner = ""
        for _, levels in sorted(groups.items()):
            paths = "".join(f'<path fill="{SHADES[l - 1]}" d="{cells(p, step, 6)}"/>' for l, p in sorted(levels.items()))
            inner += (f'<g class="f" style="--x:{rnd.randrange(-160, 160)}px;--y:{rnd.randrange(-120, 120)}px;'
                      f'animation-delay:{rnd.uniform(.1, 1.1):.2f}s">{paths}</g>')
        body.append(f'<g class="g" style="--a:{amp}px;--b:{-amp // 2}px">{inner}</g>')
    # Nom : chaque carré tombe à sa place, puis une onde lumineuse le traverse.
    css += ["@keyframes drop{from{opacity:0;transform:translateY(-70px)}}",
            ".d{animation:drop .6s cubic-bezier(.16,1,.3,1) backwards}",
            f"@keyframes wave{{0%,12%,100%{{fill:{SHADES[2]}}}5%{{fill:{SHADES[4]}}}}}",
            f".w{{fill:{SHADES[2]};animation:wave 6s infinite backwards}}"]
    cx, p = 0, 16.4
    for ch in "HYPOTEX":
        for col in range(5):
            pts = [(478 + cx * p, 112 + r * p) for r in range(7) if FONT[ch][r][col] == "1"]
            body.append(f'<g class="d" style="animation-delay:{.7 + cx * .025:.2f}s">'
                        f'<path class="w" style="animation-delay:{2.6 + cx * .04:.2f}s" d="{cells(pts, p, 14)}"/></g>')
            cx += 1
        cx += 1
    css += [".t1,.t2{animation:in .6s 2s backwards}.t2{animation-delay:2.3s}"]
    body.append('<text class="t1" x="478" y="282" font-size="30" font-weight="700">Étudiant développeur à Epitech</text>'
                '<text class="t2 m" x="478" y="322" font-size="24">C, Lua, 3D et jeu vidéo</text>')
    svg("hero", 1200, 440, "Hypotex, étudiant développeur à Epitech", "\n".join(css), "\n".join(body))


def fetch_year():
    req = urllib.request.Request(f"https://github.com/users/{USER}/contributions", headers={"User-Agent": "profile-generator"})
    page = urllib.request.urlopen(req, timeout=30).read().decode()
    days = {}
    for tag in re.findall(r"<td[^>]*data-date[^>]*>", page):
        days[dt.date.fromisoformat(re.search(r'data-date="([^"]+)"', tag)[1])] = int(re.search(r'data-level="(\d)"', tag)[1])
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    if len(days) < 300 or not total:
        raise SystemExit("Calendrier GitHub illisible : fichiers existants conservés.")
    return days, int(total[1].replace(",", ""))


def year(days, total):
    first = min(days)
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)
    p, x0, y0 = 21, 40, 112
    cols, labels = {}, ""
    for day, level in sorted(days.items()):
        n = (day - first).days
        cols.setdefault(n // 7, []).append((n % 7, level))
        if day.day <= 7 and n % 7 == 0 and n // 7 < 52:
            labels += f'<text class="m" x="{x0 + n // 7 * p}" y="{y0 - 14}" font-size="18">{MONTHS[day.month - 1]}</text>'
    css = ["@keyframes pop{from{opacity:0;transform:translateY(-60px)}}",
           ".c{animation:pop .7s cubic-bezier(.16,1,.3,1) backwards}",
           "@keyframes scan{0%,9%,100%{opacity:1}4%{opacity:.35}}.s{animation:scan 6s infinite backwards}"]
    body = [f'<text x="{x0}" y="58" font-size="28" font-weight="700">{total} contributions en un an</text>', labels]
    for c, items in sorted(cols.items()):
        by = {}
        for r, level in items:
            by.setdefault(level, []).append((x0 + c * p, y0 + r * p))
        off = cells(by.pop(0, []), p, 18)
        lit = "".join(f'<path fill="{SHADES[l]}" d="{cells(pts, p, 18)}"/>' for l, pts in sorted(by.items()))
        body.append(f'<path fill="{EMPTY}" d="{off}"/>' if off else "")
        if lit:
            body.append(f'<g class="c" style="animation-delay:{.3 + c * .03:.2f}s"><g class="s" style="animation-delay:{3 + c * .05:.2f}s">{lit}</g></g>')
    svg("year", 1200, 286, f"{total} contributions en un an", "\n".join(css), "\n".join(body))


def projects():
    for k, (slug, name, desc, tech, icon) in enumerate(PROJECTS):
        css = ("@keyframes b{from{opacity:0;transform:translate(var(--x),var(--y))}}"
               ".b{animation:b 1s cubic-bezier(.16,1,.3,1) backwards}.t{animation:in .6s .9s backwards}"
               "@keyframes p{0%,14%,100%{opacity:1}7%{opacity:.4}}.p{animation:p 5s infinite backwards}")
        rnd, body = random.Random(k), []
        for diag in range(17):
            by = {}
            for r, row in enumerate(icon):
                for c, l in enumerate(row):
                    if l != "." and r + c == diag:
                        by.setdefault(int(l), []).append((32 + c * 14, 42 + r * 14))
            if by:
                inner = "".join(f'<path fill="{SHADES[l - 1]}" d="{cells(pts, 14, 12)}"/>' for l, pts in sorted(by.items()))
                body.append(f'<g class="b" style="--x:{rnd.randrange(-60, 60)}px;--y:{rnd.randrange(-60, 60)}px;animation-delay:{.2 + diag * .05:.2f}s">'
                            f'<g class="p" style="animation-delay:{2.5 + k * .6 + diag * .06:.2f}s">{inner}</g></g>')
        lines = "".join(f'<text x="186" y="{102 + i * 28}" font-size="19">{html.escape(d)}</text>' for i, d in enumerate(desc))
        body.append(f'<g class="t"><text x="186" y="64" font-size="28" font-weight="700" style="fill:{SHADES[3]}">{name}</text>'
                    f'{lines}<text class="m" x="186" y="168" font-size="18">{tech}</text></g>')
        svg(slug, 590, 208, f"{name} : {' '.join(desc)}", css, "\n".join(body))


def stack():
    css = ".r{animation:in .6s backwards}"
    body = []
    for i, (k, v) in enumerate(STACK):
        y = 60 + i * 46
        body.append(f'<g class="r" style="animation-delay:{.2 + i * .2:.1f}s"><path fill="{SHADES[i + 1]}" d="{cells([(40, y - 17)], 1, 18)}"/>'
                    f'<text class="m" x="76" y="{y}" font-size="24">{k}</text><text x="270" y="{y}" font-size="24">{v}</text></g>')
    svg("stack", 1200, 240, "Stack technique", css, "\n".join(body))


if __name__ == "__main__":
    data = fetch_year()
    OUT.mkdir(exist_ok=True)
    hero()
    year(*data)
    projects()
    stack()
