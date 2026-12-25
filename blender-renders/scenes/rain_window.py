"""Rain sliding down a window, city out of focus and upside down in every drop. 1 unit = 1 dm."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


rng = np.random.default_rng(12)
nt, bg = world(); L = nt.links.new; tc = node(nt, 'ShaderNodeTexCoord'); sp = node(nt, 'ShaderNodeSeparateXYZ'); L(tc.outputs['Generated'], sp.inputs[0])
L(ramp(nt, fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', sp.outputs[2], .5), .5), [(.42, (.010, .013, .022)), (.50, (.085, .070, .085)), (.60, (.030, .045, .085)), (.85, (.010, .018, .040))]), bg.inputs[0]); bg.inputs[1].default_value = 1.1
W = glass('water')
# --- drops: flattened, slightly irregular lenses stuck to the pane (y = 0, camera on -y)
iv, if_ = ico(4); k3, f3 = ico(2)
def lens(x, z, r, sag, base=(iv, if_)):
    v, f = base; a = np.arctan2(v[:, 2], v[:, 0]); w = r * (1 + .06 * np.cos(2 * a + rng.uniform(0, 6)) + .05 * np.cos(3 * a + rng.uniform(0, 6)))
    zz = v[:, 2] * np.where(v[:, 2] > 0, 1 + sag, 1); xx = v[:, 0] * np.where(v[:, 2] > 0, 1 - .35 * min(sag, 1) * v[:, 2], 1)
    return np.stack([x + xx * w, np.where(v[:, 1] > 0, v[:, 1] * r * .50, v[:, 1] * r * .04), z + zz * w], 1), f
X0, Z0 = .95, .56
paths = []                                                                        # runners: (start frame, x, z0, z1, radius, duration)
for i in range(9): paths.append((rng.uniform(-30, 85), rng.uniform(-.75, .75), rng.uniform(.25, .7), -.75, rng.uniform(.026, .038), rng.uniform(55, 120)))
paths[0] = (22, .10, .33, -.75, .038, 80); paths[1] = (60, -.36, .42, -.75, .034, 60)
wig = [lambda z, s=rng.uniform(0, 6): .022 * math.sin(z * 7 + s) + .010 * math.sin(z * 19 + 2 * s) for _ in paths]
pl = np.zeros((0, 3)); big, small = [], []
def clear(x, z, r): return not len(pl) or (np.hypot(pl[:, 0] - x, pl[:, 1] - z) > (pl[:, 2] + r) * 1.06).all()
for r_lo, r_hi, n, dst in ((.030, .052, 60, big), (.014, .030, 520, big), (.005, .014, 5200, small), (.0022, .005, 9000, small)):
    for _ in range(n):
        x, z, r = rng.uniform(-X0, X0), rng.uniform(-Z0, Z0), rng.uniform(r_lo, r_hi)
        if not clear(x, z, r): continue
        if r > .006 and any(abs(x - p[1] - w(z)) < p[4] + r and z < p[2] for p, w in zip(paths, wig)): continue
        pl = np.vstack([pl, [x, z, r]]); dst.append(lens(x, z, r, rng.uniform(.1, .5) * min(r / .03, 1), (iv, if_) if r > .012 else (k3, f3)))
mesh_obj('big', *join(big), W); mesh_obj('small', *join(small), W); print('drops', len(pl))
for p, w in zip(paths, wig):
    s0, x, za, zb, r, du = p; v, f = lens(0, 0, r, .9); o = mesh_obj('runner', v, f, W); pr = []
    jig = rng.uniform(0, 6)
    for fr in range(-40, N + 4, 1):
        t = min(max((fr - s0) / du, 0), 1.6); t = t * t * .55 + .45 * t + .035 * math.sin(t * 16 + jig) * min(t * 5, 1); z = za + (zb - za) * t
        o.location = (x + w(z), 0, z); o.scale = (1 - .1 * min(t * 4, 1), 1, 1 + .22 * min(t * 4, 1)); o.keyframe_insert('location', frame=fr); o.keyframe_insert('scale', frame=fr); pr.append((fr, z))
    z = za - .03                                                                 # beads left behind in the wake
    while z > -.6:
        rb = rng.uniform(.004, .013); hit = next((fr for fr, zz in pr if zz < z - r * 1.6), None)
        if hit is not None:
            v, f = lens(0, 0, rb, .5, (k3, f3)); q = mesh_obj('wake', v, f, W); q.location = (x + w(z) + rng.normal(0, .005), 0, z)
            if hit > -39:
                q.scale = (.001,) * 3; q.keyframe_insert('scale', frame=hit); q.scale = (1.15, 1, 1.6); q.keyframe_insert('scale', frame=hit + 2); q.scale = (1, 1, 1); q.keyframe_insert('scale', frame=hit + 9)
        z -= rng.uniform(.018, .055)
# --- the city, ~60-400 m out
sv, sf = ico(2); cols = [((1, .50, .16), 15), ((1, .68, .36), 12), ((1, .10, .05), 14), ((.35, .62, 1), 11), ((.15, 1, .55), 9), ((1, .16, .42), 12)]
M = [emission(f'c{i}', c, s * .55) for i, (c, s) in enumerate(cols)]; B = [[] for _ in cols]
def light(x, y, z, r, k): B[k].append((sv * r + np.array([x, y, z]), sf))
for i in range(110):
    y = rng.uniform(700, 3000); x = rng.uniform(-.26, .26) * y; light(x, y, rng.uniform(-.085, .03) * y - rng.random() ** 3 * -.09 * y, y * rng.uniform(.0022, .0048), rng.choice(6, p=[.36, .26, .12, .13, .05, .08]))
for i in range(16): y = 380 + i * 95; light(-.17 * 380 + i * 14, y, -.045 * y + 6, y * .0052, 0)       # street lamps receding
for k, q in enumerate(B):
    if q: mesh_obj('city', *join(q), M[k])
mb, nt, b = mat('tower'); b.inputs['Base Color'].default_value = (.01, .012, .02, 1); bv = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)], float); bf = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)]
mesh_obj('towers', *join([(bv * [rng.uniform(120, 260), 100, rng.uniform(300, 900)] + [rng.uniform(-900, 800), 3100, -500], bf) for _ in range(16)]), mb, smooth=False)
for i in range(9):                                                                # traffic
    red = i % 2; y = rng.uniform(420, 900); c = empty('car'); 
    for dx in (-7, 7): mesh_obj('l', sv * (3.0 if red else 3.6) + [dx, 0, 0], sf, M[2] if red else M[1], c)
    x0 = rng.uniform(-.2, .2) * y; v = (1 if red else -1) * rng.uniform(.5, 1.0); c.location = (x0 - v * 60, y, -.075 * y); c.keyframe_insert('location', frame=0); c.location = (x0 + v * 60, y, -.075 * y); c.keyframe_insert('location', frame=N); linear(c)
cam = camera(90, 13, .1, (.02, 9000))
for f in range(-1, N + 3):
    e = smooth(0, N, f); shoot(cam, f, (-.10 + .16 * e, -3.6 + .35 * e, -.05 + .02 * e), (-.02 + .05 * e, 0, -.01), (0, -.0, 0), .004)
go(expo=.45, bounces=(8, 1, 2, 8))
