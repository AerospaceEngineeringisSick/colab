"""Dew on wild grass at sunrise, shot into the light. 1 unit = 1 dm."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


rng = np.random.default_rng(31)
hdri('sunrise', -128, (1, .95, .85), .32, (3, 2.4, 1.8)); sun(11, 14, 8., (1, .66, .34), 1.2)
def leaf(name, lo, hi, tr):
    m, nt, b = mat(name); L = nt.links.new; g = node(nt, 'ShaderNodeNewGeometry'); c = ramp(nt, g.outputs['Random Per Island'], [(0, lo), (.7, hi), (.93, tuple(a * k for a, k in zip(hi, (1.5, 1.1, .8)))), (1, (.42, .30, .10))])
    uv = node(nt, 'ShaderNodeAttribute', attribute_name='vein'); vn = fmath(nt, 'SINE', fmath(nt, 'MULTIPLY', uv.outputs['Fac'], 44.)); L(c, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .42; b.inputs['Specular IOR Level'].default_value = .45; bump(nt, b, vn, .35, .004)
    t = node(nt, 'ShaderNodeBsdfTranslucent'); L(vmath(nt, 'MULTIPLY', c, tr), t.inputs[0]); mx = node(nt, 'ShaderNodeMixShader'); mx.inputs[0].default_value = .5; L(b.outputs[0], mx.inputs[1]); L(t.outputs[0], mx.inputs[2])
    L(mx.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0]); return m
mg = leaf('grass', (.035, .085, .012), (.085, .17, .025), (2.6, 2.5, 1.3)); W = glass('dew')
def blades(n, xr, yr, h0, name, drops):
    """Curved, folded blades; two sway shape keys (sin / cos) give a travelling breeze."""
    K = 15; t = np.linspace(0, 1, K); x = rng.uniform(*xr, n); y = rng.uniform(*yr, n); h = h0 * rng.lognormal(0, .30, n); a = rng.uniform(0, 6.283, n); lean = rng.uniform(.10, .65, n) * h; w = rng.uniform(.018, .042, n) * (h / h0) ** .4
    dr = np.stack([np.cos(a), np.sin(a)], 1); sd = np.stack([-dr[:, 1], dr[:, 0]], 1); tw = rng.normal(0, .5, n)
    P = np.zeros((n, K, 3)); P[..., :2] = np.stack([x, y], 1)[:, None] + dr[:, None] * (lean[:, None] * t ** 2.1)[..., None]; P[..., 2] = h[:, None] * (t - .28 * (lean / h)[:, None] ** 1.2 * t ** 3) - .1
    ww = w[:, None] * np.clip((1 - t ** 2.6), .02, 1) * (.55 + .45 * np.minimum(t * 5, 1)); ang = tw[:, None] * t; S3 = np.stack([sd[:, None, 0] * np.cos(ang), sd[:, None, 1] * np.cos(ang), np.sin(ang)], -1)
    fold = np.zeros((n, K, 3)); fold[..., :2] = -dr[:, None] * (ww * .35)[..., None]
    V = np.stack([P - S3 * ww[..., None], P - S3 * ww[..., None] * .5 + fold * .6, P + fold, P + S3 * ww[..., None] * .5 + fold * .6, P + S3 * ww[..., None]], 2)
    q = np.array([[i*5+j, i*5+j+1, (i+1)*5+j+1, (i+1)*5+j] for i in range(K-1) for j in range(4)]); F = (np.arange(n)[:, None, None] * K * 5 + q[None]).reshape(-1, 4)
    ph = x * .9 + y * .5 + rng.normal(0, .5, n); amp = .05 * h[:, None] * t ** 2
    def sway(fn): d = np.zeros((n, K, 3)); d[..., 0] = amp * fn(ph)[:, None]; d[..., 2] = -abs(amp) * .15 * abs(fn(ph)[:, None]); return d
    DS, DC = sway(np.sin), sway(np.cos)
    def add(ob, V0, ds, dc):
        ob.shape_key_add(name='b', from_mix=False)
        for nm, d, fn in (('s', ds, math.cos), ('c', dc, math.sin)):
            k = ob.shape_key_add(name=nm, from_mix=False); k.data.foreach_set('co', (V0 + d).astype('f4').ravel()); k.slider_min = -2
            for f in range(-4, N + 8, 4): k.value = fn(f * .075) + .35 * wob(f / N, 5, 2); k.keyframe_insert('value', frame=f)
    V0 = V.reshape(-1, 3); ob = mesh_obj(name, V0, F, mg); at = ob.data.attributes.new('vein', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.tile(np.arange(5) / 4., n * K).astype('f4'))
    ex = lambda d: np.repeat(d[:, :, None], 5, 2).reshape(-1, 3); add(ob, V0, ex(DS), ex(DC))
    if not drops: return
    vs, vf, s_, c_ = [], [], [], []; o = 0; big, small = ico(4), ico(2)
    for i in range(n):
        m_ = rng.poisson(drops)
        for j in range(m_ + 1):
            tip = j == 0 and rng.random() < .5; u = .93 if tip else rng.uniform(.25, .97); r = min(rng.lognormal(math.log(.016 if tip else .0085), .45), .034); at_ = lambda A_: np.array([np.interp(u, t, A_[i, :, k]) for k in range(3)])
            e_ = rng.choice([-1, 1]) * np.interp(u, t, ww[i]) * rng.uniform(.2, 1); c = at_(P) + at_(S3) * (0 if tip else e_); v, f = big if r > .012 else small
            if tip: vv = v * [r, r, r * 1.12] + c - [0, 0, r * .45]
            else: nrm = np.array([-dr[i, 0] * .5, -dr[i, 1] * .5, .85]); nrm = nrm if rng.random() < .6 else -nrm; vv = v * r * [1, 1, .92] + c + nrm / np.linalg.norm(nrm) * r * .62
            vs.append(vv); vf.append(f + o); o += len(v); s_.append(np.repeat(at_(DS)[None], len(v), 0)); c_.append(np.repeat(at_(DC)[None], len(v), 0))
    V0 = np.vstack(vs); add(mesh_obj(name + 'dew', V0, np.vstack(vf), W), V0, np.vstack(s_), np.vstack(c_)); print(name, 'drops', len(vs))
blades(340, (-1.5, 1.5), (-.5, .9), 1.05, 'hero', 5); blades(2600, (-4, 4), (.9, 6), 1.1, 'mid', 1.2); blades(6000, (-14, 14), (6, 30), 1.2, 'far', 0); blades(26, (-1.1, 1.1), (-2.6, -1.6), .75, 'near', 1)
mgr, nt, b = mat('soil'); b.inputs['Base Color'].default_value = (.03, .035, .012, 1); mesh_obj('soil', [(-300, -10, -.1), (300, -10, -.1), (300, 600, -.1), (-300, 600, -.1)], [(0, 1, 2, 3)], mgr)
mp = emission('mote', (1, .75, .45), 3.); sv, sf = ico(1)                         # pollen drifting through the light
for i in range(90):
    o = mesh_obj('mote', sv * rng.uniform(.0015, .004), sf, mp); y = rng.uniform(-1.5, 5); p = np.array([rng.uniform(-1, 1) * (y + 5) * .3, y, rng.uniform(.3, 1.7)]); v = np.array([.0035, .001, .0008]) + rng.normal(0, .0015, 3); ph = rng.uniform(0, 6)
    for f in range(-4, N + 13, 8): o.location = p + v * f + [0, 0, .02 * math.sin(f * .06 + ph)]; o.keyframe_insert('location', frame=f)
cam = camera(90, 4, .1)
for f in range(-1, N + 3):
    e = smooth(0, N, f); shoot(cam, f, (-.45 + .55 * e, -4.4 + .25 * e, .62 + .06 * e), (-.05 + .12 * e, 0, .74), (0, .28 - .45 * e, .75), .006)
go(expo=.65, bounces=(9, 3, 3, 9))
