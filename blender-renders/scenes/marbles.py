"""Glass marbles dropped on an oak table; real rigid-body physics. 1 unit = 1 dm."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


rng = np.random.default_rng(9)
hdri('interior', 60, (1, .97, .92), .55, (8, 8, 8))
# --- oiled oak planks
m, nt, b = mat('oak'); L = nt.links.new; tc = node(nt, 'ShaderNodeTexCoord'); ri = node(nt, 'ShaderNodeObjectInfo')
off = node(nt, 'ShaderNodeVectorMath', operation='SCALE'); off.inputs[0].default_value = (7, 31, 13); L(ri.outputs['Random'], off.inputs['Scale']); base = vmath(nt, 'ADD', tc.outputs['Object'], off.outputs[0])
def tex(vec, stretch, scale, det, dist=0., rough=.6):
    mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; L(vec, mp.inputs[0]); n = node(nt, 'ShaderNodeTexNoise'); L(mp.outputs[0], n.inputs['Vector'])
    for k, v in (('Scale', scale), ('Detail', det), ('Distortion', dist), ('Roughness', rough)): n.inputs[k].default_value = v
    return n.outputs[0]
broad = tex(base, (.10, 1, 1), 2.6, 4, .6); ring = fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', fmath(nt, 'SINE', fmath(nt, 'MULTIPLY', broad, 95.)), .5), .5); pore = tex(base, (.035, 1, 1), 62, 3, 0, .7); fine = tex(base, (.02, 1, 1), 150, 2)
mixv = fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', ring, .38), fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', broad, .45), fmath(nt, 'MULTIPLY', fine, .22)))
c = ramp(nt, mixv, [(.25, (.115, .050, .020)), (.52, (.235, .115, .050)), (.8, (.36, .195, .092))]); pr = ramp(nt, pore, [(.33, (.35, .30, .27)), (.45, (1., 1., 1.))]); tone = ramp(nt, ri.outputs['Random'], [(0, (.78, .76, .74)), (1, (1.15, 1.1, 1.05))])
L(vmath(nt, 'MULTIPLY', vmath(nt, 'MULTIPLY', c, pr), tone), b.inputs['Base Color']); L(ramp(nt, tex(base, (.4, 1, 1), 5, 8, 0, .7), [(.35, .26), (.7, .46)]), b.inputs['Roughness'])
bump(nt, b, pore, .35, .006, bump(nt, b, fine, .10, .004))
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(16, 1.28, .3), verts=bm.verts); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.014, segments=3, profile=.5, affect='EDGES'); pm = bpy.data.meshes.new('plank'); bm.to_mesh(pm); bm.free(); pm.materials.append(m); pm.polygons.foreach_set('use_smooth', [True] * len(pm.polygons))
for i in range(12): o = link(bpy.data.objects.new('plank', pm)); o.location = (rng.uniform(-3, 3), -3.9 + i * 1.284, -.15 + rng.normal(0, .0012))
# --- marbles: clear glass, coloured cat's-eye vanes, a few solid ones
RV = .085; iv, if_ = ico(5)
cols = [(.02, .22, .75), (.75, .05, .03), (.95, .50, .03), (.03, .45, .16), (.90, .88, .82), (.35, .06, .55), (.02, .50, .55)]
def vane(col, r):
    m, nt, b = mat('vane'); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = .35; P = []
    for k in range(3):
        U, V_ = np.meshgrid(np.linspace(-1, 1, 26), np.linspace(-1, 1, 9)); w = .50 * np.sqrt(np.clip(1 - (U / 1.02) ** 2, 0, 1)); a = k * math.pi / 3 + U * 1.25; s = V_ * w; bow = .10 * np.sin(V_ * 3) * w
        p = np.stack([U * .80, s * np.cos(a) - bow * np.sin(a), s * np.sin(a) + bow * np.cos(a)], -1).reshape(-1, 3) * r; ix = np.arange(9 * 26).reshape(9, 26); P.append((p, np.stack([ix[:-1, :-1], ix[:-1, 1:], ix[1:, 1:], ix[1:, :-1]], -1).reshape(-1, 4)))
    return join(P), m
G = [glass('g', 1.52, c, 0.) for c in ((1, 1, 1), (.93, .99, .96), (.45, .75, 1), (1, .62, .25), (.55, .95, .60))]
bpy.ops.rigidbody.world_add(); rw = sc.rigidbody_world; rw.point_cache.frame_start = 1; rw.point_cache.frame_end = 400; rw.substeps_per_frame = 40; rw.solver_iterations = 40; sc.gravity = (0, 0, -9.81 * 10 * .16)     # high-speed-camera slow motion
def rb(o, kind, shape, **kw):
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.rigidbody.object_add(type=kind); o.rigid_body.collision_shape = shape; o.rigid_body.use_margin = True; o.rigid_body.collision_margin = 0
    for k, v in kw.items(): setattr(o.rigid_body, k, v)
    o.select_set(False)
bv = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)], float); bf = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)]
fl = mesh_obj('floor', bv * [40, 40, 1], bf, m, smooth=False); fl.location = (0, 0, -.5); fl.hide_render = True; rb(fl, 'PASSIVE', 'BOX', restitution=.62, friction=.35)
MB = []
for i in range(34):
    r = RV * rng.choice([1, 1, 1, 1.22, .86]); rest = i < 9; g = G[0] if rng.random() < .6 else G[rng.integers(1, 5)]
    o = mesh_obj('marble', iv * r, if_, g); (v, f), vm_ = vane(cols[i % 7], r * .98)
    if g is G[0] or rng.random() < .3: mesh_obj('vane', v, f, vm_, o)
    if rest:
        while True:
            p = Vector((rng.uniform(-1.1, 1.1), rng.uniform(-.7, 1.6), r))
            if all((p - q.location).length > .3 for q, _ in MB): break
        o.location = p
    else: o.location = (rng.uniform(-.75, .55), rng.uniform(-.25, 1.0), .75 + (i - 9) * .115 + rng.uniform(0, .08))
    o.rotation_euler = rng.uniform(0, 6.28, 3); rb(o, 'ACTIVE', 'SPHERE', mass=.02, restitution=.62, friction=.3, linear_damping=.02, angular_damping=.08)
    MB.append((o, r))
sim = {}
for f in range(1, N + 6):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
    for o, _ in MB: sim.setdefault(o.name, []).append(o.evaluated_get(dg).matrix_world.copy())
sc.frame_set(1)
for o, _ in MB: bpy.context.view_layer.objects.active = o; o.select_set(True)
bpy.ops.rigidbody.objects_remove(); bpy.ops.rigidbody.world_remove()
for o, _ in MB:                                                                   # bake to keys: any frame renders on its own
    o.rotation_mode = 'QUATERNION'; pq = None
    for i, M_ in enumerate(sim[o.name]):
        q = M_.to_quaternion(); 
        if pq and pq.dot(q) < 0: q.negate()
        pq = q; o.location = M_.translation; o.rotation_quaternion = q; o.keyframe_insert('location', frame=i + 1); o.keyframe_insert('rotation_quaternion', frame=i + 1)
    linear(o)
# --- big soft window on the left, with mullions
E = emission('win', (1, .88, .74), 11, True); V, F = [], []
for ix in range(2):
    for iz in range(3): x, z = ix * 2.4, iz * 2.1; o = len(V); V += [(x, 0, z), (x + 2.2, 0, z), (x + 2.2, 0, z + 1.9), (x, 0, z + 1.9)]; F.append([o, o+1, o+2, o+3])
w = mesh_obj('window', np.array(V) - [2.3, 0, 3.1], F, E, smooth=False); w.location = (-6.5, 5.5, 4.6); w.rotation_euler = (-w.location).to_track_quat('Y', 'Z').to_euler()
cam = camera(75, 5.6, .1)
for f in range(-1, N + 3):
    e = smooth(0, N, f); shoot(cam, f, (.55 - .35 * e, -4.4 + .5 * e, 1.55 - .25 * e), (-.05, .25, .20), (-.05, .05, .1), .008)
go(expo=.1, bounces=(14, 4, 6, 12), caustics=True)
