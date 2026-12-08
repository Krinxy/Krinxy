"""Render assets/rabbit-holes.svg: what I build with, over the problem I am digging into.

Left: what I build with, one quiet row per group.
Right: the Millennium Problems with their status, read from data/rabbit_holes.json.
Edit the JSON ("now", "since", each hole's "status": open | in progress | solved), then run
`python scripts/render_rabbit_holes.py` (the nightly workflow does it too).

Images: the zeta plot is a Wikimedia Commons file (Empetrisor, CC BY-SA 4.0), see assets/photos/zeta-strip.jpg.
The tool logos are Simple Icons (CC0), see assets/icons.
"""
import base64
import io
import json
import math
import os
import re

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
PANEL, INK, LINE, TEXT, MUTED, CLAY, SKY, OLIVE = "#2B2A28", "#1F1E1D", "#3F3D3A", "#FAF9F5", "#B0AEA5", "#D97757", "#6A9BCC", "#8FA872"
SERIF = "Georgia, 'Times New Roman', serif"
SANS = "'Segoe UI', system-ui, -apple-system, Arial, sans-serif"
MONO = "'JetBrains Mono', Consolas, monospace"
W, H = 900, 476
ROWS = [  # label, then tools (name, logo, favorite); "@name" is a Simple Icons glyph drawn in cream
    ("Languages", [("Rust", "rust", True), ("C#", "csharp.png", True), ("Python", "@python", True)]),
    ("Vision and ML", [("OpenCV", "@opencv", False), ("PyTorch", "@pytorch", False), ("NumPy", "@numpy", False)]),
    ("Agentic", [("Claude Code", "claude-code", False), ("MCP", "@modelcontextprotocol", False), ("Hugging Face", "@huggingface", False)]),
    ("Where it runs", [("IoT", "@mqtt", False), ("Docker", "docker", False), ("AWS", "aws", False)]),
]


def icon(name, x, y, size, fill):
    """A Simple Icons glyph (assets/icons) as an inline path in one color."""
    m = re.search(r' d="([^"]+)"', open(os.path.join(ROOT, "assets", "icons", f"{name}.svg"), encoding="utf8").read())
    if m is None:
        raise ValueError(f"no path in assets/icons/{name}.svg")
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({size/24:.4f})"><path d="{m.group(1)}" fill="{fill}"/></g>'


def zeta_background():
    """The zeta function as one wide, dim strip behind the whole figure, in a cool teal and violet palette."""
    im = Image.open(os.path.join(ROOT, "assets", "photos", "banner-zeta.jpg")).convert("RGB")
    scale = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * scale) + 1, int(im.height * scale) + 1))
    left, top = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((left, top, left + W, top + H))
    hh, ss, vv = im.convert("HSV").split()
    # cosine keeps the hue mapping continuous where red wraps around, so there are no hard seams
    hh = hh.point([int(127 + 71 * (0.5 - 0.5 * math.cos(2 * math.pi * v / 255))) for v in range(256)])
    ss = ss.point([int(v * 0.8) for v in range(256)])
    im = Image.merge("HSV", (hh, ss, vv)).convert("RGB")
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def sq_kind(text):
    t = text.lower()
    return "sqrt" if "math" in t else "wave" if "signal" in t else "eye"


def sq_glyph(kind, x, y):
    """Small line glyphs: square root for maths, a sine wave for signal processing, a viewfinder eye for predictive CV."""
    if kind == "sqrt":
        return f'<text x="{x}" y="{y+7}" font-family="{SERIF}" font-style="italic" font-size="20" fill="{TEXT}">√x</text>'
    if kind == "wave":
        return (f'<path transform="translate({x} {y})" d="M0 0 C3 -11 6 -11 11 0 S19 11 22 0" fill="none" stroke="{TEXT}" stroke-width="1.5" stroke-linecap="round"/>')
    return (f'<g transform="translate({x} {y-10})" fill="none" stroke="{TEXT}" stroke-width="1.3"><path d="M1 10 C5 3 17 3 21 10 C17 17 5 17 1 10 Z"/>'
            f'<circle cx="11" cy="10" r="3" fill="{TEXT}"/><path d="M0 4V0H4 M18 0H22V4 M22 16V20H18 M4 20H0V16"/></g>')


RECOLOR = {"aws": {"#252F3E": "#FAF9F5"}}  # dark marks become cream
WHITEN = {"csharp"}  # single-color marks with no fill of their own: draw them in cream


def logo(name, x, y, size):
    """A real logo (assets/logos) in black and white (luminance, details stay), borderless; '@name' is a Simple Icons glyph in cream. Dark marks are recolored."""
    if name.endswith(".png"):  # raster logo, already black and white
        data = base64.b64encode(open(os.path.join(ROOT, "assets", "logos", name), "rb").read()).decode()
        return (f'<g filter="url(#lift)"><image href="data:image/png;base64,{data}" x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" '
                f'preserveAspectRatio="xMidYMid meet"/></g>')
    if name.startswith("@"):
        return f'<g filter="url(#lift)">{icon(name[1:], x, y, size, TEXT)}</g>'
    svg_text = open(os.path.join(ROOT, "assets", "logos", f"{name}.svg"), encoding="utf8").read()
    if name in WHITEN:
        svg_text = re.sub(r'fill="#[0-9A-Fa-f]{3,8}"', 'fill="#FAF9F5"', svg_text).replace("<svg", '<svg fill="#FAF9F5"', 1)
    for a, b in RECOLOR.get(name, {}).items():
        svg_text = svg_text.replace(a, b).replace(a.lower(), b)
    data = base64.b64encode(svg_text.encode("utf8")).decode()
    return (f'<g filter="url(#lift)"><image href="data:image/svg+xml;base64,{data}" x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" '
            f'preserveAspectRatio="xMidYMid meet" filter="url(#mono)"/></g>')


def render(cfg):
    now = cfg["now"]
    cur = next((h for h in cfg["holes"] if h["id"] == now), None)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
         f'aria-label="My tools, grouped as languages, vision and ML, agentic tools, IoT, Docker and AWS, over the Riemann zeta function; the Millennium Problems with their status, currently sitting at {cur["name"] if cur else "none"}">',
         f'<defs><radialGradient id="halo"><stop offset="0" stop-color="{CLAY}" stop-opacity="0.22"/><stop offset="1" stop-color="{CLAY}" stop-opacity="0"/></radialGradient></defs>',
         f'<defs><clipPath id="card"><rect width="{W}" height="{H}" rx="8"/></clipPath><linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="{PANEL}" stop-opacity="0.55"/><stop offset="0.55" stop-color="{PANEL}" stop-opacity="0.78"/><stop offset="1" stop-color="{PANEL}" stop-opacity="0.9"/></linearGradient></defs>',
         f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="8" fill="{PANEL}"/>',
         f'<g clip-path="url(#card)"><image href="{zeta_background()}" width="{W}" height="{H}"/><rect width="{W}" height="{H}" fill="url(#fade)"/></g>',
         f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="8" fill="none" stroke="{LINE}"/>']
    # what I build with: real logos, borderless, three per row, favorites larger
    s.append('<defs><filter id="lift" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#000" flood-opacity="0.55"/></filter>'
             '<filter id="mono" color-interpolation-filters="sRGB"><feColorMatrix type="saturate" values="0"/>'
             '<feComponentTransfer><feFuncR type="linear" slope="1.3" intercept="0.3"/><feFuncG type="linear" slope="1.3" intercept="0.3"/><feFuncB type="linear" slope="1.3" intercept="0.3"/></feComponentTransfer></filter></defs>')
    row_cy = [84, 184, 274, 364]  # the first row is taller: bigger logos plus the underline
    for ri, (label, tools) in enumerate(ROWS):
        cy = row_cy[ri]
        if ri:
            s.append(f'<line x1="26" y1="{cy-44}" x2="476" y2="{cy-44}" stroke="{TEXT}" stroke-opacity="0.16"/>')
        s.append(f'<text x="26" y="{cy+5}" font-family="{SERIF}" font-style="italic" font-size="15" fill="{TEXT}">{label}</text>')
        s.append(f'<line x1="148" y1="{cy-26}" x2="148" y2="{cy+30}" stroke="{TEXT}" stroke-opacity="0.2"/>')
        for k, (name, file, fav) in enumerate(tools):
            x = 206 + k * 92
            size = 54 if fav else 44
            ty = cy - 4 - size / 2
            s.append(logo(file, x - size / 2, ty, size))
            s.append(f'<text x="{x}" y="{ty+size+15:.1f}" text-anchor="middle" font-family="{SANS}" font-size="{12.5 if fav else 11.5}" font-weight="{700 if fav else 400}" fill="{TEXT}">{name}</text>')
            if fav:
                s.append(f'<rect x="{x-9}" y="{ty+size+21:.1f}" width="18" height="2.5" rx="1.2" fill="{CLAY}"/>')
    # right side: the problems
    x1 = 510
    s.append(f'<text x="{x1}" y="74" font-family="{SERIF}" font-style="italic" font-size="24" fill="{TEXT}">The Millennium Problems</text>')
    if cur:
        s.append(f'<text x="{x1}" y="96" font-family="{SANS}" font-size="12" fill="{MUTED}">Sitting here right now: <tspan fill="{CLAY}" font-weight="700">{cur["name"]}</tspan>'
                 + (f', since {cfg["since"]}' if cfg.get("since") else "") + "</text>")
    y = 134
    for h in cfg["holes"]:
        is_now = h["id"] == now
        if is_now:
            s.append(f'<rect x="{x1-12}" y="{y-18}" width="{W-x1-6}" height="28" rx="6" fill="{CLAY}" fill-opacity="0.14"/>')
        st = h["status"]
        col = CLAY if st == "in progress" else OLIVE if st == "solved" else MUTED
        cx, cy = x1 + 4, y - 5
        if st == "solved":
            s.append(f'<path d="M{cx-4} {cy} L{cx-1} {cy+4} L{cx+5} {cy-5}" fill="none" stroke="{col}" stroke-width="2"/>')
        elif st == "in progress":
            s.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{col}"/><circle cx="{cx}" cy="{cy}" r="5" fill="none" stroke="{col}" stroke-width="1.4"><animate attributeName="r" values="5;12;5" dur="2.2s" repeatCount="indefinite"/><animate attributeName="opacity" values="0.9;0;0.9" dur="2.2s" repeatCount="indefinite"/></circle>')
        else:
            s.append(f'<circle cx="{cx}" cy="{cy}" r="4.2" fill="none" stroke="{col}" stroke-width="1.4"/>')
        s.append(f'<text x="{x1+20}" y="{y}" font-family="{SERIF}" font-size="15.5" fill="{TEXT if is_now else MUTED}" font-weight="{700 if is_now else 400}">{h["name"]}</text>')
        label = st + (f", {h['note']}" if h.get("note") else "")
        s.append(f'<text x="{W-26}" y="{y}" text-anchor="end" font-family="{SERIF}" font-style="italic" font-size="13" fill="{col}">{label}</text>')
        y += 31
    # side quests: three small ones, each with its own glyph
    yy = y + 20
    s.append(f'<text x="{x1}" y="{yy}" font-family="{SERIF}" font-style="italic" font-size="15" fill="{TEXT}">Side quests</text>'
             f'<line x1="{x1+88}" y1="{yy-4}" x2="{W-26}" y2="{yy-4}" stroke="{TEXT}" stroke-opacity="0.16"/>')
    gy = yy + 34
    gx = x1
    for k, (kind, text) in enumerate(cfg.get("side", [])[:3] and [(sq_kind(t), t) for t in cfg["side"][:3]]):
        s.append(sq_glyph(kind, gx, gy))
        s.append(f'<text x="{gx+28}" y="{gy+4}" font-family="{SANS}" font-size="12" fill="{TEXT}">{text}</text>')
        gx += 28 + len(text) * 6.7 + 18
        if k < 2:
            s.append(f'<line x1="{gx-9:.0f}" y1="{gy-12}" x2="{gx-9:.0f}" y2="{gy+12}" stroke="{TEXT}" stroke-opacity="0.2"/>')
    # footer band: credits set in readable type instead of a cramped mono line
    s.append(f'<line x1="26" y1="{H-34}" x2="{W-26}" y2="{H-34}" stroke="{TEXT}" stroke-opacity="0.16"/>')
    s.append(f'<text x="26" y="{H-14}" font-family="{SANS}" font-size="10.5" fill="{MUTED}">Background: ζ(s) by Empetrisor, CC BY-SA 4.0</text>')
    s.append(f'<text x="{W-26}" y="{H-14}" text-anchor="end" font-family="{SANS}" font-size="10.5" fill="{MUTED}">Logos: Simple Icons (CC0), gilbarbara/logos (CC0), SVGL, Microsoft</text>')
    s.append("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    with open(os.path.join(ROOT, "data", "rabbit_holes.json"), encoding="utf8") as f:
        cfg = json.load(f)
    out = os.path.join(ROOT, "assets", "rabbit-holes.svg")
    with open(out, "w", encoding="utf8") as f:
        f.write(render(cfg))
    print("wrote", os.path.abspath(out))
