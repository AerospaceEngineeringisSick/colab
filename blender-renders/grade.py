"""EXR frames -> finished PNG frames.   python grade.py EXR_DIR PNG_DIR
Clean look: bloom, AgX, lens CA, vignette, grain. 'vhs' / 'rov' looks add tape or link damage and the on-screen display."""
import bpy, sys, os, glob, json, numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, affine_transform
from PIL import Image, ImageDraw, ImageFont
src, dst = sys.argv[-2:]; os.makedirs(dst, exist_ok=True)
J = src + '/look.json'; LK = json.load(open(J)) if os.path.exists(J) else {}
sc = bpy.context.scene; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = LK.get('expo', 0)
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '16'

def tonemap(c):
    h, w = c.shape[:2]; a = np.ones((h, w, 4), 'f4'); a[..., :3] = c
    o = bpy.data.images.new('o', w, h, float_buffer=True); o.pixels.foreach_set(a.ravel()); t = f'{dst}/_t{os.getpid()}.png'; o.save_render(t, scene=sc)
    i = bpy.data.images.load(t, check_existing=False); i.colorspace_settings.name = 'Non-Color'; b = np.empty(w * h * 4, 'f4'); i.pixels.foreach_get(b)
    bpy.data.images.remove(o); bpy.data.images.remove(i); os.remove(t); return b.reshape(h, w, 4)[::-1, :, :3].copy()

def osd(im, items):
    """Chunky camcorder text, drawn small and unfiltered."""
    for x, y, s, size, anchor in items:
        l = Image.new('L', im.size); d = ImageDraw.Draw(l); d.fontmode = '1'; ft = ImageFont.load_default(size); d.text((x + 2, y + 2), s, 255, font=ft, anchor=anchor); im.paste((8, 8, 8), mask=l)
        l = Image.new('L', im.size); d = ImageDraw.Draw(l); d.fontmode = '1'; d.text((x, y), s, 255, font=ft, anchor=anchor); im.paste((236, 238, 232), mask=l)

def tape(b, f, rng, W, H):
    rov = LK['look'] == 'rov'; g = max([s * (1 - abs((f - (a + e) / 2) / ((e - a) / 2 + .5)) ** 4) for a, e, s in LK.get('glitch', []) if a <= f <= e] + [0]); cut = LK.get('cut', 10 ** 9)
    h, w = b.shape[:2]; cw = min(w, int(h * 4 / 3)); b = b[:, (w - cw) // 2:(w - cw) // 2 + cw]
    im = np.asarray(Image.fromarray((np.clip(b, 0, 1) * 255).astype('uint8')).resize((640, 480), Image.LANCZOS)).astype('f4') / 255
    if f >= cut:
        im = np.zeros((480, 640, 3), 'f4') + ((.02, .03, .05) if rov else (.02, .05, .55)); g = .25 if f > cut + 3 else 1.
        if f <= cut + 3: im = np.repeat(rng.random((480, 320, 1)).repeat(2, 1), 3, 2).astype('f4') * .8
    p = Image.fromarray((im * 255).astype('uint8')); s = f / 24
    if rov: it = [(30, 26, f'DIVE 0417   ROV-2   HDG {214 + int(4 * np.sin(f * .02)):03d}', 17, 'la'), (610, 26, f'DEPTH {3811.4 + f * .012:.1f} m', 17, 'ra'), (30, 436, f'2009-03-14  02:41:{int(7 + s):02d}Z', 17, 'la'), (610, 436, f'ALT {1.9 - .002 * f:.1f} m  TEMP 1.6 C', 17, 'ra')]
    else: it = ([(34, 30, 'REC', 24, 'la')] if int(s * 2) % 2 == 0 or f >= cut else []) + [(606, 30, 'SP  0:47:%02d' % int(31 + s), 22, 'ra'), (34, 404, 'AM  3:12', 24, 'la'), (34, 430, 'OCT. 27 1998', 24, 'la')]
    if f >= cut: it = [(320, 230, 'NO SIGNAL' if rov else 'NO SIGNAL', 30, 'mm')] if f > cut + 3 else []
    osd(p, it); im = np.asarray(p).astype('f4') / 255
    # composite video: soft luma with ringing, chroma smeared sideways and delayed
    Y = im @ np.array([.299, .587, .114], 'f4'); U, V = im[..., 2] - Y, im[..., 0] - Y; k = .6 if rov else 1.
    Y = gaussian_filter1d(Y, .9 * k, 1); Y = Y + .55 * (Y - gaussian_filter1d(Y, 2.2, 1)); U = np.roll(gaussian_filter1d(gaussian_filter1d(U, 5 * k, 1), 1., 0), int(4 * k), 1); V = np.roll(gaussian_filter1d(gaussian_filter1d(V, 5 * k, 1), 1., 0), int(4 * k), 1)
    n = gaussian_filter1d(rng.normal(0, 1, (480, 640)), .9, 1); Y = Y + n * (.034 if not rov else .02) * (1.3 - Y); cn = gaussian_filter(rng.normal(0, 1, (480, 640, 2)), (1.2, 7, 0)); cn /= cn.std(); U = U + cn[..., 0] * .014 * k; V = V + cn[..., 1] * .018 * k
    # timebase wobble, tracking tears, head-switch noise, dropouts
    y = np.arange(480); sh = gaussian_filter1d(rng.normal(0, 1, 480), 2) * (.5 + 5 * g) + np.sin(y * .02 + f * .3) * .5
    if not rov: sh[466:] += np.linspace(3, 26, 14) + rng.normal(0, 3, 14)
    if g > .05:
        for _ in range(int(1 + 5 * g)): a = rng.integers(0, 460); e = a + rng.integers(4, 70); sh[a:e] += rng.normal(0, 55 * g) * np.linspace(1, .2, len(sh[a:e]))
    ix = np.clip(np.arange(640)[None] + sh[:, None], 0, 639).astype(int); Y, U, V = (np.take_along_axis(q, ix, 1) for q in (Y, U, V))
    if not rov: Y[470:] = .55 * Y[470:] + .4 * rng.random((10, 640))
    for _ in range(rng.poisson(.5 + 22 * g)): a = rng.integers(0, 478); x = rng.integers(0, 600); Y[a:a + rng.integers(1, 3), x:x + rng.integers(20, 200)] = rng.uniform(.6, 1)
    if g > .3: a = int((f * 47) % 480); m = slice(a, a + int(60 * g)); Y[m] = Y[m] * .5 + .5 * rng.random(Y[m].shape); U[m] *= .1; V[m] *= .1
    if rov and g > .2:                                                            # digital link: macroblocks freeze and smear
        for _ in range(int(60 * g)): a, x = rng.integers(0, 29) * 16, rng.integers(0, 36) * 16; w_ = rng.integers(1, 8) * 16; Y[a:a+16, x:x+w_] = Y[a:a+16, x:x+w_].mean(); U[a:a+16, x:x+w_] = rng.normal(0, .12); V[a:a+16, x:x+w_] = rng.normal(0, .12)
    R, B = Y + V * .92, Y + U * .92; G = (Y - .299 * R - .114 * B) / .587; o = np.stack([R, G, B], -1)
    if not rov: o = o * .93 + .035
    o[1::2] *= .955                                                               # interlace lines
    fr = Image.fromarray((np.clip(o, 0, 1) * 255).astype('uint8')).resize((H * 4 // 3 // 2 * 2, H), Image.BICUBIC); c = Image.new('RGB', (W, H)); c.paste(fr, ((W - fr.width) // 2, 0)); return c

for p in sorted(glob.glob(src + '/[0-9]*.exr')):
    f = int(os.path.basename(p)[:4]); out = f'{dst}/{f:04d}.png'
    if os.path.exists(out): continue
    im = bpy.data.images.load(p); w, h = im.size; a = np.empty(w * h * 4, 'f4'); im.pixels.foreach_get(a); c = np.nan_to_num(a.reshape(h, w, 4)[..., :3]); bpy.data.images.remove(im)
    k = w / 1280; rng = np.random.default_rng(f); vid = 'look' in LK
    hot = np.minimum(np.maximum(c - .9, 0), 30); mul = 2.2 if vid else 1
    c = c * .985 + sum(mul * wt * np.stack([gaussian_filter(hot[..., i], s * k) for i in range(3)], -1) for s, wt in ((3, .07), (12, .05), (45, .045)))
    y, x = np.mgrid[0:h, 0:w]; r2 = ((x / w - .5) ** 2 + ((y / h - .5) * h / w) ** 2) / .33; b = tonemap((c * (1 - .42 * r2)[..., None]).astype('f4'))
    if vid: tape(b, f, rng, w, h).save(out); continue
    for ch, s in ((0, 1.0008), (2, .9992)): b[..., ch] = affine_transform(b[..., ch], [1 / s, 1 / s], [(h - h / s) / 2, (w - w / s) / 2], order=1, mode='nearest')
    g = gaussian_filter(rng.normal(0, 1, (h, w)), .55 * k); g /= g.std(); cg = gaussian_filter(rng.normal(0, 1, (h, w, 3)), (.8 * k, .8 * k, 0)); cg /= cg.std()
    b += (g[..., None] * .009 + cg * .004) * (1.15 - b.mean(-1, keepdims=True))
    Image.fromarray((np.clip(b, 0, 1) * 255 + rng.uniform(0, 1, b.shape)).clip(0, 255).astype('uint8')).save(out)
