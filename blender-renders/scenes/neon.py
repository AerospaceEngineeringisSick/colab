"""Rainy back street at midnight, lens a hand-width off the tarmac. 1 unit = 1 m."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


rng = np.random.default_rng(7)
nt, bg = world(); bg.inputs[0].default_value = (.012, .016, .030, 1); bg.inputs[1].default_value = 1.
# --- wet asphalt: puddles are mirrors with raindrop rings, the rest is glistening aggregate
m, nt, b = mat('asphalt'); L = nt.links.new
T = node(nt, 'ShaderNodeValue'); T.outputs[0].default_value = 0; T.outputs[0].keyframe_insert('default_value', frame=0); T.outputs[0].default_value = N / 24; T.outputs[0].keyframe_insert('default_value', frame=N); linear(nt)
pud = ramp(nt, noise(nt, 1.15, 5, .5), [(.47, 0.), (.545, 1.)]); dry = fmath(nt, 'SUBTRACT', 1., pud)
def rings(scale, rate, off):
    tc = node(nt, 'ShaderNodeTexCoord'); v = node(nt, 'ShaderNodeTexVoronoi', voronoi_dimensions='2D'); v.inputs['Scale'].default_value = scale; L(vmath(nt, 'ADD', tc.outputs['Object'], (off, off * .7, 0)), v.inputs['Vector'])
    s = node(nt, 'ShaderNodeSeparateColor'); L(v.outputs['Color'], s.inputs[0]); ph = fmath(nt, 'FRACT', fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', T.outputs[0], rate), s.outputs[0]))
    x = fmath(nt, 'SUBTRACT', v.outputs['Distance'], fmath(nt, 'MULTIPLY', ph, .62)); env = fmath(nt, 'SUBTRACT', 1., fmath(nt, 'MULTIPLY', fmath(nt, 'ABSOLUTE', x), 7.), True)
    return fmath(nt, 'MULTIPLY', fmath(nt, 'MULTIPLY', fmath(nt, 'COSINE', fmath(nt, 'MULTIPLY', x, 60.)), env), fmath(nt, 'POWER', fmath(nt, 'SUBTRACT', 1., ph), 1.5))
rip = fmath(nt, 'ADD', fmath(nt, 'ADD', rings(9, 1.5, 0), rings(6.3, 1.2, 3.3)), rings(12, 1.8, 8.1))
tc = node(nt, 'ShaderNodeTexCoord'); vo = node(nt, 'ShaderNodeTexVoronoi', feature='SMOOTH_F1'); vo.inputs['Scale'].default_value = 105; L(tc.outputs['Object'], vo.inputs['Vector'])
agg = fmath(nt, 'ADD', fmath(nt, 'SUBTRACT', 1., vo.outputs['Distance']), fmath(nt, 'MULTIPLY', noise(nt, 34, 8, .7), .9))
hgt = fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', fmath(nt, 'MULTIPLY', agg, dry), 1.), fmath(nt, 'MULTIPLY', fmath(nt, 'MULTIPLY', rip, pud), .07))
bump(nt, b, hgt, .9, .0045)
L(ramp(nt, noise(nt, 60, 6, .7), [(.3, (.010, .010, .011)), (.7, (.040, .039, .038))]), b.inputs['Base Color']); L(ramp(nt, pud, [(0, .24), (1, .015)]), b.inputs['Roughness']); b.inputs['IOR'].default_value = 1.4
V = [(-30, -3, 0), (30, -3, 0), (30, 90, 0), (-30, 90, 0)]; mesh_obj('road', V, [(0, 1, 2, 3)], m, smooth=False)
# --- neon: glass tubes as bevelled outline text (Blender's own fonts)
def sign(txt, loc, size, col, power, rot=0, vertical=False):
    M = emission('neon', col, power, True)
    for i, ch in enumerate(txt if vertical else [txt]):
        c = bpy.data.curves.new('t', 'FONT'); c.body = ch; c.size = size; c.align_x = 'CENTER'; c.fill_mode = 'NONE'; c.bevel_depth = size * .018; c.bevel_resolution = 1; c.materials.append(M)
        o = link(bpy.data.objects.new('sign', c)); o.location = (loc[0], loc[1], loc[2] - (i * size * .95 if vertical else 0)); o.rotation_euler = (math.pi / 2, 0, rot)
PINK, CYAN, AMB, RED, GRN, VIO = (1, .06, .30), (.05, .62, 1), (1, .42, .08), (1, .04, .03), (.10, 1, .35), (.42, .12, 1)
sign('ラーメン', (-2.5, 9.5, 4.3), 1.0, RED, 15, .5, True); sign('OPEN', (-1.95, 6.6, 1.05), .55, CYAN, 13, .45); sign('BAR', (2.35, 7.6, 1.25), .85, PINK, 15, -.45)
sign('HOTEL', (2.9, 13, 6.3), 1.0, CYAN, 13, -.4, True); sign('カラオケ', (2.6, 24, 8.2), 1.5, VIO, 16, -.35, True); sign('酒', (-2.2, 25, 4.6), 2.2, AMB, 11, .3)
# --- walls, lit windows, shopfront glow
mw, nt, b = mat('wall'); b.inputs['Roughness'].default_value = .55; L = nt.links.new; L(ramp(nt, noise(nt, .8, 9, .65), [(.3, (.018, .017, .019)), (.7, (.075, .066, .060))]), b.inputs['Base Color'])
bv = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)], float); bf = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)]
walls, win = [], {k: [] for k in range(3)}; y = 3.
while y < 70:
    d = rng.uniform(4, 8)
    for sd in (-1, 1):
        x = sd * rng.uniform(3.5, 4.3); h = rng.uniform(9, 22); walls.append((bv * [6 * sd, d * .97, h] + [x, y, 0], bf))
        for k in range(int(d // 1.7)):
            for l in range(int(h // 2.9)):
                if rng.random() < .30: win[rng.integers(3)].append((bv * [-.04 * sd, 1.0, 1.35] + [x, y + .5 + k * 1.7, 3.4 + l * 2.9], bf))
        if y > 6 and rng.random() < .7: win[rng.integers(2)].append((bv * [-.05 * sd, d * .5, 1.9] + [x, y + d * .2, .5], bf))
    y += d
mesh_obj('walls', *join(walls), mw, smooth=False)
for k, (c, p) in enumerate((((1, .55, .22), 3.2), ((1, .78, .50), 2.2), ((.45, .70, 1), 2.))): 
    M = emission('w', c, p, True); nt = M.node_tree; em = next(n for n in nt.nodes if n.type == 'EMISSION'); gi = node(nt, 'ShaderNodeNewGeometry'); sp = node(nt, 'ShaderNodeSeparateXYZ'); nt.links.new(gi.outputs['Position'], sp.inputs[0])
    sl = ramp(nt, fmath(nt, 'FRACT', fmath(nt, 'MULTIPLY', sp.outputs[2], 16.)), [(.45, .25), (.6, 1.)]); st = ramp(nt, noise(nt, 1.4, 5, .6), [(.38, .06), (.60, 1.)]); lum = ramp(nt, gi.outputs['Random Per Island'], [(0, .12), (1, 1.)])     # blinds, clutter inside, dim rooms
    nt.links.new(fmath(nt, 'MULTIPLY', fmath(nt, 'MULTIPLY', fmath(nt, 'MULTIPLY', sl, st), lum), p), em.inputs[1]); mesh_obj('win', *join(win[k]), M, smooth=False)
iv, if_ = ico(3)
for i in range(6): mesh_obj('lamp', iv * .16 + [(-2.9, 2.9)[i % 2], 12 + i * 8, 5.2], if_, emission('lamp', (1, .62, .28), 60, True))
# a car idling toward us, headlights sweeping the tarmac
car = empty('car'); hl = emission('head', (1, .90, .74), 160, True)
for x in (-.72, .72): mesh_obj('hl', iv * [.10, .05, .07] + [x, 0, .66], if_, hl, car)
mc, nt, b = mat('paint'); b.inputs['Base Color'].default_value = (.01, .01, .012, 1); b.inputs['Roughness'].default_value = .15
mesh_obj('body', *join([(bv * [1.8, 4.2, .62] + [-.9, .06, .28], bf), (bv * [1.5, 2.0, .55] + [-.75, 1.1, .88], bf)]), mc, car, False)
car.location = (.9, 46, 0); car.keyframe_insert('location', frame=0); car.location = (.75, 27, 0); car.keyframe_insert('location', frame=N); linear(car)
# --- rain: falls ~7 m/s, blurred by the shutter; splash crowns are too quick to read at 24 fps
wt = glass('rain'); dv, df = ico(1); me = bpy.data.meshes.new('drop'); me.from_pydata((dv * [.0024, .0024, .0036]).tolist(), [], df.tolist()); me.materials.append(wt)
for i in range(2200):
    y0 = .35 + 13 * rng.random() ** 1.7; hw = .25 + y0 * .42; o = link(bpy.data.objects.new('rain', me)); x0 = rng.uniform(-hw, hw); H = 3.2; ph = rng.uniform(0, 1); per = 11.; o.scale = [rng.uniform(.6, 1.3)] * 3
    k = -int(ph * per) - 1
    while k < N + 2:                                                              # fall, then jump back up between frames
        dx = rng.normal(0, .3)
        o.location = (x0 + dx + .12, y0, H); o.keyframe_insert('location', frame=k); o.location = (x0 + dx, y0, 0); o.keyframe_insert('location', frame=k + per - .02); k += per
    linear(o)
cam = camera(30, 2.8)
for f in range(-1, N + 3):
    e = smooth(0, N, f); shoot(cam, f, (-.18 + .30 * e, -.15 + .30 * e, .20 + .03 * e), (.06, 6, .62), (.05, 1.45 + .3 * e, .0), .0025)
go(expo=.35, bounces=(6, 2, 4, 4))
