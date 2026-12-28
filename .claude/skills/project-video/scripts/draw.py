"""Pictures made with Pillow: title cards (one layer per part, so parts can appear one by one) and scene frames."""
import subprocess
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageOps


@lru_cache(None)
def font(name, size, bold=False):
    if name.lower().endswith((".ttf", ".otf")):
        return ImageFont.truetype(name, size)
    try:
        f = subprocess.run(["fc-match", "-f", "%{file}", f"{name}:style={'Bold' if bold else 'Regular'}"], capture_output=True, text=True).stdout
        return ImageFont.truetype(f, size)
    except OSError:  # no fontconfig (macOS, Windows): set style.font to a font file
        return ImageFont.load_default(size)


def wrap(text, f, width):
    rows, cur = [], ""
    for w in text.split():
        if cur and f.getlength(f"{cur} {w}") > width:
            rows.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return rows + [cur]


def block(d, x, y, text, f, fill, width, gap=1.3):
    for r in wrap(text, f, width):
        d.text((x, y), r, font=f, fill=fill)
        y += int(f.size * gap)
    return y


def card(cfg, s, out):
    """Returns [(png, line, order)]: layer 0 is the background, the others appear at their line."""
    W, H, st, name = cfg["W"], cfg["H"], cfg["style"], cfg["style"]["font"]
    u = min(W, H) / 1080
    left, width = int(W * .07), int(W * .86)
    n, layers = len(s["lines"]), []

    def save(img, line, order=0):
        p = out / f'{s["id"]}-{len(layers)}.png'
        img.save(p)
        layers.append((p, min(line, n - 1), order))

    bg = Image.new("RGB", (W, H), st["dark"])
    if s.get("image"):
        photo = ImageOps.fit(ImageOps.exif_transpose(Image.open(cfg["root"] / s["image"])).convert("RGB"), (W, H))
        bg = Image.blend(bg, photo, .28)
    d = ImageDraw.Draw(bg)
    d.rectangle((0, 0, int(W * .012), H), fill=st["accent"])
    save(bg, 0)

    pts = [p if isinstance(p, dict) else {"title": p} for p in s.get("points", [])]
    tf = font(name, int((76 if pts else 104) * u), True)
    sf, bf, cf = font(name, int(40 * u)), font(name, int(38 * u), True), font(name, int(31 * u))
    pad, gap = int(34 * u), int(28 * u)
    cols = 1 if W < H else min(len(pts), 3 if len(pts) != 4 else 2) or 1
    cw = (width - gap * (cols - 1)) // cols

    def tall(p):
        h = len(wrap(p["title"], bf, cw - 2 * pad)) * int(bf.size * 1.3)
        return h + (len(wrap(p["text"], cf, cw - 2 * pad)) * int(cf.size * 1.35) + int(10 * u) if p.get("text") else 0) + 2 * pad

    ch = max(map(tall, pts), default=0)
    rows = -(-len(pts) // cols)
    th = len(wrap(s["title"], tf, width)) * int(tf.size * 1.15)
    sh = len(wrap(s["subtitle"], sf, width)) * int(sf.size * 1.35) + int(24 * u) if s.get("subtitle") else 0
    total = th + sh + (rows * (ch + gap) + int(24 * u) if pts else 0)
    y = int((H * .9 - total) / 2)
    if y < 20:
        from common import Problem
        raise Problem(f'card "{s["id"]}" has too much text for {cfg["format"]}: use fewer or shorter points')

    def layer():
        i = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        return i, ImageDraw.Draw(i)

    i, d = layer()
    y = block(d, left, y, s["title"], tf, st["text"], width, 1.15)
    save(i, 0)
    if s.get("subtitle"):
        i, d = layer()
        y = block(d, left, y + int(24 * u), s["subtitle"], sf, st["accent"], width, 1.35)
        save(i, 0 if n == 1 or pts else 1, 1)
    y += int(24 * u)
    used = {}
    for k, p in enumerate(pts):
        i, d = layer()
        x0, y0 = left + (k % cols) * (cw + gap), y + (k // cols) * (ch + gap)
        d.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), int(20 * u), fill=st["bg"], outline=st["accent"], width=max(1, int(2 * u)))
        yy = block(d, x0 + pad, y0 + pad, p["title"], bf, st["text"], cw - 2 * pad)
        if p.get("text"):
            block(d, x0 + pad, yy + int(10 * u), p["text"], cf, st["muted"], cw - 2 * pad, 1.35)
        line = min(p.get("line", k + 1 if n > 1 else 0), n - 1)
        used[line] = used.get(line, 0) + 1
        save(i, line, used[line])
    return layers


def frame(cfg, s, out, narrow):
    """Background of a recorded scene. A narrow (phone) recording in a wide video sits right, with text on the left."""
    W, H, st, name = cfg["W"], cfg["H"], cfg["style"], cfg["style"]["font"]
    img = Image.new("RGB", (W, H), st["bg"])
    d = ImageDraw.Draw(img)
    x, y, w, h = cfg["box"]
    u = min(W, H) / 1080
    label = s.get("label", "")
    if narrow:
        f, yy = font(name, int(72 * u), True), int(H * .26)
        d.rectangle((x, yy - int(34 * u), x + int(90 * u), yy - int(26 * u)), fill=st["accent"])
        yy = block(d, x, yy, label or s["id"], f, st["text"], int(W * .5), 1.15) + int(30 * u)
        for p in s.get("points", []):
            r = int(8 * u)
            d.ellipse((x, yy + int(20 * u), x + 2 * r, yy + int(20 * u) + 2 * r), fill=st["accent"])
            yy = block(d, x + int(40 * u), yy, p if isinstance(p, str) else p["title"], font(name, int(38 * u)), st["muted"], int(W * .46)) + int(16 * u)
    elif label:
        f = font(name, int((28 if W > H else 44) * u), True)
        ty = (y - int(f.size * 1.2)) // 2 if W >= H else y - int(f.size * 2)
        d.rectangle((x, ty + int(f.size * .15), x + int(8 * u), ty + int(f.size * 1.15)), fill=st["accent"])
        d.text((x + int(24 * u), ty), label, font=f, fill=st["text"])
    p = out / f'{s["id"]}-frame.png'
    img.save(p)
    return p
