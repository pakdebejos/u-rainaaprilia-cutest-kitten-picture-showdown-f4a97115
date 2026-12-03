#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown — entry program.

Draws one endearing kitten picture, a ginger kitten on a coral rug, reaching for a ball of blue yarn, with a small
signed-distance rasteriser in pure Python (no dependencies), and writes
it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
Deterministic: two runs produce byte-identical PNG files.
"""
import math, os, struct, zlib

W = H = 1024
SCENE = "a"

# ---------- tiny PNG writer ----------
def png_write(path, w, h, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    blob = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(blob)

# ---------- canvas with smooth shapes ----------
class Canvas:
    def __init__(self, w, h, top, bottom):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        for y in range(h):
            t = y / (h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            row = y * w * 3
            for x in range(w):
                i = row + x * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def blend(self, x, y, color, a):
        if 0 <= x < self.w and 0 <= y < self.h and a > 0.0:
            i = (y * self.w + x) * 3
            ia = 1.0 - a
            self.px[i] = int(self.px[i] * ia + color[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * ia + color[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * ia + color[2] * a)

    def _fill(self, bbox, dist, color):
        x0, y0, x1, y1 = bbox
        for y in range(max(0, y0), min(self.h, y1)):
            for x in range(max(0, x0), min(self.w, x1)):
                d = dist(x, y)
                a = 0.5 - d
                if a > 0.0:
                    self.blend(x, y, color, min(1.0, a))

    def circle(self, cx, cy, r, color):
        self._fill((int(cx - r - 2), int(cy - r - 2), int(cx + r + 3), int(cy + r + 3)),
                   lambda x, y: math.hypot(x - cx, y - cy) - r, color)

    def ellipse(self, cx, cy, rx, ry, color):
        m = max(rx, ry)
        self._fill((int(cx - rx - 2), int(cy - ry - 2), int(cx + rx + 3), int(cy + ry + 3)),
                   lambda x, y: (math.hypot((x - cx) / rx, (y - cy) / ry) - 1.0) * m, color)

    def triangle(self, p1, p2, p3, color):
        def sd(x, y):
            def seg(px, py, ax, ay, bx, by):
                vx, vy = px - ax, py - ay
                wx, wy = bx - ax, by - ay
                t = max(0.0, min(1.0, (vx * wx + vy * wy) / (wx * wx + wy * wy)))
                return math.hypot(vx - wx * t, vy - wy * t)
            d = min(seg(x, y, *p1, *p2), seg(x, y, *p2, *p3), seg(x, y, *p3, *p1))
            s = ((p2[0] - p1[0]) * (y - p1[1]) - (p2[1] - p1[1]) * (x - p1[0]))
            s2 = ((p3[0] - p2[0]) * (y - p2[1]) - (p3[1] - p2[1]) * (x - p2[0]))
            s3 = ((p1[0] - p3[0]) * (y - p3[1]) - (p1[1] - p3[1]) * (x - p3[0]))
            inside = (s >= 0 and s2 >= 0 and s3 >= 0) or (s <= 0 and s2 <= 0 and s3 <= 0)
            return -d if inside else d
        xs = [p1[0], p2[0], p3[0]]; ys = [p1[1], p2[1], p3[1]]
        self._fill((int(min(xs) - 2), int(min(ys) - 2), int(max(xs) + 3), int(max(ys) + 3)), sd, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        def sd(x, y):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
            qx, qy = abs(x - cx) - (hx - r), abs(y - cy) - (hy - r)
            return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r
        self._fill((x0 - 2, y0 - 2, x1 + 3, y1 + 3), sd, color)

    def line(self, x1, y1, x2, y2, wdt, color):
        def sd(x, y):
            vx, vy = x - x1, y - y1
            wx, wy = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, (vx * wx + vy * wy) / (wx * wx + wy * wy)))
            return math.hypot(vx - wx * t, vy - wy * t) - wdt / 2
        self._fill((int(min(x1, x2) - wdt), int(min(y1, y2) - wdt),
                    int(max(x1, x2) + wdt + 1), int(max(y1, y2) + wdt + 1)), sd, color)

CREAM = (255, 243, 224); PEACH = (255, 214, 178)
GINGER = (240, 165, 90); GINGER_D = (214, 128, 58); GINGER_L = (250, 196, 130)
WHITE = (255, 251, 245); PINK = (244, 154, 164); PINK_D = (226, 106, 122)
BROWN = (96, 58, 40); EYE = (64, 120, 74); EYE_D = (30, 62, 40)

def draw_kitten(c, cx, cy, s, body=(GINGER), belly=WHITE):
    # tail
    c.ellipse(cx + 300 * s, cy + 210 * s, 120 * s, 44 * s, body)
    c.circle(cx + 408 * s, cy + 196 * s, 40 * s, body)
    # body
    c.ellipse(cx, cy + 190 * s, 235 * s, 185 * s, body)
    c.ellipse(cx, cy + 235 * s, 150 * s, 125 * s, belly)
    # paws
    c.ellipse(cx - 150 * s, cy + 345 * s, 62 * s, 34 * s, body)
    c.ellipse(cx + 150 * s, cy + 345 * s, 62 * s, 34 * s, body)
    # ears
    c.triangle((cx - 205 * s, cy - 120 * s), (cx - 150 * s, cy - 285 * s), (cx - 40 * s, cy - 165 * s), body)
    c.triangle((cx + 205 * s, cy - 120 * s), (cx + 150 * s, cy - 285 * s), (cx + 40 * s, cy - 165 * s), body)
    c.triangle((cx - 168 * s, cy - 148 * s), (cx - 143 * s, cy - 232 * s), (cx - 82 * s, cy - 162 * s), PINK)
    c.triangle((cx + 168 * s, cy - 148 * s), (cx + 143 * s, cy - 232 * s), (cx + 82 * s, cy - 162 * s), PINK)
    # head
    c.circle(cx, cy, 225 * s, body)
    # forehead stripes
    for dx, ln in ((-70, 62), (0, 78), (70, 62)):
        c.line(cx + dx * s, cy - 218 * s, cx + dx * s, cy - 218 * s + ln * s, 17 * s, GINGER_D)
    # muzzle
    c.ellipse(cx, cy + 92 * s, 118 * s, 76 * s, belly)
    # eyes (big, glossy)
    for sgn in (-1, 1):
        ex = cx + sgn * 92 * s
        c.ellipse(ex, cy - 18 * s, 44 * s, 56 * s, EYE)
        c.ellipse(ex, cy - 18 * s, 20 * s, 34 * s, EYE_D)
        c.circle(ex - 13 * s, cy - 44 * s, 13 * s, WHITE)
        c.circle(ex + 12 * s, cy + 2 * s, 7 * s, WHITE)
    # nose + mouth
    c.triangle((cx - 21 * s, cy + 52 * s), (cx + 21 * s, cy + 52 * s), (cx, cy + 76 * s), PINK_D)
    c.line(cx, cy + 76 * s, cx, cy + 92 * s, 6 * s, BROWN)
    c.line(cx, cy + 92 * s, cx - 26 * s, cy + 104 * s, 6 * s, BROWN)
    c.line(cx, cy + 92 * s, cx + 26 * s, cy + 104 * s, 6 * s, BROWN)
    # blush
    for sgn in (-1, 1):
        c.ellipse(cx + sgn * 152 * s, cy + 56 * s, 36 * s, 20 * s, PINK)
    # whiskers
    for sgn in (-1, 1):
        for k, dy in enumerate((-8, 14, 36)):
            c.line(cx + sgn * 120 * s, cy + (58 + dy) * s, cx + sgn * 268 * s, cy + (34 + dy * 2) * s, 5 * s, (226, 200, 178))

def scene_a():
    c = Canvas(W, H, (255, 238, 214), (255, 205, 160))
    c.ellipse(512, 880, 430, 120, (243, 178, 128))          # rug shadow
    c.ellipse(512, 862, 430, 118, (238, 120, 110))          # rug
    c.ellipse(512, 862, 350, 88, (246, 150, 138))
    draw_kitten(c, 512, 430, 1.0)
    # ball of yarn + string
    c.circle(806, 800, 74, (120, 160, 220))
    for a in (0.5, 1.4, 2.3, 3.4, 4.4, 5.4):
        c.line(806 + 58 * math.cos(a), 800 + 58 * math.sin(a),
               806 - 58 * math.cos(a + 0.7), 800 - 58 * math.sin(a + 0.7), 7, (86, 122, 184))
    c.line(745, 845, 640, 880, 8, (86, 122, 184))
    c.line(640, 880, 560, 852, 8, (86, 122, 184))
    # paw reaching for the string
    c.ellipse(648, 800, 52, 30, GINGER)
    # floating hearts
    for hx, hy, hs in ((168, 210, 26), (858, 190, 20), (228, 330, 16)):
        c.circle(hx - hs * 0.45, hy, hs * 0.62, PINK)
        c.circle(hx + hs * 0.45, hy, hs * 0.62, PINK)
        c.triangle((hx - hs, hy + hs * 0.1), (hx + hs, hy + hs * 0.1), (hx, hy + hs * 1.35), PINK)
    return c

def scene_b():
    c = Canvas(W, H, (214, 232, 250), (250, 224, 186))
    c.rrect(112, 92, 912, 700, 26, (146, 118, 92))          # window frame
    c.rrect(140, 120, 884, 672, 18, (186, 220, 248))
    c.circle(700, 260, 92, (255, 226, 130))                 # sun
    c.ellipse(330, 300, 120, 44, WHITE); c.ellipse(420, 286, 100, 38, WHITE)  # cloud
    c.line(512, 120, 512, 672, 16, (146, 118, 92))
    c.line(140, 396, 884, 396, 16, (146, 118, 92))
    c.rrect(80, 668, 944, 724, 12, (170, 138, 104))         # sill
    draw_kitten(c, 512, 470, 0.92)
    # sunbeam sparkles
    for sx, sy, ss in ((196, 540, 12), (836, 520, 10), (770, 130, 9), (250, 150, 8)):
        c.line(sx - ss, sy, sx + ss, sy, 5, (255, 240, 180))
        c.line(sx, sy - ss, sx, sy + ss, 5, (255, 240, 180))
    return c

def scene_c():
    c = Canvas(W, H, (240, 248, 226), (214, 236, 196))
    c.ellipse(512, 884, 440, 116, (188, 216, 164))
    draw_kitten(c, 470, 440, 1.0, body=(168, 172, 182), belly=WHITE)
    # grey kitten stripes darker
    # milk bowl
    c.ellipse(782, 836, 118, 40, (120, 150, 200))
    c.rrect(668, 800, 896, 852, 20, (140, 172, 222))
    c.ellipse(782, 802, 112, 30, WHITE)
    # butterfly
    bx, by = 806, 300
    c.ellipse(bx - 30, by - 18, 30, 20, (250, 170, 90))
    c.ellipse(bx + 30, by - 18, 30, 20, (250, 170, 90))
    c.ellipse(bx - 24, by + 16, 24, 16, (244, 140, 90))
    c.ellipse(bx + 24, by + 16, 24, 16, (244, 140, 90))
    c.ellipse(bx, by, 9, 30, BROWN)
    c.line(bx, by - 26, bx - 16, by - 48, 4, BROWN)
    c.line(bx, by - 26, bx + 16, by - 48, 4, BROWN)
    # flowers
    for fx, fy, col in ((140, 850, PINK), (210, 896, (250, 196, 90)), (880, 910, PINK), (120, 770, (250, 196, 90))):
        for a in range(5):
            c.circle(fx + 16 * math.cos(a * 1.2566), fy + 16 * math.sin(a * 1.2566), 11, col)
        c.circle(fx, fy, 9, (250, 220, 120))
    return c

def main():
    scene = {"a": scene_a, "b": scene_b, "c": scene_c}[SCENE]()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    png_write(os.path.join(out_dir, "entry.png"), W, H, scene.px)

if __name__ == "__main__":
    main()
