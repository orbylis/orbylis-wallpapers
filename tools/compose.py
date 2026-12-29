#!/usr/bin/env python3
"""Builds the wallpapers of the desktop's themes into backgrounds/.

Four are photographs from Wikimedia Commons and two, for Tokyo, are drawn here. All six carry the
Orbylis Desktop wordmark in the bottom right corner, over a blurred shadow tuned to each picture.

    tools/compose.py SOURCES

SOURCES is a folder for the photographs. Any that is missing is downloaded into it, and every one
is checked against the checksum below before use. Needs python3-pillow, pycairo, PangoCairo and Inter.
"""
import hashlib
import io
import math
import sys
import urllib.request
from pathlib import Path

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402
from PIL import Image, ImageChops, ImageCms, ImageFilter  # noqa: E402

WIDTH, HEIGHT = 3840, 2160
# Everything below is laid out on a 1600 x 900 canvas
S = WIDTH / 1600

COMMONS = "https://upload.wikimedia.org/wikipedia/commons/"

# Shadow: (wide blur, its strength, strength of the tight halo, opacity). Busier and brighter
# pictures need more of it.
PHOTOS = {
    "orbylis-watson-day.jpg": {
        "file": "cotswolds.jpg",
        "url": COMMONS + "1/14/Morning%2C_Cotswolds%2C_Gloucestershire_-_Flickr_-_Kumweni.jpg",
        "sha256": "df70389b686240d49a8f9798d83df82876bda1f014db4d63f0622458c0e98ad6",
        "artist": "Kumweni",
        "shadow": (24, 1.5, 1.3, 0.75),
    },
    "orbylis-watson-night.jpg": {
        "file": "burrator.jpg",
        "url": COMMONS + "0/09/Stars_over_Burrator_%2828323217854%29.jpg",
        "sha256": "0deac1665dae0fe6c8c5d0017d3d3b0d3afeba614e862fdbfc577dacfbbc9385",
        "artist": "Stephen Steven Hodge",
        "shadow": (18, 0.8, 0.6, 0.45),
    },
    "orbylis-stained-glass-day.jpg": {
        "file": "laurel-creek.jpg",
        "url": COMMONS + "3/3f/Laurel_Creek%2C_October_20%2C_2020_--_Warren_Bielenberg%281%29_%2850516795882%29.jpg",
        "sha256": "5c9b117bdf6480184582a5ae5823e5b4f63534fea497bba95de490069f8e212a",
        "artist": "NPS / Warren Bielenberg",
        "shadow": (28, 2.2, 1.8, 0.85),
    },
    "orbylis-stained-glass-night.jpg": {
        "file": "blue-ridge.jpg",
        "url": COMMONS + "6/68/Sunrise_from_the_Blue_Ridge_%2824184576076%29.jpg",
        "sha256": "db245e1ed5b8b27d9f8816c3f1aed5ff1e84c8c624b66fb7b08bc699d35a3c72",
        "artist": "NPS / N. Lewis",
        "shadow": (20, 1.0, 0.8, 0.55),
        # Darkened for the night. Each channel is scaled, so the sun stays warm rather than turning grey.
        "darken": (0.8, 0.65, 0.71),
    },
}


def rgb(color, alpha=1.0):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (alpha,)


# --- The wordmark -------------------------------------------------------------------------------
# The mark's geometry and colours are those of packages/specs/orbylis-release/gen-assets.py

R0, R1, SWEEP, N = 112, 220, 150, 30
RAMPS = [("#DCC8FC", "#8B5CF6", "#4F46E5"), ("#7BA3F8", "#3B6FE8", "#2B2FB5"), ("#A99BFA", "#6D5BF0", "#3F37C0")]
GRADIENT = (-203.5, -117.5, 47.5, 82.3)
SEAM = "#090D16"


def point(r, a):
    a = math.radians(a)
    return r * math.cos(a), r * math.sin(a)


def spiral(phase):
    return [point(R0 + (R1 - R0) * i / N, phase + SWEEP * i / N) for i in range(N + 1)]


def arm(ctx):
    ctx.new_path()
    for p in spiral(0):
        ctx.line_to(*p)
    ctx.arc(0, 0, R1, math.radians(SWEEP), math.radians(120 + SWEEP))
    for p in spiral(120)[::-1]:
        ctx.line_to(*p)
    ctx.arc_negative(0, 0, R0, math.radians(120), 0)
    ctx.close_path()


def ring(ctx):
    ctx.new_path()
    ctx.arc(0, 0, 222, 0, 2 * math.pi)
    ctx.new_sub_path()
    ctx.arc(0, 0, R0, 0, 2 * math.pi)


def mark(ctx):
    """The full colour mark, centred on the origin with radius 220."""
    ctx.save()
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.save()
    ctx.translate(0, 12)
    ring(ctx)
    ctx.set_source_rgba(0, 0, 0, 0.3)
    ctx.fill()
    ctx.restore()

    ring(ctx)
    ctx.clip()
    for k, ramp in enumerate(RAMPS):
        ctx.save()
        ctx.rotate(math.radians(120 * k))
        gradient = cairo.LinearGradient(*GRADIENT)
        for offset, color in zip((0, 0.5, 1), ramp):
            gradient.add_color_stop_rgba(offset, *rgb(color))
        arm(ctx)
        ctx.set_source(gradient)
        ctx.fill()
        ctx.restore()

    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for width, alpha in ((14, 0.16), (4, 0.85)):
        for k in range(3):
            ctx.save()
            ctx.rotate(math.radians(120 * k))
            ctx.new_path()
            for p in spiral(0):
                ctx.line_to(*p)
            ctx.set_line_width(width)
            ctx.set_source_rgba(*rgb(SEAM, alpha))
            ctx.stroke()
            ctx.restore()
    ctx.restore()

    rim = cairo.LinearGradient(0, -220, 0, 220)
    rim.add_color_stop_rgba(0, 1, 1, 1, 0.45)
    rim.add_color_stop_rgba(1, 1, 1, 1, 0.05)
    ctx.new_path()
    ctx.arc(0, 0, 219, 0, 2 * math.pi)
    ctx.set_source(rim)
    ctx.set_line_width(2)
    ctx.stroke()


def word(ctx, x, baseline, text, weight, color, spacing=0.0):
    """Draws a word of the wordmark and returns where it ends."""
    layout = PangoCairo.create_layout(ctx)
    font = Pango.FontDescription()
    font.set_family("Inter")
    font.set_weight(weight)
    font.set_absolute_size(42 * Pango.SCALE)
    layout.set_font_description(font)
    attributes = Pango.AttrList()
    attributes.insert(Pango.attr_letter_spacing_new(int(spacing * Pango.SCALE)))
    layout.set_attributes(attributes)
    layout.set_text(text, -1)

    ctx.move_to(x, baseline - layout.get_baseline() / Pango.SCALE)
    ctx.set_source_rgba(*rgb(color))
    PangoCairo.show_layout(ctx, layout)
    return x + layout.get_size()[0] / Pango.SCALE


def to_image(surface):
    return Image.frombuffer("RGBa", (surface.get_width(), surface.get_height()), bytes(surface.get_data()),
                            "raw", "BGRa", surface.get_stride(), 1).convert("RGBA")


def wordmark():
    """The mark and "orbylis desktop" on one line, on a clear layer the size of the wallpaper."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, WIDTH, HEIGHT)
    ctx = cairo.Context(surface)
    options = cairo.FontOptions()
    options.set_hint_style(cairo.HINT_STYLE_NONE)
    options.set_hint_metrics(cairo.HINT_METRICS_OFF)
    ctx.set_font_options(options)
    ctx.scale(S, S)
    # A 16:10 screen zooms the picture and loses 80 units at each side, so it ends well inside that.
    # It sits clear of the dock, which covers the bottom 70 units or so
    ctx.save()
    ctx.translate(1145, 774)
    ctx.scale(0.165, 0.165)
    mark(ctx)
    ctx.restore()
    end = word(ctx, 1195, 788, "orbylis", Pango.Weight.BOLD, "#F5F5F7", spacing=-0.8)
    word(ctx, end + 11, 788, "desktop", Pango.Weight.LIGHT, "#9AA0AA")
    return to_image(surface)


def over_shadow(picture, layer, shadow):
    """Lays the wordmark on the picture, over a blurred shadow of its own shape."""
    wide, wide_strength, halo_strength, opacity = shadow
    shape = layer.getchannel("A")
    box = shape.getbbox()
    margin = int(wide * S * 4)
    box = (max(box[0] - margin, 0), max(box[1] - margin, 0),
           min(box[2] + margin, WIDTH), min(box[3] + margin, HEIGHT))
    shape = shape.crop(box)

    def blur(image, sigma, strength=1.0):
        return image.filter(ImageFilter.GaussianBlur(sigma * S)).point(lambda v: min(255, int(v * strength)))

    dilated = shape.filter(ImageFilter.MaxFilter(int(4 * S) * 2 + 1))
    # The three blurs laid over one another
    alpha = ImageChops.screen(ImageChops.screen(blur(shape, wide, wide_strength), blur(shape, 10)),
                              blur(dilated, 6, halo_strength))
    alpha = alpha.point(lambda v: int(v * opacity))

    result = picture.convert("RGBA")
    dark = Image.new("RGBA", alpha.size, (0, 0, 0, 0))
    dark.putalpha(alpha)
    result.alpha_composite(dark, box[:2])
    result.alpha_composite(layer)
    return result.convert("RGB")


# --- The photographs ----------------------------------------------------------------------------

def fetch(sources, photo):
    path = sources / photo["file"]
    if not path.exists():
        request = urllib.request.Request(photo["url"], headers={"User-Agent": "wallpaper-compose/1.0"})
        with urllib.request.urlopen(request) as response:
            path.write_bytes(response.read())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != photo["sha256"]:
        sys.exit(f"{path}: checksum {digest} is not the expected {photo['sha256']}")
    return path


def prepare(path, darken):
    picture = Image.open(path)
    profile = picture.info.get("icc_profile")
    picture = picture.convert("RGB")
    if profile:
        picture = ImageCms.profileToProfile(picture, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                                            ImageCms.createProfile("sRGB"), outputMode="RGB")
    # Zoom to cover 16:9, cropping evenly
    scale = max(WIDTH / picture.width, HEIGHT / picture.height)
    picture = picture.resize((math.ceil(picture.width * scale), math.ceil(picture.height * scale)),
                             Image.Resampling.LANCZOS)
    left, top = (picture.width - WIDTH) // 2, (picture.height - HEIGHT) // 2
    picture = picture.crop((left, top, left + WIDTH, top + HEIGHT))
    if darken:
        picture = ImageChops.multiply(picture, Image.new("RGB", picture.size, tuple(int(v * 255) for v in darken)))
    return picture


# --- Tokyo --------------------------------------------------------------------------------------

TOKYO = {
    "night": {
        "sky": ("#111022", "#232149"), "cloud": ("#f4a6e8", "#b574cf"), "mountain": "#2c2a5e",
        "far": "#3a3468", "mid": "#231f45", "near": "#141229", "edge": "#6d63a8",
        "lit": ("#ffd98a", "#f4a6e8", "#9fb4ff", "#ffd98a"), "moon": ("#f3e2a9", "#4a55c8"),
        "tower": "#f7768e", "stars": True,
    },
    "day": {
        "sky": ("#b7c4ee", "#ebe4ec"), "cloud": ("#ffffff", "#e6bfd8"), "mountain": "#a9b3de",
        "far": "#bcc2e4", "mid": "#939dcc", "near": "#6d77a8", "edge": "#e1e2e7",
        "lit": ("#ffffff", "#d0d5e3", "#c4e0f0", "#ffffff"), "moon": ("#f9b48a", "#f27d94"),
        "tower": "#c64343", "stars": False,
    },
}


class Random:
    """The generator the design was drawn with, so the city stays the approved one."""

    def __init__(self, seed):
        self.seed = seed

    def __call__(self, a, b):
        self.seed = (self.seed * 16807) % 2147483647
        return a + (self.seed % 1000) / 1000 * (b - a)


def tokyo(style):
    p = TOKYO[style]
    r = Random(7)
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, WIDTH, HEIGHT)
    ctx = cairo.Context(surface)
    ctx.scale(S, S)

    def fill(color, alpha=1.0):
        ctx.set_source_rgba(*rgb(color, alpha))
        ctx.fill()

    def rect(x, y, w, h, color, alpha=1.0):
        ctx.rectangle(x, y, w, h)
        fill(color, alpha)

    def circle(x, y, radius, color):
        ctx.new_sub_path()
        ctx.arc(x, y, radius, 0, 2 * math.pi)
        fill(color)

    sky = cairo.LinearGradient(0, 0, 0, 900)
    sky.add_color_stop_rgba(0, *rgb(p["sky"][0]))
    sky.add_color_stop_rgba(0.65, *rgb(p["sky"][1]))
    ctx.rectangle(0, 0, 1600, 900)
    ctx.set_source(sky)
    ctx.fill()

    if p["stars"]:
        for _ in range(90):
            x, y = r(0, 1600), r(0, 420)
            rect(x, y, 3, 3, "#c0caf5", r(0.2, 0.8))

    # The moon, or the sun, in two tones
    ctx.save()
    ctx.arc(1330, 140, 62, 0, 2 * math.pi)
    ctx.clip()
    rect(1260, 70, 140, 140, p["moon"][0])
    circle(1372, 170, 66, p["moon"][1])
    ctx.restore()

    def cloud(x, y, w):
        lights, shades = [], []
        for i in range(14):
            t = i / 13
            h = math.sin(t * math.pi)
            cx, radius = x + t * w, 18 + h * r(30, 62)
            lights.append((cx, y - h * r(10, 45), radius))
            shades.append((cx + 10, y + 8, radius * 0.62))
        ctx.save()
        ctx.rectangle(x - 90, 0, w + 180, y + 22)
        ctx.clip()
        for c in lights:
            circle(*c, p["cloud"][0])
        for c in shades:
            circle(*c, p["cloud"][1])
        ctx.restore()

    for x, y, w in ((20, 455, 300), (380, 490, 220), (880, 440, 330), (1340, 480, 280)):
        cloud(x, y, w)

    ctx.move_to(0, 590)
    for point_ in ((150, 520), (260, 560), (430, 480), (540, 545), (690, 510), (820, 565), (1010, 500),
                   (1130, 550), (1290, 505), (1420, 555), (1600, 520), (1600, 900), (0, 900)):
        ctx.line_to(*point_)
    ctx.close_path()
    fill(p["mountain"])

    x = 0.0
    while x < 1600:
        h = r(30, 120)
        rect(x, 700 - h, r(14, 30), h + 200, p["far"])
        if r(0, 1) > 0.6:
            rect(x + 5, 706 - h, 4, 4, p["lit"][1], 0.8)
        x += r(14, 26)

    # The lattice tower
    for path in (((1030, 780), (1062, 500), (1070, 420), (1078, 500), (1110, 780)), ((1042, 680), (1098, 680)),
                 ((1052, 590), (1088, 590)), ((1042, 680), (1088, 590)), ((1098, 680), (1052, 590))):
        ctx.new_path()
        for point_ in path:
            ctx.line_to(*point_)
        ctx.set_line_width(5)
        ctx.set_source_rgba(*rgb(p["tower"]))
        ctx.stroke()

    x = 0.0
    while x < 1600:
        h, w = r(60, 170), r(28, 56)
        rect(x, 790 - h, w, h + 110, p["mid"])
        j = 800 - h
        while j < 790:
            i = x + 6
            while i < x + w - 6:
                if r(0, 1) > 0.72:
                    rect(i, j, 4, 6, p["lit"][int(i) % 4], 0.85)
                i += 12
            j += 16
        x += r(30, 52)

    towers = ((60, 520, 74), (215, 600, 110), (410, 455, 66), (545, 640, 90), (690, 395, 96), (830, 560, 70),
              (1210, 480, 82), (1330, 610, 96), (1490, 640, 80))
    for x, y, w in towers:
        rect(x, y, w, 900 - y, p["near"])
        rect(x, y, 5, 900 - y, p["edge"], 0.7)
        rect(x + w / 3, y - 14, w / 3, 14, p["near"])
        rect(x + w / 2, y - 44, 3, 30, p["near"])
        color = p["lit"][x % 4]
        j = y + 16
        while j < 870:
            i = x + 13
            while i < x + w - 10:
                if r(0, 1) > 0.45:
                    rect(i, j, 6, 8, color, r(0.5, 1))
                i += 13
            j += 17

    x = 0.0
    while x < 1600:
        y, w = r(815, 860), r(36, 70)
        rect(x, y, w, 90, p["near"])
        x += r(34, 70)

    haze = cairo.LinearGradient(0, 740, 0, 900)
    haze.add_color_stop_rgba(0, *rgb(p["near"], 0))
    haze.add_color_stop_rgba(1, *rgb(p["near"]))
    ctx.rectangle(0, 740, 1600, 160)
    ctx.set_source(haze)
    ctx.fill()
    # A quiet patch of skyline for the wordmark
    rect(1100, 744, 500, 156, p["near"], 0.82)

    return to_image(surface).convert("RGB")


TOKYO_SHADOW = {"day": (24, 1.7, 1.4, 0.72), "night": (18, 0.8, 0.6, 0.45)}


def save(picture, path, artist):
    exif = Image.Exif()
    exif[315] = artist
    picture.save(path, quality=90, exif=exif, optimize=True, progressive=True)
    print(path.name, path.stat().st_size)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sources = Path(sys.argv[1])
    sources.mkdir(parents=True, exist_ok=True)
    backgrounds = Path(__file__).resolve().parent.parent / "backgrounds"
    layer = wordmark()

    for name, photo in PHOTOS.items():
        picture = prepare(fetch(sources, photo), photo.get("darken"))
        save(over_shadow(picture, layer, photo["shadow"]), backgrounds / name, photo["artist"])

    for style, shadow in TOKYO_SHADOW.items():
        save(over_shadow(tokyo(style), layer, shadow), backgrounds / f"orbylis-tokyo-{style}.jpg", "Orbylis Desktop")


if __name__ == "__main__":
    main()
