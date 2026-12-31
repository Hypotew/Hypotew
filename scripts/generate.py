#!/usr/bin/env python3
"""Génère les SVG animés du profil (aucune dépendance externe)."""
import base64
import datetime as dt
import html
import json
import math
import os
import pathlib
import random
import re
import urllib.request

USER = "Hypotew"
# Dégradé de vKeep, de gauche à droite. Changer ces trois couleurs change tout le profil.
GRADIENT = ["#3f6fd7", "#8864d8", "#d75767"]
ACCENT = "#a98af0"
BG, BORDER, EMPTY, TEXT, MUTED = "#0a0911", "#2d2547", "#1a1629", "#f4f1fb", "#9c95b3"
LANG_COLORS = ["#4a7be6", "#e0606c", "#9168e4", "#ddd3f8", "#6f6390", "#3b3352"]
# Cinq niveaux de luminosité du dégradé, définis dans chaque image par svg().
SHADES = [f"url(#s{n})" for n in range(1, 6)]

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MONO = ('JB,ui-monospace,"JetBrains Mono",SFMono-Regular,"SF Mono",Menlo,Consolas,'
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
    ("vkeep", "vKeep", ["Linux console lock that", "takes photos of intruders."], "C++ · PAM · Discord",
     ["..44444..", ".44...44.", ".4.....4.", "333333333", "333353333", "333353333", "333355533", "333333333", "222222222"]),
    ("radiovision", "RadioVision 3D", ["Tumor progression in 3D,", "made clear for patients."], "React · Three.js",
     ["...333...", ".3344433.", ".3455443.", "334554433", "334444333", "233443332", ".2333332.", ".2223222.", "...222..."]),
    ("polyglint", "Polyglint", ["One code style for Python,", "JavaScript and Lua."], "Python · CLI",
     [".........", "........5", ".......55", "......44.", "4....44..", "44..33...", ".4433....", "..33.....", "........."]),
    ("portfolio", "Portfolio", ["My website, designed as", "a macOS desktop."], "React · Three.js",
     ["222222222", "253423222", "222222222", "3.......3", "3.444...3", "3.444.4.3", "3.....4.3", "3.......3", "333333333"]),
]
STACK = [("c", "C"), ("cplusplus", "C++"), ("lua", "Lua"), ("python", "Python"), ("javascript", "JavaScript"),
         ("openjdk", "Java"), ("react", "React"), ("threedotjs", "Three.js"), ("blender", "Blender"),
         ("unrealengine", "Unreal"), ("valve", "Source"), ("archlinux", "Arch"), ("hyprland", "Hyprland")]
# Dépôts du journal : (dépôt, texte)
LOG = [("Hypotew/MacTahoe-Spotlight", "MacTahoe-Spotlight: app launcher for GNOME"),
       ("Hypotew/vKeep", "vKeep: catching intruders at the console"),
       ("Hypotew/Polyglint", "Polyglint: one style, three languages"),
       ("Xouh-Team/RadioVision-3D", "RadioVision 3D: making radiotherapy easy to follow"),
       ("Hypotew/Hypotew.github.io", "Portfolio: macOS in the browser")]


def mix(a, b, t):
    pair = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(*pair))


def hue(t, level=3):
    """Couleur du dégradé à la position t (0 à 1), pour un niveau de 1 (sombre) à 5 (clair)."""
    c = mix(GRADIENT[0], GRADIENT[1], t * 2) if t < .5 else mix(GRADIENT[1], GRADIENT[2], t * 2 - 1)
    target, amount = {1: (BG, .68), 2: (BG, .36), 3: (BG, 0), 4: ("#ffffff", .22), 5: ("#ffffff", .74)}[level]
    return mix(c, target, amount)


def cells(points, step, size, width=None):
    """Un seul tracé pour une liste de carrés arrondis (x, y)."""
    r = round(size * .2, 1)
    h, v = round((width or size) - 2 * r, 1), round(size - 2 * r, 1)
    a = f"a{r:g} {r:g} 0 0 1 "
    return "".join(f"M{x + r:g} {y:g}h{h:g}{a}{r:g} {r:g}v{v:g}{a}-{r:g} {r:g}h-{h:g}{a}-{r:g}-{r:g}v-{v:g}{a}{r:g}-{r:g}z" for x, y in points)


def loop(name, hidden, seconds=16):
    """Animation .name : les carrés arrivent, restent, repartent, puis recommencent."""
    return (f"@keyframes {name}{{0%{{opacity:0;{hidden}}}7%,90%{{opacity:1;transform:none}}96%,100%{{opacity:0;{hidden}}}}}"
            f".{name}{{animation:{name} {seconds}s cubic-bezier(.16,1,.3,1) infinite backwards}}")


def font(weight):
    data = base64.b64encode((ROOT / f"scripts/fonts/jetbrains-mono-{weight}.woff2").read_bytes()).decode()
    return f"@font-face{{font-family:JB;font-weight:{weight};src:url(data:font/woff2;base64,{data})}}"


def title(name, cmd, x=40, y=54):
    """En-tête commun : un carré, un nom, une commande."""
    return (f'<path fill="{ACCENT}" d="{cells([(x, y - 17)], 1, 18)}"/>'
            f'<text x="{x + 32}" y="{y}" font-size="27" font-weight="700">{name}'
            f'<tspan class="m" dx="16" font-size="21" font-weight="400">{cmd}</tspan></text>')


def svg(name, w, h, label, css, body, span=None):
    """span : abscisses de début et de fin du dégradé."""
    defs = ""
    if span:
        for n in range(1, 6):
            stops = "".join(f'<stop offset="{t}" stop-color="{hue(t, n)}"/>' for t in (0, .5, 1))
            defs += f'<linearGradient id="s{n}" gradientUnits="userSpaceOnUse" x1="{span[0]}" x2="{span[1]}">{stops}</linearGradient>'
        defs = f"<defs>{defs}</defs>\n"
    doc = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(label)}">
<style>
{font(400)}{font(700)}
text{{font-family:{MONO};fill:{TEXT};white-space:pre}}
.m{{fill:{MUTED}}}
@keyframes in{{from{{opacity:0}}}}
{css}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
{defs}<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="16" fill="{BG}" stroke="{BORDER}" stroke-width="2"/>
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
           loop("f", "transform:translate(var(--x),var(--y))")]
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
    css += [loop("d", "transform:translateY(-70px)"),
            "@keyframes wave{5%{fill:#fff}12%{fill:var(--c)}}.w{fill:var(--c);animation:wave 6s infinite backwards}"]
    cx, p = 0, 16.4
    for ch in "HYPOTEX":
        for col in range(5):
            pts = [(478 + cx * p, 112 + r * p) for r in range(7) if FONT[ch][r][col] == "1"]
            body.append(f'<g class="d" style="animation-delay:{.7 + cx * .025:.2f}s">'
                        f'<path class="w" style="--c:{hue(cx / 40)};animation-delay:{2.6 + cx * .04:.2f}s" d="{cells(pts, p, 14)}"/></g>')
            cx += 1
        cx += 1
    css += [".t1,.t2{animation:in .6s 2s backwards}.t2{animation-delay:2.3s}"]
    body.append('<text class="t1" x="478" y="282" font-size="30" font-weight="700">Software student at Epitech</text>'
                '<text class="t2 m" x="478" y="322" font-size="24">C, Lua, 3D and game dev</text>')
    svg("hero", 1200, 440, "Hypotex, software student at Epitech", "\n".join(css), "\n".join(body), (80, 400))


def get(url):
    headers = {"User-Agent": "profile-generator"}
    if url.startswith("https://api.github.com") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30).read().decode()


def api(path):
    return json.loads(get("https://api.github.com" + path))


def fetch():
    """Lit toutes les données avant d'écrire : une erreur réseau laisse les images intactes."""
    page, days = get(f"https://github.com/users/{USER}/contributions"), {}
    for tag in re.findall(r"<td[^>]*data-date[^>]*>", page):
        days[dt.date.fromisoformat(re.search(r'data-date="([^"]+)"', tag)[1])] = int(re.search(r'data-level="(\d)"', tag)[1])
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    if len(days) < 300 or not total:
        raise SystemExit("Calendrier GitHub illisible : images existantes conservées.")
    user = api(f"/users/{USER}")
    repos = [r for r in api(f"/users/{USER}/repos?per_page=100") if not r["fork"]]
    # Ce dépôt est exclu : le générateur fausserait la part de Python.
    names = ({r["full_name"] for r in repos} | {n for n, _ in LOG}) - {f"{USER}/{USER}"}
    langs = {}
    for n in sorted(names):
        for lang, size in api(f"/repos/{n}/languages").items():
            langs[lang] = langs.get(lang, 0) + size
    log = []
    for n, text in LOG:
        c = api(f"/repos/{n}/commits?per_page=1")[0]
        log.append((c["commit"]["committer"]["date"][:10], c["sha"][:7], text))
    count = lambda q: api(f"/search/{q}&per_page=1")["total_count"]
    stats = [("commits", count(f"commits?q=author:{USER}")), ("PRs", count(f"issues?q=author:{USER}+type:pr")),
             ("issues", count(f"issues?q=author:{USER}+type:issue")), ("repos", user["public_repos"])]
    return {"days": days, "total": int(total[1].replace(",", "")), "langs": langs,
            "log": sorted(log, reverse=True), "stats": stats, "since": user["created_at"][:4]}


def about(d):
    rows = [(sha, text, f"{MONTHS[int(date[5:7]) - 1]} {date[:4]}") for date, sha, text in d["log"]]
    rows.append(("-------", "init: joined GitHub", d["since"]))
    css = ("@keyframes grow{from{transform:scaleY(0)}}.l{transform-origin:0 104px;animation:grow 1.6s .3s ease-out backwards}"
           ".r{animation:in .5s backwards}@keyframes head{50%{opacity:.25}}.h{animation:head 1.8s 2.5s infinite}"
           "@keyframes v{5%{fill:#fff}14%{fill:var(--c)}}.v{fill:var(--c);animation:v 4s infinite backwards}")
    end = 104 + (len(rows) - 1) * 48
    body = [title("about", "git log --graph"), f'<path class="l" d="M49 104V{end}" stroke="url(#log)" stroke-width="4"/>',
            f'<defs><linearGradient id="log" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="104" y2="{end}">' +
            "".join(f'<stop offset="{t}" stop-color="{hue(t, 2)}"/>' for t in (0, .5, 1)) + "</linearGradient></defs>"]
    for i, (sha, text, when) in enumerate(rows):
        y = 104 + i * 48
        dot = (f'<rect x="40" y="{y - 9}" width="18" height="18" fill="{BG}"/><rect class="h" x="41.500" y="{y - 7.5}" width="15" height="15" fill="#fff" stroke="{hue(0)}" stroke-width="3"/>'
               if i == 0 else f'<path class="v" style="--c:{hue(i / (len(rows) - 1))};animation-delay:{2 + i * .25:.2f}s" d="{cells([(40, y - 9)], 1, 18)}"/>')
        ref = f'<tspan font-weight="700" style="fill:{hue(0, 4)}">(HEAD -&gt; main) </tspan>' if i == 0 else ""
        body.append(f'<g class="r" style="animation-delay:{.4 + i * .22:.2f}s">{dot}<text x="84" y="{y + 7}" font-size="21"><tspan class="m">{sha}  </tspan>{ref}'
                    f'<tspan font-weight="700">{html.escape(text)}</tspan></text><text class="m" x="1160" y="{y + 7}" font-size="19" text-anchor="end">{when}</text></g>')
    svg("about", 1200, end + 44, "About: latest work by Hypotex", css, "\n".join(body))


def stats(d):
    css = (loop("b", "transform:translateY(-50px)") +
           "@keyframes pop{from{opacity:0;transform:translateY(12px)}}.q{animation:pop .5s backwards}")
    body = [title("stats", "log scale")]
    for i, (name, n) in enumerate(d["stats"]):
        x, h = 40 + i * 142, max(1, round(math.log2(n + 1) * 1.6))
        for k in range(h):
            shade = SHADES[4] if k == h - 1 else SHADES[1 + (k * 3) // h]
            body.append(f'<path class="b" style="animation-delay:{.2 + i * .12 + k * .06:.2f}s" fill="{shade}" d="{cells([(x + c * 19, 292 - k * 14) for c in range(5)], 1, 12, 17)}"/>')
        body.append(f'<g class="q" style="animation-delay:{.5 + i * .12 + h * .06:.2f}s"><text x="{x + 46}" y="{282 - (h - 1) * 14}" font-size="25" font-weight="700" text-anchor="middle">{n}</text></g>'
                    f'<text class="m" x="{x + 46}" y="336" font-size="20" text-anchor="middle">{name}</text>')
    # Langages : 100 carrés, 1 carré = 1 %
    body.append(title("languages", "1 square = 1%", 640))
    top = sorted(d["langs"].items(), key=lambda kv: -kv[1])
    whole = sum(v for _, v in top)
    parts = [(k, 100 * v / whole) for k, v in top[:5]]
    if len(top) > 5:
        parts.append(("Other", 100 - sum(p for _, p in parts)))
    exact = [math.floor(p) for _, p in parts]
    for i in sorted(range(len(parts)), key=lambda i: exact[i] - parts[i][1])[:100 - sum(exact)]:
        exact[i] += 1
    colors, n = LANG_COLORS, 0
    for i, ((name, _), pct) in enumerate(zip(parts, exact)):
        rows = {}
        for c in range(n, n + pct):
            rows.setdefault(c // 10, []).append((640 + c % 10 * 24, 82 + c // 10 * 24))
        n += pct
        for row, pts in rows.items():
            body.append(f'<path class="b" style="animation-delay:{.3 + (9 - row) * .1:.1f}s" fill="{colors[i]}" d="{cells(pts, 1, 21)}"/>')
        y = 101 + i * 41
        body.append(f'<g class="q" style="animation-delay:{.8 + i * .12:.2f}s"><path fill="{colors[i]}" d="{cells([(918, y - 15)], 1, 16)}"/><text x="946" y="{y}" font-size="21" font-weight="700">{html.escape(name)}</text>'
                    f'<text class="m" x="1160" y="{y}" font-size="21" text-anchor="end">{pct}%</text></g>')
    svg("stats", 1200, 366, "Stats and languages", css, "\n".join(body), (40, 560))


def streaks(days):
    order, best, run = sorted(days), [], []
    for day in order:
        run = run + [day] if days[day] else []
        if run and len(run) >= len(best):
            best = run
    now, back = 0, order[:-1] if not days[order[-1]] else order
    for day in reversed(back):
        if not days[day]:
            break
        now += 1
    return now, best


def year(d):
    days, total = d["days"], d["total"]
    now, best = streaks(days)
    first = min(days)
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)
    p, x0, y0 = 16.6, 84, 112
    cols, labels = {}, ""
    for day, level in sorted(days.items()):
        n = (day - first).days
        cols.setdefault(n // 7, []).append((n % 7, level, day in best))
        if day.day <= 7 and n % 7 == 0 and n // 7 < 51:
            labels += f'<text class="m" x="{x0 + n // 7 * p:g}" y="{y0 - 12}" font-size="16">{MONTHS[day.month - 1]}</text>'
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        labels += f'<text class="m" x="40" y="{y0 + r * p + 13:g}" font-size="16">{name}</text>'
    css = [loop("c", "transform:scale(0)"), ".c{transform-box:fill-box;transform-origin:center}",
           "@keyframes scan{0%,9%,100%{opacity:1}4%{opacity:.35}}.s{animation:scan 6s infinite backwards}",
           ".n{animation:in .6s 1.4s backwards}"]
    body = [title("contributions", "a year in squares"), labels]
    # La grille vide reste complète ; les cases s'allument par-dessus, sans se déplacer.
    grid = [(x0 + c * p, y0 + r * p) for c, items in sorted(cols.items()) for r, _, _ in items]
    body.append(f'<path fill="{EMPTY}" d="{cells(grid, p, 14)}"/>')
    for c, items in sorted(cols.items()):
        lit = ""
        for r, level, record in items:
            if level:
                x, y = x0 + c * p, y0 + r * p
                ring = f'<path fill="#fff" d="{cells([(x - 2, y - 2)], p, 18)}"/>' if record else ""
                lit += (f'<g class="c" style="animation-delay:{.3 + c * .03 + r * .05:.2f}s">{ring}'
                        f'<path fill="{SHADES[level]}" d="{cells([(x, y)], p, 14)}"/></g>')
        if lit:
            body.append(f'<g class="s" style="animation-delay:{3 + c * .05:.2f}s">{lit}</g>')
    fmt = lambda day: f"{MONTHS[day.month - 1]} {day.day}"
    plural = lambda n: f"{n} day{'' if n == 1 else 's'}"
    span = ""
    if best:
        a, b = best[0], best[-1]
        span = f": {fmt(a)} - {b.day}" if a.month == b.month else f": {fmt(a)} - {fmt(b)}"
    side = [(str(total), "in the last year", ACCENT), (plural(now), "current streak", TEXT),
            (plural(len(best)), "longest" + span, TEXT)]
    for i, (big, small, color) in enumerate(side):
        body.append(f'<g class="n"><text x="988" y="{62 + i * 68}" font-size="27" font-weight="700" style="fill:{color}">{big}</text>'
                    f'<text class="m" x="988" y="{85 + i * 68}" font-size="16">{small}</text></g>')
    svg("year", 1200, 256, f"{total} contributions in the last year", "\n".join(css), "\n".join(body), (84, 960))


def projects():
    svg("projects", 1200, 88, "Projects", "", title("projects", "gh repo list"))
    for k, (slug, name, desc, tech, icon) in enumerate(PROJECTS):
        css = (loop("b", "transform:translate(var(--x),var(--y))", 14 + k) + ".t{animation:in .6s .9s backwards}"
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
        body.append(f'<g class="t"><text x="186" y="64" font-size="28" font-weight="700" style="fill:{ACCENT}">{name}</text>'
                    f'{lines}<text class="m" x="186" y="168" font-size="18">{tech}</text></g>')
        svg(slug, 590, 208, f"{name}: {' '.join(desc)}", css, "\n".join(body), (32, 158))


def stack():
    icons = json.loads((ROOT / "scripts/icons.json").read_text())
    css = ("@keyframes up{from{opacity:0;transform:translateY(24px)}}.u{animation:up .5s cubic-bezier(.16,1,.3,1) backwards}"
           "@keyframes lit{5%{fill:#fff}10%{fill:var(--c)}}.i{fill:var(--c);animation:lit 7s infinite backwards}")
    body = [title("stack", f"ls ~/stack | wc -l  {len(STACK)}")]
    for i, (icon, name) in enumerate(STACK):
        row, col = divmod(i, 7)
        x, y = 40 + col * 161 + (80 if row else 0), 84 + row * 132
        body.append(f'<g class="u" style="animation-delay:{.2 + i * .07:.2f}s"><rect x="{x}" y="{y}" width="154" height="120" rx="8" fill="{EMPTY}"/>'
                    f'<path class="i" style="--c:{hue((x - 40) / 966, 4)};animation-delay:{2 + i * .15:.2f}s" transform="translate({x + 55} {y + 20}) scale(1.833)" d="{icons[icon]}"/>'
                    f'<text x="{x + 77}" y="{y + 98}" font-size="19" font-weight="700" text-anchor="middle">{name}</text></g>')
    svg("stack", 1200, 368, "Stack: " + ", ".join(n for _, n in STACK), css, "\n".join(body))


def push(d):
    css = (".a{animation:in .3s .3s backwards}.o{animation:in .3s .9s backwards}.e{animation:in .4s 3.1s backwards}"
           "@keyframes sq{0%{opacity:.12}3%,90%{opacity:1}96%,100%{opacity:.12}}.x{animation:sq 9s infinite backwards}")
    body = [f'<text class="a" x="40" y="58" font-size="27" font-weight="700"><tspan style="fill:{ACCENT}">$</tspan> git push origin main</text>'
            f'<text class="o m" x="40" y="96" font-size="21">Writing objects: 100% ({d["total"]}/{d["total"]}), done.</text>']
    for i in range(44):
        shade = hue(i / 43)
        body.append(f'<path class="x" style="animation-delay:{1 + i * .045:.2f}s" fill="{shade}" d="{cells([(40 + i * 19, 122)], 1, 16)}"/>')
    body.append(f'<text class="e" x="1160" y="137" font-size="20" text-anchor="end" style="fill:{hue(1, 4)}">See you around!</text>')
    svg("push", 1200, 172, "git push origin main", css, "\n".join(body))


if __name__ == "__main__":
    data = fetch()
    OUT.mkdir(exist_ok=True)
    hero()
    about(data)
    projects()
    stack()
    stats(data)
    year(data)
    push(data)
