"""Generate packaging/app.ico (teal tile + clipboard-check), Mocha Soft accent."""

from pathlib import Path

from PIL import Image, ImageDraw

ACCENT = (105, 186, 195, 255)  # --accent #69bac3
INK = (2, 36, 43, 255)  # --accent-foreground #02242b


def tile(size: int) -> Image.Image:
    s = 4  # supersample
    n = size * s
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, n - 1, n - 1], radius=int(n * 0.22), fill=ACCENT)
    w = max(2, int(n * 0.07))
    # clipboard body
    x0, y0, x1, y1 = n * 0.27, n * 0.22, n * 0.73, n * 0.8
    d.rounded_rectangle([x0, y0, x1, y1], radius=int(n * 0.07), outline=INK, width=w)
    # clip
    d.rounded_rectangle(
        [n * 0.39, n * 0.15, n * 0.61, n * 0.29],
        radius=int(n * 0.03),
        fill=ACCENT,
        outline=INK,
        width=w,
    )
    # check mark
    d.line(
        [(n * 0.37, n * 0.53), (n * 0.47, n * 0.63), (n * 0.64, n * 0.44)],
        fill=INK,
        width=w,
        joint="curve",
    )
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    out = Path(__file__).with_name("app.ico")
    big = tile(256)
    big.save(
        out,
        sizes=[
            (16, 16),
            (24, 24),
            (32, 32),
            (48, 48),
            (64, 64),
            (128, 128),
            (256, 256),
        ],
    )
    tile(256).save(out.with_suffix(".png"))
    print(out)
