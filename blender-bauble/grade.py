"""EXR frames -> bloom, AgX, lens CA, vignette, grain -> PNG.   python grade.py EXR_DIR PNG_DIR"""
import bpy, sys, os, glob, numpy as np
from scipy.ndimage import gaussian_filter, zoom
from PIL import Image
src, dst = sys.argv[-2:]; os.makedirs(dst, exist_ok=True)
sc = bpy.context.scene; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = float(os.environ.get('EXPO', .5))
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '16'
for p in sorted(glob.glob(src + '/*.exr')):
    f = int(os.path.basename(p)[:4]); im = bpy.data.images.load(p); w, h = im.size
    a = np.empty(w * h * 4, 'f4'); im.pixels.foreach_get(a); a = a.reshape(h, w, 4); c = a[..., :3]
    hot = np.minimum(np.maximum(c - .9, 0), 30); k = w / 1280
    bl = sum(wt * np.stack([gaussian_filter(hot[..., i], s * k) for i in range(3)], -1) for s, wt in ((3, .07), (12, .05), (45, .045)))
    c = c * .985 + bl
    y, x = np.mgrid[0:h, 0:w]; r2 = ((x / w - .5) ** 2 + ((y / h - .5) * h / w) ** 2) / .33
    a[..., :3] = c * (1 - .42 * r2)[..., None]
    o = bpy.data.images.new('o', w, h, float_buffer=True); o.pixels.foreach_set(a.ravel()); t = f'{dst}/_t.png'; o.save_render(t, scene=sc)
    im2 = bpy.data.images.load(t, check_existing=False); im2.colorspace_settings.name = 'Non-Color'
    b = np.empty(w * h * 4, 'f4'); im2.pixels.foreach_get(b); b = b.reshape(h, w, 4)[::-1, :, :3].copy()
    from scipy.ndimage import affine_transform
    for ch, s in ((0, 1.0008), (2, .9992)):                                       # lateral chromatic aberration
        b[..., ch] = affine_transform(b[..., ch], [1 / s, 1 / s], [(h - h / s) / 2, (w - w / s) / 2], order=1, mode='nearest')
    rng = np.random.default_rng(f); g = gaussian_filter(rng.normal(0, 1, (h, w)), .55 * k); g /= g.std()
    cg = gaussian_filter(rng.normal(0, 1, (h, w, 3)), (.8 * k, .8 * k, 0)); cg /= cg.std(); lum = b.mean(-1, keepdims=True)
    b += (g[..., None] * .009 + cg * .004) * (1.15 - lum)
    Image.fromarray((np.clip(b, 0, 1) * 255 + rng.uniform(0, 1, b.shape)).clip(0, 255).astype('uint8')).save(f'{dst}/{f:04d}.png')
    for i in (im, o, im2): bpy.data.images.remove(i)
    os.remove(t)
