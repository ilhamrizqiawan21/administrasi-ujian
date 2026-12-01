"""Generate the Ujian Cerdas logo from one geometry (64-unit grid).

Mark: an exam sheet with a folded teal corner and a bold check that breaks
out of the sheet, on the "Meja Panitia" brown tile. Simple shapes only so it
stays legible at 16 px.

Outputs (run `uv run python packaging/make_icon.py`):
- packaging/app.ico            Windows exe/window icon (16..256 px)
- packaging/app.png            256 px preview
- frontend/src/assets/logo.svg in-app logo (sidebar)
- frontend/public/favicon.svg  browser/dev favicon
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent

TILE = "#5E4433"  # --rail (light) / --primary, Mocha Soft brown
SHEET = "#FDFBFA"  # --primary-foreground
FOLD = "#69BAC3"  # --accent
CHECK = "#2F8F9B"  # deeper teal for contrast on the white sheet
RULE = "#D9CCC1"  # muted text lines on the sheet

# Geometry on a 64 x 64 grid.
TILE_R = 14
SHEET_BOX = (16, 12, 44, 52)
SHEET_R = 3
FOLD_CUT = ((36, 12), (44, 12), (44, 20))
FOLD_TRI = ((36, 12), (36, 20), (44, 20))
RULES = ((22, 24.5, 36, 27.5), (22, 31, 32, 34))
CHECK_PTS = ((24, 41), (31, 48), (48, 31))
CHECK_W = 6
HALO_W = 10


def svg() -> str:
    x0, y0, x1, y1 = SHEET_BOX
    pts = " ".join(f"{x},{y}" for x, y in CHECK_PTS)
    rules = "".join(
        f'<rect x="{a}" y="{b}" width="{c - a}" height="{d - b}" '
        f'rx="{(d - b) / 2}" fill="{RULE}"/>'
        for a, b, c, d in RULES
    )

    def tri(p: tuple[tuple[int, int], ...]) -> str:
        return "M" + " L".join(f"{x} {y}" for x, y in p) + " Z"

    line = (
        f'<polyline points="{pts}" fill="none" stroke-linecap="round" '
        f'stroke-linejoin="round"'
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" '
        'role="img" aria-label="Ujian Cerdas">'
        f'<rect width="64" height="64" rx="{TILE_R}" fill="{TILE}"/>'
        f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" '
        f'rx="{SHEET_R}" fill="{SHEET}"/>'
        f'<path d="{tri(FOLD_CUT)}" fill="{TILE}"/>'
        f'<path d="{tri(FOLD_TRI)}" fill="{FOLD}"/>'
        f"{rules}"
        f'{line} stroke="{SHEET}" stroke-width="{HALO_W}"/>'
        f'{line} stroke="{CHECK}" stroke-width="{CHECK_W}"/>'
        "</svg>\n"
    )


def _stroke(d: ImageDraw.ImageDraw, k: float, color: str, width: float) -> None:
    pts = [(x * k, y * k) for x, y in CHECK_PTS]
    d.line(pts, fill=color, width=round(width * k), joint="curve")
    r = width * k / 2
    for x, y in pts:  # round caps and joins
        d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def tile(size: int) -> Image.Image:
    k = size * 8 / 64  # 8x supersampling
    n = round(64 * k)
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, n - 1, n - 1], radius=round(TILE_R * k), fill=TILE)
    x0, y0, x1, y1 = SHEET_BOX
    d.rounded_rectangle(
        [x0 * k, y0 * k, x1 * k, y1 * k], radius=round(SHEET_R * k), fill=SHEET
    )
    d.polygon([(x * k, y * k) for x, y in FOLD_CUT], fill=TILE)
    d.polygon([(x * k, y * k) for x, y in FOLD_TRI], fill=FOLD)
    for a, b, c, e in RULES:
        d.rounded_rectangle(
            [a * k, b * k, c * k, e * k], radius=round((e - b) * k / 2), fill=RULE
        )
    _stroke(d, k, SHEET, HALO_W)
    _stroke(d, k, CHECK, CHECK_W)
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    pkg = ROOT / "packaging"
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    # Render every size from vector geometry (sharper than one downscale).
    frames = [tile(s) for s in sizes]
    frames[-1].save(
        pkg / "app.ico",
        sizes=[(s, s) for s in sizes],
        append_images=frames[:-1],
    )
    frames[-1].save(pkg / "app.png")
    text = svg()
    for target in (
        ROOT / "frontend" / "src" / "assets" / "logo.svg",
        ROOT / "frontend" / "public" / "favicon.svg",
    ):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print("logo generated:", ", ".join(str(s) for s in sizes), "px + svg")


if __name__ == "__main__":
    main()
