"""Fuel drums going up: a real combustion simulation (firesim.py). 1 unit = 1 m.
BLAST_RES sets the simulation grid (default 176). The simulation is cached next to the output folder."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


rng = np.random.default_rng(88); RES = int(os.environ.get('BLAST_RES', 176)); T0 = 14
dusk(4, -55, [(0, (.42, .20, .12)), (.18, (.26, .20, .24)), (.45, (.085, .12, .22)), (1, (.02, .04, .10))], (1, .40, .16), clouds=.8, strength=.55)
m, nt, b = mat('dirt'); nt.links.new(ramp(nt, noise(nt, .8, 11, .68), [(.3, (.055, .042, .032)), (.7, (.17, .135, .10))]), b.inputs['Base Color']); nt.links.new(ramp(nt, noise(nt, .35, 4), [(.52, .85), (.60, .08)]), b.inputs['Roughness']); bump(nt, b, noise(nt, 9, 11, .75), 1., .05)
X, Y = np.meshgrid(np.linspace(-1, 1, 500), np.linspace(0, 1, 700)); Y = -20 + 170 * Y ** 2.2; X = X * (Y + 28) * .9; Z = .10 * vnoise(X + 500, Y + 500, 1, 2.2) + .03 * vnoise(X + 500, Y + 500, 2, .5) + 1.5 * vnoise(X + 500, Y + 500, 3, 30) * np.clip((np.hypot(X, Y) - 12) / 30, 0, 1); ix = np.arange(350000).reshape(700, 500)
mesh_obj('ground', np.stack([X, Y, Z], -1).reshape(-1, 3), np.stack([ix[:-1, :-1], ix[:-1, 1:], ix[1:, 1:], ix[1:, :-1]], -1).reshape(-1, 4), m)
# oil drums, thrown on ballistic arcs with bounces
md, nt, b = mat('drum'); L = nt.links.new; b.inputs['Metallic'].default_value = .55; oi = node(nt, 'ShaderNodeObjectInfo'); base = ramp(nt, oi.outputs['Random'], [(0, (.32, .025, .015)), (.45, (.035, .10, .20)), (.8, (.40, .23, .02))]); mx = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(ramp(nt, noise(nt, 4, 11, .72), [(.50, 0.), (.56, 1.)]), mx.inputs[0]); L(base, mx.inputs[6]); mx.inputs[7].default_value = (.10, .040, .018, 1); L(mx.outputs[2], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .42; bump(nt, b, noise(nt, 5, 6), .5, .03)
pr = [(.001, .012), (.272, .012), (.280, 0), (.292, .004), (.292, .016), (.285, .024), (.285, .27), (.296, .285), (.296, .305), (.285, .32), (.285, .56), (.296, .575), (.296, .595), (.285, .61), (.285, .856), (.292, .864), (.292, .876), (.280, .88), (.272, .868), (.001, .868)]; S_ = 64; a = np.arange(S_) / S_ * 2 * np.pi
dv = np.vstack([np.stack([r * np.cos(a), r * np.sin(a), np.full(S_, z - .44)], 1) for r, z in pr]); df = [[i * S_ + j, i * S_ + (j + 1) % S_, (i + 1) * S_ + (j + 1) % S_, (i + 1) * S_ + j] for i in range(len(pr) - 1) for j in range(S_)]
def throw(o, p, v, w, rad, t0):
    """Integrate a bouncing arc (g = 9.8, slowed 2x for the lens) and key it."""
    p, v, g = np.array(p, float), np.array(v, float), 9.8; q = np.array(o.rotation_euler)
    for f in range(-1, N + 3):
        if f >= t0:
            for _ in range(4): 
                dt = .5 / 24 / 4; v[2] -= g * dt; p += v * dt; q = q + w * dt
                if p[2] < rad and v[2] < 0: p[2] = rad; v = v * [.6, .6, -.32]; w = w * .55
                if abs(v[2]) < .3 and p[2] <= rad + .01: v *= .97; w *= .94
        o.location = p; o.rotation_euler = q; o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_euler', frame=f)
for i, (x, y) in enumerate([(-.65, 0), (0, .1), (.65, -.05), (-.3, .62), (.35, .66), (1.3, .4), (-1.35, .3)]):
    o = mesh_obj('drum', dv, df, md); o.rotation_euler = (0, 0, rng.uniform(0, 6)); d = np.array([x, y - .3]) + rng.normal(0, .15, 2); d /= np.linalg.norm(d); throw(o, (x, y, .46), [*(d * rng.uniform(3, 6.5)), rng.uniform(5, 11)], rng.normal(0, 6, 3), .32, T0 + rng.integers(0, 3))
iv, if_ = ico(1); hot = emission('ember', (1, .30, .05), 26); 
for i in range(420):
    e = i % 2; s = rng.lognormal(math.log(.012 if e else .035), .5); o = mesh_obj('bit', iv * s * rng.uniform(.4, 1.5, 3), if_, hot if e else m, smooth=False); a_ = rng.uniform(0, 6.28); sp_ = rng.uniform(2, 13); el = rng.uniform(.25, 1.45); throw(o, (rng.normal(0, .5), rng.normal(.2, .4), .6), [sp_ * math.cos(a_) * math.cos(el), sp_ * math.sin(a_) * math.cos(el), sp_ * 1.15 * math.sin(el)], rng.normal(0, 9, 3), .03, T0 + 1); o.hide_render = True; step(o, 'hide_render', [(0, True), (T0 + 1, False)])
# ------------------------------------------------------------- simulation
import firesim
FD = os.path.abspath(A.out).rstrip('/') + f'_fire{RES}'
if not os.path.exists(FD + '/done'): print(f'Simulating fire, {RES} cells wide ...', flush=True); t = time.time(); firesim.simulate(FD, N, RES, 13., (-6.5, -6.2, 0.), T0); open(FD + '/done', 'w').close(); print(f'done in {time.time()-t:.0f}s')
vol = bpy.data.volumes.new('fire'); vol.filepath = FD + '/fire_0001.vdb'; vol.is_sequence = True; vol.frame_start = 1; vol.frame_duration = N; vol.frame_offset = 0; D = link(bpy.data.objects.new('fire', vol))
mv = bpy.data.materials.new('fire'); mv.use_nodes = True; nt = mv.node_tree; nt.nodes.clear(); L = nt.links.new; o = node(nt, 'ShaderNodeOutputMaterial'); pv = node(nt, 'ShaderNodeVolumePrincipled'); L(pv.outputs[0], o.inputs['Volume']); D.data.materials.append(mv)
att = lambda n: node(nt, 'ShaderNodeAttribute', attribute_name=n).outputs['Fac']; pv.inputs['Color'].default_value = (.36, .33, .31, 1); pv.inputs['Density Attribute'].default_value = ''; pv.inputs['Anisotropy'].default_value = .2

# sub-grid billows: fractal noise whose coordinates expand and climb with the fireball, eating into soot and flame
tc = node(nt, 'ShaderNodeTexCoord'); mp = node(nt, 'ShaderNodeMapping', vector_type='TEXTURE'); L(tc.outputs['Object'], mp.inputs[0])
for f in range(T0 - 1, N + 3, 2):
    g_ = 1 + 1.5 * (1 - math.exp(-(f - T0) / 13)); mp.inputs['Scale'].default_value = (g_, g_, g_); mp.inputs['Location'].default_value = (0, 0, .032 * max(f - T0, 0)); mp.inputs['Scale'].keyframe_insert('default_value', frame=f); mp.inputs['Location'].keyframe_insert('default_value', frame=f)
nn = node(nt, 'ShaderNodeTexNoise'); nn.inputs['Scale'].default_value = 3.4; nn.inputs['Detail'].default_value = 7; nn.inputs['Roughness'].default_value = .60; nn.inputs['Distortion'].default_value = .35; L(mp.outputs[0], nn.inputs['Vector'])
bil = fmath(nt, 'MULTIPLY', fmath(nt, 'ABSOLUTE', fmath(nt, 'SUBTRACT', nn.outputs[0], .5)), 4.)                 # 0 in the creases, ~1 on the lobes
den = fmath(nt, 'MAXIMUM', fmath(nt, 'SUBTRACT', att('density'), fmath(nt, 'MULTIPLY', bil, .55)), 0.); L(fmath(nt, 'MULTIPLY', den, 8.), pv.inputs['Density'])
fl_ = fmath(nt, 'MULTIPLY', att('flame'), fmath(nt, 'SUBTRACT', 1.12, fmath(nt, 'MULTIPLY', bil, .62)))
L(ramp(nt, fl_, [(.0, (.55, .03, .002)), (.35, (1, .13, .012)), (.75, (1, .34, .06)), (1, (1, .62, .24))]), pv.inputs['Emission Color']); L(fmath(nt, 'MULTIPLY', fmath(nt, 'POWER', fmath(nt, 'MAXIMUM', fl_, 0.), 3.2), 40.), pv.inputs['Emission Strength'])
fl2 = bpy.data.lights.new('flash', 'POINT'); fl2.color = (1, .52, .20); fl2.shadow_soft_size = 1.2; fo = link(bpy.data.objects.new('flash', fl2)); fo.location = (0, .2, 2.2); fo.visible_camera = False
for f in range(-1, N + 3): fl2.energy = 0 if f < T0 else 45000 * math.exp(-(f - T0) / 9) * smooth(T0 - 1, T0 + 2, f) + 4000 * math.exp(-(f - T0) / 40); fl2.keyframe_insert('energy', frame=f)
cam = camera(32, 2.8)
for f in range(-1, N + 3):
    k = 0 if f < T0 + 3 else .10 * math.exp(-(f - T0 - 3) / 9); e = f / N; shoot(cam, f, (1.6 - .5 * e, -15.2 + .8 * e, .85 + .1 * e), (.1 + rng.normal(0, k), 0, 2.1 + 1.9 * smooth(T0, T0 + 40, f) + rng.normal(0, k)), (0, 0, 1), .03)
sc.cycles.volume_max_steps = 512
go(expo=.0, bounces=(5, 2, 2, 1))
