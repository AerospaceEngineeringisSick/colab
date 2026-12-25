"""Shared toolkit: arguments, mesh/material helpers, skies, camera, and the render loop."""
import bpy, bmesh, json, math, os, sys, time, argparse
import numpy as np
from mathutils import Vector, Matrix
from scipy.ndimage import gaussian_filter, map_coordinates

LEN = dict(corridor=228, rov=228, blast=96)             # clip lengths that differ from 5 s
N = LEN.get(os.path.splitext(os.path.basename(sys.argv[0]))[0], 120)     # frames, 24 fps

ap = argparse.ArgumentParser()
ap.add_argument('--out', default='frames'); ap.add_argument('--res', default='1920x1080')
ap.add_argument('--spp', type=int, default=128)
ap.add_argument('--start', type=int, default=1); ap.add_argument('--end', type=int, default=N)
ap.add_argument('--step', type=int, default=1)
ap.add_argument('--gpu', default='', help='HIP (AMD), OPTIX, CUDA, METAL or ONEAPI; empty = CPU')
ap.add_argument('--save-blend', default='', help='save the scene for the Blender UI and exit')
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24; sc.frame_start = 1; sc.frame_end = N

# ------------------------------------------------------------------ helpers
def link(ob, parent=None):
    sc.collection.objects.link(ob)
    if parent: ob.parent = parent
    return ob

def mesh_obj(name, v, f, mat, parent=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist() if isinstance(f, np.ndarray) else f)
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.materials.append(mat); me.update()
    return link(bpy.data.objects.new(name, me), parent)

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); o.location = loc
    return link(o, parent)

def mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    return m, nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')

def node(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        if k.startswith('i_'): n.inputs[k[2:].replace('_', ' ')].default_value = v
        else: setattr(n, k, v)
    return n

def noise(nt, scale, detail=4, rough=.55, coord='Object'):
    tc = node(nt, 'ShaderNodeTexCoord'); n = node(nt, 'ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    nt.links.new(tc.outputs[coord], n.inputs['Vector']); return n.outputs[0]

def ramp(nt, src, stops):
    r = node(nt, 'ShaderNodeValToRGB'); e = r.color_ramp.elements
    while len(e) < len(stops): e.new(.5)
    for el, (p, c) in zip(e, stops):
        el.position = p; el.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
    nt.links.new(src, r.inputs[0]); return r.outputs[0]

def bump(nt, bsdf, src, strength, dist, prev=None):
    b = node(nt, 'ShaderNodeBump'); b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = dist
    nt.links.new(src, b.inputs['Height'])
    if prev: nt.links.new(prev, b.inputs['Normal'])
    nt.links.new(b.outputs[0], bsdf.inputs['Normal']); return b.outputs[0]

def emission(name, col, strength, sample=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = node(nt, 'ShaderNodeEmission'); o = node(nt, 'ShaderNodeOutputMaterial')
    e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0])
    m.cycles.emission_sampling = 'AUTO' if sample else 'NONE'
    return m

def ico(sub):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    v = np.array([p.co[:] for p in bm.verts]); f = np.array([[q.index for q in p.verts] for p in bm.faces])
    bm.free(); return v, f

def tube(pts, rad, seg=8):
    """Swept tube along a polyline; rad scalar or per-point."""
    P = np.asarray(pts, float); n = len(P); rad = np.broadcast_to(rad, n)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    u = np.cross(T[0], [.13, .31, .94]); u /= np.linalg.norm(u); V = []
    for i in range(n):
        u = u - T[i] * u.dot(T[i]); u /= np.linalg.norm(u); w = np.cross(T[i], u)
        a = np.arange(seg) / seg * 2 * np.pi
        V.append(P[i] + rad[i] * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
    F = [[i*seg+j, i*seg+(j+1) % seg, (i+1)*seg+(j+1) % seg, (i+1)*seg+j] for i in range(n-1) for j in range(seg)]
    F += [list(range(seg))[::-1], [(n-1)*seg+j for j in range(seg)]]
    return np.vstack(V), F

def join(parts):
    V, F, o = [], [], 0
    for v, f in parts:
        V.append(v); F += [[i + o for i in q] for q in (f.tolist() if isinstance(f, np.ndarray) else f)]; o += len(v)
    return np.vstack(V), F

def wob(t, seed, base=1.):
    r = np.random.default_rng(seed)
    return sum(r.normal() / (k + 1) * math.sin(2 * math.pi * base * (k + 1) * t * r.uniform(.8, 1.2) + r.uniform(0, 6.28)) for k in range(4))

def spline(ctrl, n):
    from scipy.interpolate import CubicSpline
    c = np.array(ctrl, float); return CubicSpline(np.linspace(0, 1, len(c)), c)(np.linspace(0, 1, n))


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t)

def glass(name, ior=1.333, col=(1, 1, 1), rough=0.):
    m, nt, b = mat(name)
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Transmission Weight'].default_value = 1
    b.inputs['IOR'].default_value = ior; b.inputs['Roughness'].default_value = rough
    return m

def linear(ob):
    """Linear interpolation on every key of an ID (layered-action safe)."""
    ad = ob.animation_data
    for la in ad.action.layers:
        for st in la.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points: k.interpolation = 'LINEAR'

def vnoise(x, y, seed, scale):
    """Smooth tileable 2-D value noise in about [-1, 1]."""
    g = np.random.default_rng(seed).uniform(-1, 1, (256, 256))
    x, y = np.broadcast_arrays(x, y); c = [np.mod(np.atleast_1d(k) / scale, 256) for k in (x, y)]
    return map_coordinates(g, c, order=3, mode='grid-wrap').reshape(x.shape)

def vmath(nt, op, a, b):
    n = node(nt, 'ShaderNodeVectorMath', operation=op); nt.links.new(a, n.inputs[0])
    if isinstance(b, tuple): n.inputs[1].default_value = b
    else: nt.links.new(b, n.inputs[1])
    return n.outputs[0]

def fmath(nt, op, a, b=None, clamp=False):
    n = node(nt, 'ShaderNodeMath', operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): n.inputs[i].default_value = v
        else: nt.links.new(v, n.inputs[i])
    return n.outputs[0]

def world():
    wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree; nt.nodes.clear()
    bg = node(nt, 'ShaderNodeBackground'); o = node(nt, 'ShaderNodeOutputWorld'); nt.links.new(bg.outputs[0], o.inputs[0])
    return nt, bg

def hdri(name, rot, tint=(1, 1, 1), strength=1., clip=None):
    """One of the photographed skies bundled with Blender (city, courtyard, forest, interior, night, sunrise, sunset)."""
    nt, bg = world(); env = node(nt, 'ShaderNodeTexEnvironment', interpolation='Cubic')
    env.image = bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'), f'datafiles/studiolights/world/{name}.exr'))
    tc = node(nt, 'ShaderNodeTexCoord'); mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, math.radians(rot))
    nt.links.new(tc.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], env.inputs[0]); c = env.outputs[0]
    if clip: c = vmath(nt, 'MINIMUM', c, clip)
    nt.links.new(vmath(nt, 'MULTIPLY', c, tint), bg.inputs[0]); bg.inputs[1].default_value = strength

def sun(elev, azim, strength, col, size=.53):
    """Sun lamp shining from azimuth (degrees, 0 = +Y, clockwise)."""
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = strength; l.color = col; l.angle = math.radians(size)
    o = link(bpy.data.objects.new('sun', l)); e, a = math.radians(elev), math.radians(azim)
    o.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))).to_track_quat('Z', 'Y').to_euler(); return o

def dusk(elev, azim, stops, glow, disc=0., clouds=0., strength=1.):
    """Painted sky: vertical gradient + sun glow (+ sun disc) + streaky lit clouds."""
    nt, bg = world(); e, a = math.radians(elev), math.radians(azim); d = (math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))
    tc = node(nt, 'ShaderNodeTexCoord'); g = tc.outputs['Generated']; sp = node(nt, 'ShaderNodeSeparateXYZ'); nt.links.new(g, sp.inputs[0])
    c = ramp(nt, fmath(nt, 'POWER', fmath(nt, 'MAXIMUM', sp.outputs[2], 0.), .5), stops)
    dt = node(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT'); nt.links.new(g, dt.inputs[0]); dt.inputs[1].default_value = d; dt = fmath(nt, 'MAXIMUM', dt.outputs['Value'], 0.)
    def lobe(p, col):
        n = node(nt, 'ShaderNodeVectorMath', operation='SCALE'); n.inputs[0].default_value = col; nt.links.new(fmath(nt, 'POWER', dt, float(p)), n.inputs['Scale']); return n.outputs[0]
    if clouds:
        z = fmath(nt, 'ADD', fmath(nt, 'MAXIMUM', sp.outputs[2], 0.), .07); cb = node(nt, 'ShaderNodeCombineXYZ')
        nt.links.new(fmath(nt, 'DIVIDE', sp.outputs[0], z), cb.inputs[0]); nt.links.new(fmath(nt, 'MULTIPLY', fmath(nt, 'DIVIDE', sp.outputs[1], z), 1.6), cb.inputs[1])
        t = node(nt, 'ShaderNodeTexNoise'); t.inputs['Scale'].default_value = .55; t.inputs['Detail'].default_value = 9; t.inputs['Roughness'].default_value = .58; t.inputs['Distortion'].default_value = .5; nt.links.new(cb.outputs[0], t.inputs['Vector'])
        m = fmath(nt, 'MULTIPLY', ramp(nt, t.outputs[0], [(.47, 0.), (.72, 1.)]), clouds)
        lit = vmath(nt, 'ADD', lobe(5, tuple(1.5 * k for k in glow)), (.16, .13, .17)); mx = node(nt, 'ShaderNodeMix', data_type='RGBA')
        nt.links.new(m, mx.inputs[0]); nt.links.new(c, mx.inputs[6]); nt.links.new(lit, mx.inputs[7]); c = mx.outputs[2]
    c = vmath(nt, 'ADD', c, lobe(14, tuple(.55 * k for k in glow))); c = vmath(nt, 'ADD', c, lobe(260, tuple(1.8 * k for k in glow)))
    if disc: c = vmath(nt, 'ADD', c, lobe(60000, tuple(disc * k for k in glow)))
    nt.links.new(c, bg.inputs[0]); bg.inputs[1].default_value = strength

def camera(lens, fstop, scale=1., clip=(.02, 5000)):
    """scale = metres per Blender unit, so fstop is the real-world one."""
    c = bpy.data.cameras.new('cam'); c.lens = lens; c.clip_start, c.clip_end = clip
    c.dof.use_dof = True; c.dof.aperture_blades = 9; c.dof.aperture_fstop = fstop * scale
    o = link(bpy.data.objects.new('cam', c)); o.rotation_mode = 'QUATERNION'; sc.camera = o; return o

def shoot(cam, f, loc, tgt, focus=None, shake=0.):
    """Key the camera on frame f with a little handheld drift; focus is a point."""
    t = f / N; loc = Vector(loc) + Vector([shake * wob(t, 90 + i, 2.) for i in range(3)]); tgt = Vector(tgt) + Vector([shake * .7 * wob(t, 95 + i, 2.3) for i in range(3)])
    q = (tgt - loc).to_track_quat('-Z', 'Y'); cam.location = loc; cam.rotation_quaternion = q
    cam.data.dof.focus_distance = (Vector(focus if focus is not None else tgt) - loc).dot(q @ Vector((0, 0, -1)))
    cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_quaternion', frame=f); cam.data.dof.keyframe_insert('focus_distance', frame=f)

def fog(lo, hi, density, col, absorb=0., acol=(1, 1, 1), aniso=.4):
    lo, hi = np.array(lo, float), np.array(hi, float); m = bpy.data.materials.new('fog'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    v = node(nt, 'ShaderNodeVolumeScatter'); v.inputs['Color'].default_value = (*col, 1); v.inputs['Density'].default_value = density; v.inputs['Anisotropy'].default_value = aniso
    a = node(nt, 'ShaderNodeVolumeAbsorption'); a.inputs['Color'].default_value = (*acol, 1); a.inputs['Density'].default_value = absorb
    s = node(nt, 'ShaderNodeAddShader'); o = node(nt, 'ShaderNodeOutputMaterial'); nt.links.new(v.outputs[0], s.inputs[0]); nt.links.new(a.outputs[0], s.inputs[1]); nt.links.new(s.outputs[0], o.inputs['Volume'])
    return mesh_obj('fog', BV * (hi - lo) + lo, BF, m, smooth=False)

BV = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
BF = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)]

def step(ob, path, keys):
    """Hard-cut keyframes: [(frame, value), ...] with constant interpolation."""
    for f, v in keys: setattr(ob, path, v); ob.keyframe_insert(path, frame=f)
    for la in ob.animation_data.action.layers:
        for st in la.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    if fc.data_path == path:
                        for k in fc.keyframe_points: k.interpolation = 'CONSTANT'

def spot(parent, power, col, angle, loc=(0, 0, 0), size=.02, blend=.6):
    l = bpy.data.lights.new('spot', 'SPOT'); l.energy = power; l.color = col; l.spot_size = math.radians(angle); l.spot_blend = blend; l.shadow_soft_size = size
    o = link(bpy.data.objects.new('spot', l), parent); o.location = loc; return o

def go(expo=0., look=None, bounces=(7, 2, 3, 6), caustics=False, blur=.5):
    sc.render.engine = 'CYCLES'; c = sc.cycles
    if A.gpu:
        pf = bpy.context.preferences.addons['cycles'].preferences; devs = []
        try: pf.compute_device_type = A.gpu; pf.get_devices(); devs = [d for d in pf.devices if d.type == A.gpu]
        except TypeError as e: print(e)
        if not devs: sys.exit(f'No {A.gpu} device found. AMD on Linux needs the HIP runtime (libamdhip64) from your distro. Leave out --gpu to use the CPU.')
        for d in pf.devices: d.use = d.type == A.gpu
        c.device = 'GPU'; print('GPU:', ', '.join(d.name for d in devs), flush=True)
    sc.render.resolution_x, sc.render.resolution_y = map(int, A.res.split('x')); sc.render.resolution_percentage = 100
    c.samples = A.spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .04 if A.spp < 64 else .015
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_prefilter = 'ACCURATE'
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = bounces; c.transparent_max_bounces = 16
    c.caustics_reflective = False; c.caustics_refractive = caustics; c.sample_clamp_indirect = 25 if caustics else 6; c.sample_clamp_direct = 60; c.blur_glossy = .5
    sc.render.use_motion_blur = blur > 0; sc.render.motion_blur_shutter = blur or .5; sc.render.use_persistent_data = True
    sc.view_settings.view_transform = 'AgX'
    im = sc.render.image_settings; im.file_format = 'OPEN_EXR'; im.color_depth = '16'; im.color_mode = 'RGB'
    if A.save_blend: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A.save_blend), compress=True); return
    out = os.path.abspath(A.out); os.makedirs(out, exist_ok=True); json.dump(dict(look or {}, expo=expo, frames=N), open(out + '/look.json', 'w'))
    for f in range(A.start, A.end + 1, A.step):
        p = f'{out}/{f:04d}.exr'; tmp = f'{out}/part_{f:04d}.exr'
        if os.path.exists(p): continue
        t0 = time.time(); sc.frame_set(f); sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); os.replace(tmp, p)
        print(f'FRAME {f}/{A.end} {time.time()-t0:.1f}s', flush=True)
