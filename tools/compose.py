#!/usr/bin/env python3
"""Builds the wallpapers of the desktop's themes into backgrounds/.

Four are photographs from Wikimedia Commons and two, for Tokyo, are drawn here. All six carry the
Orbylis Desktop wordmark in the bottom right corner, over a blurred shadow tuned to each picture.

    tools/compose.py SOURCES

SOURCES is a folder for the photographs. Any that is missing is downloaded into it, and every one
is checked against the checksum below before use. Needs python3-pillow and pycairo.
"""
import hashlib
import io
import math
import re
import sys
import urllib.request
from pathlib import Path

import cairo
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
# The name in Outfit, outlined (gen-assets.py)
NAME_PATH = (
    "M194.09 86.77Q188.68 86.77 184.03 84.81Q179.39 82.85 175.9 79.38Q172.41 75.9 170.45 71.27Q168.5 66.6"
    "4 168.5 61.33Q168.5 55.99 170.44 51.4Q172.39 46.82 175.84 43.34Q179.3 39.87 183.92 37.94Q188.54 36.0"
    "2 193.95 36.02Q199.36 36.02 203.98 37.94Q208.59 39.87 212.08 43.34Q215.56 46.82 217.5 51.44Q219.44 5"
    "6.06 219.44 61.39Q219.44 66.72 217.5 71.34Q215.56 75.95 212.1 79.41Q208.65 82.87 204.04 84.82Q199.43"
    " 86.77 194.09 86.77ZM193.95 77.91Q198.66 77.91 202.18 75.81Q205.71 73.72 207.69 69.98Q209.68 66.24 2"
    "09.68 61.33Q209.68 57.67 208.54 54.66Q207.41 51.65 205.31 49.44Q203.21 47.24 200.34 46.06Q197.47 44."
    "87 193.95 44.87Q189.29 44.87 185.77 46.94Q182.24 49 180.25 52.71Q178.27 56.41 178.27 61.33Q178.27 65"
    " 179.41 68.07Q180.54 71.14 182.62 73.32Q184.69 75.5 187.59 76.71Q190.48 77.91 193.95 77.91ZM226.03 8"
    "6V52.19H235.23V86ZM235.23 67.33 231.64 64.91Q232.31 58.73 235.32 55.11Q238.33 51.49 243.96 51.49Q246"
    ".45 51.49 248.4 52.31Q250.35 53.13 251.93 54.92L246.22 61.53Q245.41 60.66 244.34 60.25Q243.26 59.84 "
    "241.84 59.84Q238.91 59.84 237.07 61.67Q235.23 63.5 235.23 67.33ZM275.2 86.7Q271.54 86.7 268.6 85.17Q"
    "265.66 83.64 263.9 80.99Q262.14 78.33 262 75.01V63Q262.14 59.68 263.93 57.07Q265.71 54.46 268.65 52."
    "98Q271.6 51.49 275.2 51.49Q279.89 51.49 283.6 53.82Q287.31 56.14 289.44 60.13Q291.58 64.11 291.58 69"
    ".15Q291.58 74.13 289.44 78.11Q287.31 82.08 283.6 84.39Q279.89 86.7 275.2 86.7ZM256.4 86V35.39H265.61"
    "V60.5L264.05 68.67L265.52 76.92V86ZM273.62 78.23Q276.14 78.23 278.07 77.07Q280 75.9 281.1 73.84Q282."
    "2 71.77 282.2 69.09Q282.2 66.42 281.1 64.35Q280 62.29 278.06 61.12Q276.13 59.96 273.61 59.96Q271.09 "
    "59.96 269.14 61.12Q267.19 62.29 266.12 64.34Q265.05 66.4 265.05 69.09Q265.05 71.79 266.13 73.85Q267."
    "2 75.92 269.15 77.08Q271.11 78.23 273.62 78.23ZM308.22 86.26 294.06 52.19H304.06L313.4 78.21H310.06L"
    "319.79 52.19H329.82L314.73 86.26ZM298.84 100.17 309.17 78.41 314.73 86.26 308.61 100.17ZM334.38 86V3"
    "5.39H343.59V86ZM351.71 86V52.19H360.92V86ZM356.31 46.76Q354.09 46.76 352.62 45.25Q351.15 43.74 351.1"
    "5 41.51Q351.15 39.29 352.62 37.78Q354.09 36.26 356.31 36.26Q358.61 36.26 360.04 37.78Q361.48 39.29 3"
    "61.48 41.51Q361.48 43.74 360.04 45.25Q358.61 46.76 356.31 46.76ZM380.71 86.79Q377.8 86.79 375.06 86."
    "03Q372.31 85.27 369.99 83.87Q367.67 82.48 365.99 80.54L371.47 75.01Q373.2 76.95 375.49 77.96Q377.79 "
    "78.97 380.59 78.97Q382.83 78.97 383.99 78.31Q385.15 77.65 385.15 76.41Q385.15 75.01 383.92 74.26Q382"
    ".69 73.5 380.74 72.95Q378.8 72.4 376.65 71.76Q374.5 71.12 372.54 70.02Q370.59 68.92 369.37 66.99Q368"
    ".14 65.05 368.14 61.99Q368.14 58.75 369.74 56.38Q371.33 54.01 374.25 52.69Q377.17 51.37 381.18 51.37"
    "Q385.36 51.37 388.77 52.83Q392.17 54.29 394.38 57.21L388.88 62.74Q387.34 60.89 385.4 60.04Q383.46 59"
    ".19 381.27 59.19Q379.2 59.19 378.13 59.81Q377.05 60.43 377.05 61.57Q377.05 62.81 378.28 63.51Q379.5 "
    "64.21 381.44 64.74Q383.39 65.26 385.53 65.94Q387.67 66.61 389.62 67.79Q391.56 68.97 392.78 70.93Q394"
    ".01 72.89 394.01 76.03Q394.01 80.98 390.42 83.88Q386.83 86.79 380.71 86.79Z"
)
DESKTOP_PATH = (
    "M173.41 127V124.69H177.46Q179.04 124.69 180.24 124.01Q181.44 123.33 182.11 122.1Q182.78 120.88 182.7"
    "8 119.28Q182.78 117.69 182.1 116.48Q181.42 115.27 180.22 114.59Q179.02 113.91 177.46 113.91H173.41V1"
    "11.6H177.52Q179.2 111.6 180.63 112.18Q182.06 112.77 183.12 113.81Q184.19 114.86 184.78 116.25Q185.38"
    " 117.65 185.38 119.3Q185.38 120.93 184.78 122.34Q184.19 123.74 183.13 124.79Q182.08 125.83 180.65 12"
    "6.42Q179.22 127 177.57 127ZM171.67 127V111.6H174.2V127ZM192.95 127V111.6H195.48V127ZM194.69 127V124."
    "69H203.31V127ZM194.69 120.25V118.02H202.57V120.25ZM194.69 113.91V111.6H203.2V113.91ZM215.22 127.22Q2"
    "13.4 127.22 212.12 126.56Q210.84 125.9 209.83 124.62L211.55 122.91Q212.19 123.83 213.07 124.35Q213.9"
    "5 124.87 215.31 124.87Q216.59 124.87 217.34 124.34Q218.1 123.81 218.1 122.89Q218.1 122.12 217.71 121"
    ".63Q217.31 121.15 216.66 120.83Q216.01 120.51 215.23 120.26Q214.45 120 213.67 119.69Q212.89 119.37 2"
    "12.24 118.88Q211.59 118.4 211.2 117.63Q210.8 116.86 210.8 115.67Q210.8 114.31 211.47 113.35Q212.14 1"
    "12.39 213.29 111.89Q214.43 111.38 215.84 111.38Q217.36 111.38 218.56 111.97Q219.75 112.57 220.5 113."
    "49L218.79 115.21Q218.13 114.46 217.41 114.1Q216.7 113.73 215.77 113.73Q214.63 113.73 213.98 114.2Q21"
    "3.33 114.66 213.33 115.49Q213.33 116.2 213.73 116.63Q214.12 117.06 214.77 117.35Q215.42 117.65 216.2"
    " 117.91Q216.98 118.18 217.76 118.51Q218.54 118.84 219.19 119.35Q219.84 119.87 220.24 120.69Q220.63 1"
    "21.5 220.63 122.73Q220.63 124.8 219.17 126.01Q217.71 127.22 215.22 127.22ZM237.47 127 230.34 118.97 "
    "237.32 111.6H240.55L232.85 119.61V118.22L240.77 127ZM228.16 127V111.6H230.69V127ZM251.82 127V112.04H"
    "254.35V127ZM246.8 113.91V111.6H259.37V113.91ZM273.65 127.22Q272 127.22 270.57 126.6Q269.14 125.99 26"
    "8.06 124.9Q266.98 123.81 266.38 122.37Q265.77 120.93 265.77 119.28Q265.77 117.63 266.38 116.2Q266.98"
    " 114.77 268.05 113.68Q269.12 112.59 270.54 111.98Q271.96 111.38 273.61 111.38Q275.26 111.38 276.68 1"
    "11.98Q278.09 112.59 279.17 113.68Q280.25 114.77 280.86 116.21Q281.46 117.65 281.46 119.3Q281.46 120."
    "95 280.86 122.39Q280.25 123.83 279.18 124.91Q278.12 125.99 276.7 126.6Q275.28 127.22 273.65 127.22ZM"
    "273.61 124.8Q275.17 124.8 276.35 124.1Q277.52 123.39 278.19 122.15Q278.86 120.91 278.86 119.28Q278.8"
    "6 118.07 278.48 117.07Q278.09 116.07 277.39 115.33Q276.69 114.59 275.73 114.2Q274.77 113.8 273.61 11"
    "3.8Q272.07 113.8 270.89 114.49Q269.71 115.19 269.04 116.42Q268.37 117.65 268.37 119.28Q268.37 120.49"
    " 268.75 121.51Q269.14 122.53 269.83 123.26Q270.53 123.99 271.49 124.39Q272.46 124.8 273.61 124.8ZM29"
    "0.77 121.19V118.99H294.62Q295.4 118.99 296.01 118.68Q296.62 118.36 296.98 117.78Q297.33 117.2 297.33"
    " 116.4Q297.33 115.59 296.98 115.01Q296.62 114.43 296.01 114.11Q295.4 113.8 294.62 113.8H290.77V111.6"
    "H294.75Q296.21 111.6 297.36 112.19Q298.52 112.79 299.19 113.86Q299.86 114.94 299.86 116.39Q299.86 11"
    "7.85 299.19 118.93Q298.52 120 297.36 120.6Q296.21 121.19 294.75 121.19ZM289.03 127V111.6H291.56V127Z"
)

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


def outline(ctx, data, color):
    """Fills an SVG path made of absolute M, L, H, V, Q and Z commands."""
    ctx.new_path()
    for command, arguments in re.findall(r"([MLHVQZ])([^MLHVQZ]*)", data):
        v = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", arguments)]
        if command == "Z":
            ctx.close_path()
            continue
        # One command may carry several sets of numbers; more after a move are lines
        step = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4}[command]
        for i in range(0, len(v), step):
            if command == "M" and i == 0:
                ctx.move_to(*v[:2])
            elif command in "ML":
                ctx.line_to(*v[i:i + 2])
            elif command == "H":
                ctx.line_to(v[i], ctx.get_current_point()[1])
            elif command == "V":
                ctx.line_to(ctx.get_current_point()[0], v[i])
            else:
                x0, y0 = ctx.get_current_point()
                cx, cy, x, y = v[i:i + 4]
                ctx.curve_to(x0 + 2 / 3 * (cx - x0), y0 + 2 / 3 * (cy - y0),
                             x + 2 / 3 * (cx - x), y + 2 / 3 * (cy - y), x, y)
    ctx.set_source_rgba(*rgb(color))
    ctx.fill()


def to_image(surface):
    return Image.frombuffer("RGBa", (surface.get_width(), surface.get_height()), bytes(surface.get_data()),
                            "raw", "BGRa", surface.get_stride(), 1).convert("RGBA")


def wordmark():
    """The lockup on a clear layer the size of the wallpaper: the mark, "Orbylis" top right, "DESKTOP" under it."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, WIDTH, HEIGHT)
    ctx = cairo.Context(surface)
    ctx.scale(S, S)
    # The lockup is drawn in a 160 high box, its mark of radius 60 centred on (80, 80). A 16:10 screen zooms the
    # picture and loses 80 units at each side, so it ends well inside that, and it sits clear of the dock, which
    # covers the bottom 70 units or so
    ctx.translate(1300, 718)
    ctx.scale(0.7, 0.7)
    ctx.save()
    ctx.translate(80, 80)
    ctx.scale(60 / 220, 60 / 220)
    mark(ctx)
    ctx.restore()
    outline(ctx, NAME_PATH, "#F5F5F7")
    outline(ctx, DESKTOP_PATH, "#9AA0AA")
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
