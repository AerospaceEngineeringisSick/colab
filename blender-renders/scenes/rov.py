"""LOST FOOTAGE: ROV dive log, 3,811 m. That is not a rock wall. 1 unit = 1 m."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


rng = np.random.default_rng(3811)
nt, bg = world(); bg.inputs[0].default_value = (.002, .010, .014, 1); bg.inputs[1].default_value = .25
CX, CZ, WY, R = .5, 2.7, 12.5, 1.55                                              # the eye
# ------------------------------------------------------------------ seabed
nx, ny = 700, 900; X, Y = np.meshgrid(np.linspace(-14, 14, nx), np.linspace(-3, 15, ny)); bed = lambda x, y: .30 * vnoise(x, y, 1, 3.1) + .10 * vnoise(x, y, 2, .8) + .028 * vnoise(x, y, 3, .22) + .010 * vnoise(x, y, 4, .07) + .5 * smoothstep((y - 9.5) / 4)
smoothstep = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1)); Z = bed(X, Y); ix = np.arange(nx * ny).reshape(ny, nx); quads = lambda ix: np.stack([ix[:-1, :-1], ix[:-1, 1:], ix[1:, 1:], ix[1:, :-1]], -1).reshape(-1, 4)
mB, nt, b = mat('ooze'); nt.links.new(ramp(nt, noise(nt, 2.4, 10, .7), [(.3, (.20, .17, .125)), (.7, (.40, .355, .27))]), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .95; bump(nt, b, noise(nt, 55, 8, .75), .7, .012)
mesh_obj('bed', np.stack([X, Y, Z], -1).reshape(-1, 3), quads(ix), mB)
mN, nt, b = mat('nodule'); nt.links.new(ramp(nt, noise(nt, 14, 8), [(.4, (.020, .018, .016)), (.65, (.16, .14, .11))]), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .8; bump(nt, b, noise(nt, 40, 7), .8, .01); iv, if_ = ico(2); nd = []
for i in range(1500): x, y, s = rng.uniform(-6, 6), rng.uniform(-1, 11), min(rng.lognormal(math.log(.030), .55), .16); nd.append((iv * s * rng.uniform(.75, 1.2, 3) * [1, 1, .75] + [x, y, float(bed(np.array(x), np.array(y))) + s * .2], if_))
mesh_obj('nodules', *join(nd), mN)
# anchor chain running off into the dark, and glass-sponge stalks
mC, nt, b = mat('chain'); nt.links.new(ramp(nt, noise(nt, 11, 10, .7), [(.4, (.10, .038, .016)), (.65, (.30, .125, .045))]), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .9; bump(nt, b, noise(nt, 30, 8, .7), 1., .015); ch = []; a = np.linspace(0, 2 * np.pi, 33)
for i in range(64):
    y = -.6 + i * .19; x = -.75 + .35 * math.sin(y * .7) + .05 * y; hd = .35 * .7 * math.cos(y * .7); l = np.stack([.062 * np.cos(a), .125 * np.sin(a) * 1.0, 0 * a], 1); tw = (i % 2) * 1.35 + rng.normal(0, .15)
    l = np.stack([l[:, 0] * math.cos(tw), l[:, 1], l[:, 0] * math.sin(tw)], 1); l = np.stack([l[:, 0] * math.cos(hd) + l[:, 1] * math.sin(hd), -l[:, 0] * math.sin(hd) + l[:, 1] * math.cos(hd), l[:, 2]], 1); ch.append(tube(l + [x, y, float(bed(np.array(x), np.array(y))) + .045], .021, 10))
mesh_obj('chain', *join(ch), mC); mS, nt, b = mat('sponge'); b.inputs['Base Color'].default_value = (.70, .66, .60, 1); b.inputs['Subsurface Weight'].default_value = .5; b.inputs['Subsurface Scale'].default_value = .02; st = []
for i in range(26):
    x, y = rng.uniform(-4, 4), rng.uniform(2.5, 10); z = float(bed(np.array(x), np.array(y))); h = rng.uniform(.15, .6); q = np.linspace(0, 1, 14)[:, None]; p = np.array([x, y, z]) + q * [0, 0, h] + np.sin(q * 3 + i) * [.03, .02, 0]; st += [tube(p, .006, 6), (iv * [.045, .045, .075] * rng.uniform(.6, 1.2) + p[-1], if_)]
mesh_obj('stalks', *join(st), mS)
# ---------------------------------------------------------------- the wall
nx, nz = 900, 640; X, Zw = np.meshgrid(np.linspace(-11, 11, nx), np.linspace(-1, 11, nz)); r = np.hypot((X - CX) / 1.12, (Zw - CZ) / .92); an = np.arctan2(Zw - CZ, X - CX)
Yw = WY + .02 * (X - CX) ** 2 + .9 * vnoise(X, Zw, 41, 3.4) * smoothstep((r - 1.6) / 2) + .25 * vnoise(X, Zw, 42, 1.0) * smoothstep((r - 1.4) / 1.5) - .52 * np.exp(-((r - 1.75) / .55) ** 2)
wr = np.sin(r * 17 + 4.5 * vnoise(X, Zw, 43, 1.3) + 1.5 * vnoise(X, Zw, 46, .4) + 1.2 * np.sin(an * 2 + 1)); Yw += .05 * wr * np.clip(.55 + .8 * vnoise(X, Zw, 47, .8), 0, 1) * np.exp(-((r - 1.95) / .8) ** 2) + .03 * np.sin(an * 46 + 5 * vnoise(X, Zw, 48, .7)) * np.exp(-((r - 1.45) / .35) ** 2) + .05 * np.abs(vnoise(X, Zw, 44, .42)) + .018 * vnoise(X, Zw, 45, .11)
F = quads(np.arange(nx * nz).reshape(nz, nx)); F = F[(r.ravel()[F] > 1.18).all(1)]
def hide(name, vein=False):
    m, nt, b = mat(name); L = nt.links.new; c = ramp(nt, noise(nt, 1.6, 11, .68), [(.30, (.060, .055, .052)), (.5, (.150, .125, .112)), (.62, (.085, .050, .050)), (.75, (.25, .21, .17))]); L(c, b.inputs['Base Color']); L(ramp(nt, noise(nt, 5, 6), [(.4, .30), (.65, .62)]), b.inputs['Roughness']); b.inputs['Subsurface Weight'].default_value = .25; b.inputs['Subsurface Scale'].default_value = .04
    tc = node(nt, 'ShaderNodeTexCoord'); v = node(nt, 'ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE'); v.inputs['Scale'].default_value = 13; L(tc.outputs['Object'], v.inputs['Vector']); bump(nt, b, fmath(nt, 'ADD', ramp(nt, v.outputs[0], [(0, 0.), (.16, 1.)]), fmath(nt, 'MULTIPLY', noise(nt, 30, 8, .7), .8)), .8, .022); return m
mK = hide('hide'); mesh_obj('wall', np.stack([X, Yw, Zw], -1).reshape(-1, 3), F, mK)
# ------------------------------------------------------- eyeball and eyelids
EYE = empty('eye', (CX, WY + .42, CZ)); mE, nt, b = mat('eye'); L = nt.links.new; tc = node(nt, 'ShaderNodeTexCoord'); sp = node(nt, 'ShaderNodeSeparateXYZ'); L(tc.outputs['Object'], sp.inputs[0]); ex, ez = fmath(nt, 'DIVIDE', sp.outputs[0], R), fmath(nt, 'DIVIDE', sp.outputs[2], R)
rad = fmath(nt, 'SQRT', fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', ex, ex), fmath(nt, 'MULTIPLY', ez, ez))); ang = fmath(nt, 'ARCTAN2', ez, ex); cb = node(nt, 'ShaderNodeCombineXYZ'); L(fmath(nt, 'MULTIPLY', fmath(nt, 'COSINE', ang), 9.), cb.inputs[0]); L(fmath(nt, 'MULTIPLY', fmath(nt, 'SINE', ang), 9.), cb.inputs[1]); L(fmath(nt, 'MULTIPLY', rad, 3.2), cb.inputs[2])
fb = node(nt, 'ShaderNodeTexNoise'); L(cb.outputs[0], fb.inputs['Vector']); fb.inputs['Scale'].default_value = 1.7; fb.inputs['Detail'].default_value = 8; fb.inputs['Roughness'].default_value = .68
iris = ramp(nt, fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', rad, .9), fmath(nt, 'MULTIPLY', fb.outputs[0], .55)), [(.32, (.42, .27, .045)), (.46, (.22, .10, .015)), (.60, (.075, .042, .014)), (.72, (.010, .007, .005))])
vn = node(nt, 'ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE'); vn.inputs['Scale'].default_value = 2.6; dv = node(nt, 'ShaderNodeTexNoise'); dv.inputs['Scale'].default_value = 3; dv.inputs['Detail'].default_value = 6; L(tc.outputs['Object'], dv.inputs['Vector']); L(vmath(nt, 'ADD', tc.outputs['Object'], vmath(nt, 'MULTIPLY', dv.outputs[1], (.7, .7, .7))), vn.inputs['Vector']); scl = ramp(nt, vn.outputs[0], [(0, (.050, .010, .008)), (.05, (.085, .055, .035)), (.3, (.13, .095, .060))])
def mixc(f, a, c): x = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(f, x.inputs[0]); L(a, x.inputs[6]); (L(c, x.inputs[7]) if not isinstance(c, tuple) else setattr(x.inputs[7], 'default_value', (*c, 1))); return x.outputs[2]
c = mixc(ramp(nt, rad, [(.50, 1.), (.55, 0.)]), scl, iris); PW = node(nt, 'ShaderNodeValue').outputs[0]; pq = fmath(nt, 'SQRT', fmath(nt, 'ADD', fmath(nt, 'POWER', fmath(nt, 'DIVIDE', fmath(nt, 'ABSOLUTE', ex), PW), 1.6), fmath(nt, 'POWER', fmath(nt, 'DIVIDE', fmath(nt, 'ABSOLUTE', ez), .37), 2.)))
L(mixc(ramp(nt, pq, [(.90, 1.), (1., 0.)]), c, (.001, .001, .001)), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .3; b.inputs['Coat Weight'].default_value = 1.; b.inputs['Coat Roughness'].default_value = .03; b.inputs['Subsurface Weight'].default_value = .15; b.inputs['Subsurface Scale'].default_value = .05; bump(nt, b, fb.outputs[0], .25, .02)
ev, ef = ico(6); mesh_obj('ball', ev * R, ef, mE, EYE)
LIDC = empty('lids', EYE.location)
def lid(sign_, span):
    U, T = np.meshgrid(np.linspace(-1.62, 1.62, 240), np.linspace(-.03, span, 150)); edge = np.exp(-((T + .03) / .055) ** 2); rr = R * 1.045 + .075 * edge + .022 * np.sin(T * 34 + 1.2 * np.sin(U * 3)) * (1 - edge) + .02 * vnoise(U * 9 + 50, T * 9 + 50 * sign_, 61, 1.)
    x = rr * np.sin(U); q = rr * np.cos(U); v = np.stack([x, -q * np.cos(T), sign_ * q * np.sin(T)], -1).reshape(-1, 3); return mesh_obj('lid', v, quads(np.arange(240 * 150).reshape(150, 240)), mK, LIDC)
UP, DN = lid(1, 1.7), lid(-1, 1.5)
# -------------------------------------------------------------- marine snow
mW, nt, b = mat('snow'); b.inputs['Base Color'].default_value = (.85, .87, .82, 1); sv, sf = ico(1); GR = [empty(f'cur{i}') for i in range(6)]; pts = [[] for _ in GR]
for i in range(5200): y = rng.uniform(-3.3, 11); pts[i % 6].append((sv * min(rng.lognormal(math.log(.0032), .5), .014) * rng.uniform(.5, 1.4, 3) + [rng.uniform(-4, 4), y, rng.uniform(.1, 5)], sf))
for g, q in zip(GR, pts):
    mesh_obj('snow', *join(q), mW, g); v = np.array([.0022, -.0010, -.0011]) + rng.normal(0, .0011, 3)
    for f in range(-4, N + 24, 12): g.location = v * f + .03 * np.sin(f * .02 + v * 3000); g.keyframe_insert('location', frame=f)
# ------------------------------------------------------------- performance
CUT = 211; cam = camera(24, 5.6); LS = [(spot(cam, p, (.86, .95, 1), a, l, .04, .9), p) for l, p, a in (((-.75, .42, .1), 1500, 62), ((.75, .42, .1), 1500, 62), ((0, -.35, .1), 420, 90))]
for f in range(-1, N + 3):
    e = smooth(-40, 118, f); y = -2.4 + 8.2 * (e - smooth(-40, 118, 0)) / (1 - smooth(-40, 118, 0)); y -= 1.5 * smooth(170, 206, f) ; z = 1.25 + .85 * smooth(20, 120, f) + .03 * math.sin(f * .05)
    pit = smooth(50, 124, f); tgt = Vector((-.2, y + 4.5, .25)).lerp(Vector((CX - .1, WY, CZ - .05)), pit); shk = .10 * smooth(158, 163, f) * (1 - .6 * smooth(166, 180, f)); tgt += Vector((rng.normal(0, shk), 0, rng.normal(0, shk)))
    shoot(cam, f, (.12 * math.sin(f * .021), y, z), tgt, (0, y + 5, z), .03)
    op = smooth(136, 158, f); tr = .035 * math.exp(-max(f - 158, 0) / 8) * math.sin(f * 1.4) * (f > 150); bl = smooth(178, 181, f) - smooth(182, 186, f)
    UP.rotation_euler = (-(.92 * op * (1 - bl) + tr) - .03 * smooth(122, 132, f), 0, 0); DN.rotation_euler = (.62 * op * (1 - bl) + tr, 0, 0); UP.keyframe_insert('rotation_euler', frame=f); DN.keyframe_insert('rotation_euler', frame=f)
    lk = smooth(163, 166, f); EYE.rotation_euler = (-.10 * (1 - lk) + .03 * lk, 0, .42 * (1 - lk) - .06 * lk); EYE.keyframe_insert('rotation_euler', frame=f)
    PW.default_value = .27 - .20 * smooth(165, 176, f); PW.keyframe_insert('default_value', frame=f)
    k = 1. if f < 196 else (.25 if f % 5 < 2 else .8)
    for s, p in LS: s.data.energy = p * k; s.data.keyframe_insert('energy', frame=f)
fog((-13, -7, -2), (13, 14.4, 11), .055, (.45, .80, 1), .15, (.10, .62, .74), .75)
go(expo=.45, look=dict(look='rov', cut=CUT, glitch=[[40, 43, .3], [120, 122, .3], [158, 166, .6], [180, 184, .5], [194, 211, .95]]), bounces=(6, 2, 3, 2), blur=.5)
