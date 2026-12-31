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
BG, BORDER, EMPTY, TEXT, MUTED = "#0a0911", "#1f1a33", "#1a1629", "#f4f1fb", "#9c95b3"
LANG_COLORS = ["#4a7be6", "#e0606c", "#9168e4", "#ddd3f8", "#6f6390", "#3b3352"]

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

# (image, nom, dépôt, description, langage, icône) ; les chiffres sont des niveaux de luminosité.
PROJECTS = [
    ("vkeep", "vKeep", "Hypotew/vKeep", ["Linux console lock that takes photos", "of intruders and alerts you on Discord."], "C++",
     ["..44444..", ".44...44.", ".4.....4.", "333333333", "333353333", "333353333", "333355533", "333333333", "222222222"]),
    ("radiovision", "RadioVision 3D", "Xouh-Team/RadioVision-3D", ["Tumor progression in 3D, made clear", "for radiotherapy patients."], "JavaScript",
     ["...333...", ".3344433.", ".3455443.", "334554433", "334444333", "233443332", ".2333332.", ".2223222.", "...222..."]),
    ("polyglint", "Polyglint", "Hypotew/Polyglint", ["One code style enforcer for Python,", "JavaScript and Lua."], "Python",
     [".........", "........5", ".......55", "......44.", "4....44..", "44..33...", ".4433....", "..33.....", "........."]),
    ("portfolio", "Portfolio", "Hypotew/Hypotew.github.io", ["My website, designed as a macOS", "desktop with 3D rendering."], "JavaScript",
     ["222222222", "253423222", "222222222", "3.......3", "3.444...3", "3.444.4.3", "3.....4.3", "3.......3", "333333333"]),
]
STACK = [("c", "C"), ("cplusplus", "C++"), ("lua", "Lua"), ("python", "Python"), ("javascript", "JavaScript"),
         ("openjdk", "Java"), ("react", "React"), ("threedotjs", "Three.js"), ("blender", "Blender"),
         ("unrealengine", "Unreal"), ("valve", "Source"), ("archlinux", "Arch"), ("hyprland", "Hyprland")]
LOG = [("Hypotew/MacTahoe-Spotlight", "MacTahoe-Spotlight: app launcher for GNOME"),
       ("Hypotew/vKeep", "vKeep: catching intruders at the console"),
       ("Hypotew/Polyglint", "Polyglint: one style, three languages"),
       ("Xouh-Team/RadioVision-3D", "RadioVision 3D: making radiotherapy easy to follow"),
       ("Hypotew/Hypotew.github.io", "Portfolio: macOS in the browser")]
BUTTONS = [("link-portfolio", "Portfolio", 3), ("link-radiovision", "RadioVision", 1)]


# ---------------------------------------------------------------- dessin

def mix(a, b, t):
    pair = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(*pair))


def hue(t, level=3):
    """Couleur du dégradé à la position t (0 à 1), pour un niveau de 1 (sombre) à 5 (clair)."""
    c = mix(GRADIENT[0], GRADIENT[1], t * 2) if t < .5 else mix(GRADIENT[1], GRADIENT[2], t * 2 - 1)
    target, amount = {1: (BG, .68), 2: (BG, .36), 3: (BG, 0), 4: ("#ffffff", .22), 5: ("#ffffff", .74)}[level]
    return mix(c, target, amount)


def cells(points, size, width=None):
    """Un seul tracé pour une liste de carrés arrondis (x, y)."""
    r = round(size * .2, 1)
    h, v = round((width or size) - 2 * r, 1), round(size - 2 * r, 1)
    a = f"a{r:g} {r:g} 0 0 1 "
    return "".join(f"M{x + r:g} {y:g}h{h:g}{a}{r:g} {r:g}v{v:g}{a}-{r:g} {r:g}h-{h:g}{a}-{r:g}-{r:g}v-{v:g}{a}{r:g}-{r:g}z" for x, y in points)


def square(x, y, size, fill, width=None):
    return f'<path fill="{fill}" d="{cells([(round(x, 1), round(y, 1))], size, width)}"/>'


def text(x, y, size, content, fill=None, bold=False, anchor=None, raw=False):
    attrs = (f' style="fill:{fill}"' if fill else "") + (' font-weight="700"' if bold else "") + (f' text-anchor="{anchor}"' if anchor else "")
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}"{attrs}>{content if raw else html.escape(content)}</text>'


# ------------------------------------------------------------ animation
# Chaque élément suit le même cycle : il entre, reste, sort, puis recommence.
# Le retard de chacun crée la vague à l'entrée comme à la sortie.

def motion(period):
    def frames(name, hidden, enter, over=None, leave=None):
        p = lambda t: f"{100 * t / period:.2f}%"
        mid = f"{p(enter * .6)}{{opacity:1;transform:{over}}}" if over else ""
        return (f"@keyframes {name}{{0%{{opacity:0;transform:{hidden}}}{mid}{p(enter)},{p(period - 1.5)}{{opacity:1;transform:none}}"
                f"{p(period - 1.15)},100%{{opacity:0;transform:{leave or hidden}}}}}.{name}{{animation-name:{name}}}")
    return (f".a{{animation:{period}s ease-out infinite backwards;transform-box:fill-box;transform-origin:center}}"
            + frames("sq", "scale(.1)", .45, "scale(1.28)") + frames("up", "translateY(9px)", .45)
            + frames("flip", "scaleX(0)", .5) + frames("fall", "translateY(-58px)", .4, leave="none") + frames("fade", "none", .5))


def a(kind, delay, content):
    return f'<g class="a {kind}" style="animation-delay:{delay:.2f}s">{content}</g>'


def title(name, cmd="", x=40, y=50, delay=.1):
    out = a("sq", delay, square(x, y - 16, 17, ACCENT)) + a("up", delay + .12, text(x + 30, y, 25, name, bold=True))
    return out + (a("up", delay + .3, text(x + 30 + len(name) * 15 + 19, y, 20, cmd, MUTED)) if cmd else "")


def font(weight):
    data = base64.b64encode((ROOT / f"scripts/fonts/jetbrains-mono-{weight}.woff2").read_bytes()).decode()
    return f"@font-face{{font-family:JB;font-weight:{weight};src:url(data:font/woff2;base64,{data})}}"


def svg(name, w, h, label, period, body, css=""):
    (OUT / f"{name}.svg").write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(label)}">
<style>
{font(400)}{font(700)}
text{{font-family:{MONO};fill:{TEXT};white-space:pre}}
{motion(period)}
{css}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}.noise{{display:none}}}}
</style>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="18" fill="{BG}" stroke="{BORDER}" stroke-width="2"/>
{chr(10).join(body)}
</svg>
''', encoding="utf-8")


# -------------------------------------------------------------- données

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
    stars = {r["full_name"]: r["stargazers_count"] for r in repos}
    # Ce dépôt est exclu : le générateur fausserait la part de Python.
    names = (set(stars) | {n for n, _ in LOG}) - {f"{USER}/{USER}"}
    langs = {}
    for n in sorted(names):
        for lang, size in api(f"/repos/{n}/languages").items():
            langs[lang] = langs.get(lang, 0) + size
    log = []
    for n, label in LOG:
        c = api(f"/repos/{n}/commits?per_page=1")[0]
        log.append((c["commit"]["committer"]["date"][:10], c["sha"][:7], label))
    count = lambda q: api(f"/search/{q}&per_page=1")["total_count"]
    stats = [("commits", count(f"commits?q=author:{USER}")), ("PRs", count(f"issues?q=author:{USER}+type:pr")),
             ("issues", count(f"issues?q=author:{USER}+type:issue")), ("stars", sum(stars.values())), ("repos", user["public_repos"])]
    return {"days": days, "total": int(total[1].replace(",", "")), "langs": langs, "stars": stars,
            "log": sorted(log, reverse=True), "stats": stats, "since": user["created_at"][:4]}


# ------------------------------------------------------------- panneaux

def hero():
    rnd, period = random.Random(7), 15
    pct = lambda t: f"{100 * t / period:.2f}%"
    # Portrait : les carrés scintillent sur place, dans un ordre aléatoire.
    groups, step = {}, 6.3
    for y, row in enumerate((ROOT / "scripts/avatar.txt").read_text().split()):
        for x, c in enumerate(row):
            if c != "0":
                groups.setdefault(rnd.randrange(26), {}).setdefault(int(c), []).append((round(36 + x * step, 1), round(28 + y * step, 1)))
    defs = ""
    for n in range(1, 6):
        stops = "".join(f'<stop offset="{t}" stop-color="{hue(t, n)}"/>' for t in (0, .5, 1))
        defs += f'<linearGradient id="s{n}" gradientUnits="userSpaceOnUse" x1="70" x2="350">{stops}</linearGradient>'
    body = [f"<defs>{defs}</defs>"]
    for g, levels in sorted(groups.items()):
        paths = "".join(f'<path fill="url(#s{l})" d="{cells(p, 5.4)}"/>' for l, p in sorted(levels.items()))
        body.append(a("fade", .15 + g * .06, paths))
    # Nom : du bruit, décodé colonne par colonne.
    css = [f"@keyframes name{{0%{{opacity:0;fill:var(--l)}}{pct(.12)},{pct(.35)}{{opacity:1;fill:var(--l)}}{pct(.8)},{pct(3)}{{fill:var(--c)}}"
           f"{pct(3.2)}{{fill:var(--l)}}{pct(3.6)},{pct(period - 4)}{{opacity:1;fill:var(--c)}}{pct(period - 3.75)},100%{{opacity:0;fill:var(--c)}}}}"
           f".n{{animation:name {period}s linear infinite backwards}}"
           "@keyframes z{0%{opacity:1}35%{opacity:.35}70%{opacity:.8}}.z{animation:z .5s steps(2) infinite}"]
    x0, y0, p, size, columns = 436, 104, 18, 15.6, len("HYPOTEX") * 6 - 1
    for c in range(columns):
        x, at, t = x0 + c * p, 1.75 + c * .045, c / (columns - 1)
        noise = "".join(f'<path class="z" style="animation-delay:-{rnd.uniform(0, .5):.2f}s" fill="{hue(t, rnd.choice([1, 1, 2, 2, 3, 4]))}" d="{cells([(x, y0 + r * p)], size)}"/>'
                        for r in range(7) if rnd.random() < .86)
        css.append(f"@keyframes q{c}{{0%{{opacity:0}}{pct(.15)},{pct(at)}{{opacity:1}}{pct(at + .12)},100%{{opacity:0}}}}.q{c}{{opacity:0;animation:q{c} {period}s linear infinite}}")
        body.append(f'<g class="noise q{c}">{noise}</g>')
        letter = FONT["HYPOTEX"[c // 6]]
        pts = [(x, y0 + r * p) for r in range(7) if c % 6 < 5 and letter[r][c % 6] == "1"]
        if pts:
            body.append(f'<path class="n" fill="{hue(t)}" style="--c:{hue(t)};--l:{hue(t, 5)};animation-delay:{at:.2f}s" d="{cells(pts, size)}"/>')
    body += [a("up", 3.1, text(x0, 274, 24, "Software student at Epitech", bold=True)),
             a("up", 3.4, text(x0, 308, 21, "C, Lua, 3D and game dev", MUTED))]
    svg("hero", 1200, 404, "Hypotex, software student at Epitech", period, body, "\n".join(css))


def about(d):
    rows = [(sha, label, f"{MONTHS[int(date[5:7]) - 1]} {date[:4]}") for date, sha, label in d["log"]]
    rows.append(("-------", "init: joined GitHub", "since " + d["since"]))
    css = (f"@keyframes line{{0%{{transform:scaleY(0)}}3%,{100 * 13.5 / 15:.1f}%{{transform:none}}{100 * 13.8 / 15:.1f}%,100%{{transform:scaleY(0)}}}}"
           ".line{animation:line 15s linear infinite backwards;transform-box:fill-box;transform-origin:top}")
    body = [title("about", "git log --graph")]
    for i, (sha, label, when) in enumerate(rows):
        y, at, color = 118 + i * 51, .55 + i * .38, hue(i / (len(rows) - 1), 4)
        if i < len(rows) - 1:
            body.append(f'<path class="line" style="animation-delay:{at + .1:.2f}s" fill="{color}" d="M46.500 {y + 9}h3v34h-3z"/>')
        dot = (f'<rect x="40.500" y="{y - 7.5}" width="15" height="15" rx="4" fill="{BG}" stroke="{color}" stroke-width="3"/>' if i == 0 else square(39, y - 9, 18, color))
        x = 98 + 8 * 12
        body.append(a("sq", at, dot) + a("up", at + .06, text(98, y + 7, 20, sha, MUTED)))
        if i == 0:
            body.append(a("up", at + .12, text(x, y + 7, 20, "(HEAD -> main)", ACCENT, True)))
            x += 15 * 12
        body.append(a("up", at + .16, text(x, y + 7, 20, label, bold=True)) + a("up", at + .28, text(1160, y + 6, 17, when, MUTED, anchor="end")))
    svg("about", 1200, 422, "About: latest work by Hypotex", 15, body, css)


def stack():
    icons = json.loads((ROOT / "scripts/icons.json").read_text())
    body = [title("stack", f"ls ~/stack | wc -l  {len(STACK)}")]
    for i, (icon, name) in enumerate(STACK):
        row, col = divmod(i, 7)
        x, y = 40 + col * 161, 84 + row * 134
        body.append(a("flip", .6 + i * .11, f'<rect x="{x}" y="{y}" width="150" height="122" rx="12" fill="{EMPTY}" fill-opacity=".75"/>'
                      f'<path fill="{hue(col / 6, 4)}" transform="translate({x + 51} {y + 19}) scale(2)" d="{icons[icon]}"/>'
                      + text(x + 75, y + 100, 18, name, bold=True, anchor="middle")))
    svg("stack", 1200, 376, "Stack: " + ", ".join(n for _, n in STACK), 13, body)


def stats(d):
    body = [title("stats", "log scale")]
    for i, (name, n) in enumerate(d["stats"]):
        x, height, at = 40 + i * 131, max(1, round(math.log2(n + 1) * 1.6)), .6 + i * .28
        for k in range(height):
            level = 4 if k == height - 1 else 2 if k < height * .45 else 3
            body.append(a("fall", at + k * .075, square(x, 300 - k * 14.6, 13, hue(i / 4, level), 82)))
        body.append(a("up", at + height * .075 + .2, text(x + 41, 288 - (height - 1) * 14.6, 24, str(n), bold=True, anchor="middle"))
                    + a("up", .45 + i * .05, text(x + 41, 345, 18, name, MUTED, anchor="middle")))
    body.append(title("languages", x=738))
    top = sorted(d["langs"].items(), key=lambda kv: -kv[1])
    whole = sum(v for _, v in top)
    parts = [(k, 100 * v / whole) for k, v in top[:5]]
    if len(top) > 5:
        parts.append(("Other", 100 - sum(p for _, p in parts)))
    exact = [math.floor(p) for _, p in parts]
    for i in sorted(range(len(parts)), key=lambda i: exact[i] - parts[i][1])[:100 - sum(exact)]:
        exact[i] += 1
    n = 0
    for i, ((name, _), share) in enumerate(zip(parts, exact)):
        for c in range(n, n + share):
            body.append(a("sq", .6 + c * .024, square(738 + c % 10 * 23, 88 + c // 10 * 23, 20.5, LANG_COLORS[i])))
        n += share
        y, at = 106 + i * 39, .8 + i * .3
        body.append(a("sq", at, square(990, y - 13, 15, LANG_COLORS[i])) + a("up", at + .06, text(1014, y, 17, name, bold=True))
                    + a("up", at + .14, text(1164, y, 17, f"{share}%", MUTED, anchor="end")))
    svg("stats", 1200, 375, "Stats and languages", 13, body)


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
    last = max(days)
    first = min(days)
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)
    p, size, x0, y0 = 16, 13.6, 92, 138
    labels, grid, body = "", [], [title("streak", "a year in squares")]
    css = ("@keyframes pulse{0%,30%,48%,100%{transform:none}36%{transform:scale(1.35)}}"
           ".pu{animation:pulse 15.5s ease-in-out infinite backwards;transform-box:fill-box;transform-origin:center}"
           "@keyframes now{50%{opacity:.25}}.now{animation:now 1.6s ease-in-out infinite}")
    lit = []
    for day, level in sorted(days.items()):
        c, r = divmod((day - first).days, 7)
        x, y = round(x0 + c * p, 1), round(y0 + r * p, 1)
        grid.append((x, y))
        if day.day <= 7 and r == 0 and c < 51:
            labels += text(x, y0 - 14, 15, MONTHS[day.month - 1], MUTED)
        if level:
            cell = square(x, y, size, hue(c / 52, min(5, level + 1)))
            if day in best:
                cell = f'<g class="pu" style="animation-delay:{best.index(day) * .09:.2f}s">{square(x - 2, y - 2, size + 4, "#fff")}{cell}</g>'
            lit.append(a("sq", .9 + c * .042 + r * .05, cell))
        if day == last:
            lit.append(a("fade", .7, f'<rect class="now" x="{x - 1}" y="{y - 1}" width="{size + 2:g}" height="{size + 2:g}" rx="4" fill="none" stroke="{hue(1, 4)}" stroke-width="2"/>'))
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        labels += text(40, y0 + r * p + 12, 15, name, MUTED)
    body += [labels + f'<path fill="{EMPTY}" d="{cells(grid, size)}"/>'] + lit
    fmt = lambda day: f"{MONTHS[day.month - 1]} {day.day}"
    plural = lambda n: f"{n} day{'' if n == 1 else 's'}"
    # La série en cours se termine aujourd'hui, ou hier si rien n'a encore été fait aujourd'hui.
    end = last if days[last] else last - dt.timedelta(days=1)
    side = [(str(total), ["in the last year"], ACCENT),
            (plural(now), ["current streak"] + ([f"{fmt(end - dt.timedelta(days=now - 1))} - {fmt(end)}"] if now else []), TEXT),
            (plural(len(best)), ["longest streak"] + ([f"{fmt(best[0])} - {fmt(best[-1])}"] if best else []), TEXT)]
    y = 58
    for i, (big, small, color) in enumerate(side):
        body.append(a("up", 1.8 + i * .5, text(986, y, 25, big, color, True)))
        for k, line in enumerate(small):
            body.append(a("up", 1.95 + i * .5 + k * .12, text(986, y + 22 + k * 19, 15, line, MUTED)))
        y += 58 + 19 * (len(small) - 1) + (4 if i == 0 else 2)
    svg("year", 1200, 274, f"{total} contributions in the last year", 15.5, body, css)


def pixel_icon(icon, x, y, step, delay):
    out = ""
    for r, row in enumerate(icon):
        for c, l in enumerate(row):
            if l != ".":
                out += a("sq", delay + (r + c) * .03, square(x + c * step, y + r * step, step * .86, hue(c / 8, int(l))))
    return out


def projects(d):
    svg("projects", 1200, 86, "Projects", 13, [title("projects", "gh repo list")])
    css = "@keyframes led{0%,100%{opacity:.3}30%{opacity:1}65%{opacity:.45}}.led{animation:led 1.8s ease-in-out infinite backwards}"
    for k, (slug, name, repo, desc, lang, icon) in enumerate(PROJECTS):
        body = [pixel_icon(icon, 34, 32, 4.2, .15), a("up", .3, text(86, 60, 25, name, ACCENT, True)),
                a("up", .42, text(86 + len(name) * 15 + 20, 59, 16, "Public", MUTED))]
        body += [f'<g class="led" style="animation-delay:{-1.8 + i * .22 + k * .1:.2f}s">{square(486 + i * 18, 42, 15, hue(i / 3, 4))}</g>' for i in range(4)]
        body += [a("up", .6 + i * .14, text(34, 112 + i * 30, 18.5, line, "#c9c3da")) for i, line in enumerate(desc)]
        body.append(a("sq", .95, f'<circle cx="42" cy="188" r="8" fill="{hue(k / 3, 4)}"/>') + a("up", 1, text(60, 194, 18, lang, bold=True)))
        if d["stars"].get(repo):
            x = 60 + len(lang) * 10.8 + 26
            star = "".join(f"{'L' if i else 'M'}{x + (7 if i % 2 == 0 else 3) * math.sin(i * math.pi / 5):.1f} {188 - (7 if i % 2 == 0 else 3) * math.cos(i * math.pi / 5):.1f}" for i in range(10))
            body.append(a("up", 1.12, f'<path fill="{TEXT}" d="{star}z"/>' + text(x + 14, 194, 18, str(d["stars"][repo]), bold=True)))
        svg(slug, 590, 224, f"{name}: {' '.join(desc)}", 12.5, body, css)


def buttons():
    for slug, name, index in BUTTONS:
        width = len(name) * 13.2
        x = (300 - width - 42) / 2
        body = [pixel_icon(PROJECTS[index][5], x, 25, 3.5, .1), a("up", .3, text(x + 44, 48, 22, name, bold=True))]
        n = int(width // 11)
        body += [a("sq", .7 + i * .07, square(x + 44 + i * 11, 59, 4.5, hue(i / (n - 1), 4), 8.5)) for i in range(n)]
        svg(slug, 300, 86, name, 10, body)


def push(d):
    body, command = [a("up", .1, text(40, 58, 25, "$", ACCENT, True))], "git push origin main"
    body += [a("up", .35 + i * .055, text(70 + i * 15, 58, 25, ch, bold=True)) for i, ch in enumerate(command) if ch != " "]
    body.append(a("up", 1.6, text(40, 97, 20, f"Writing objects: 100% ({d['total']}/{d['total']}), done.", MUTED)))
    body += [a("sq", 1.85 + i * .05, square(40 + i * 18.8, 122, 16, hue(i / 45))) for i in range(46)]
    body.append(a("up", 4.3, text(924, 136, 18, "Everything up-to-date", hue(1, 4))))
    svg("push", 1200, 186, "git push origin main", 14, body)


if __name__ == "__main__":
    data = fetch()
    OUT.mkdir(exist_ok=True)
    hero()
    about(data)
    stack()
    stats(data)
    year(data)
    projects(data)
    buttons()
    push(data)
