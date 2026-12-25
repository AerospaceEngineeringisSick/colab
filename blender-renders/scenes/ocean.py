"""Open Atlantic swell, lens almost in the water, sun going down. 1 unit = 1 m."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


EL, AZ = 5.5, 7
dusk(EL, AZ, [(0, (.62, .30, .16)), (.22, (.40, .25, .22)), (.45, (.16, .19, .28)), (1, (.035, .075, .17))], (1, .46, .16), disc=260, clouds=.85, strength=1.)
sun(EL, AZ, 2.6, (1, .55, .25))
m, nt, b = mat('sea'); b.inputs['IOR'].default_value = 1.333; b.inputs['Roughness'].default_value = .045
T = node(nt, 'ShaderNodeValue'); T.outputs[0].default_value = 0; T.outputs[0].keyframe_insert('default_value', frame=0); T.outputs[0].default_value = N / 24; T.outputs[0].keyframe_insert('default_value', frame=N); linear(nt)
def chop(scale, sp, det):
    tc = node(nt, 'ShaderNodeTexCoord'); n = node(nt, 'ShaderNodeTexNoise', noise_dimensions='4D'); nt.links.new(tc.outputs['Object'], n.inputs['Vector']); nt.links.new(fmath(nt, 'MULTIPLY', T.outputs[0], sp), n.inputs['W'])
    n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = det; return n.outputs[0]
bump(nt, b, chop(14, 1.7, 4), .35, .012, bump(nt, b, chop(3.2, .8, 5), .5, .06))
fo = node(nt, 'ShaderNodeAttribute', attribute_name='foam'); brk = ramp(nt, noise(nt, 5, 10, .7), [(.40, 0.), (.62, 1.)])
fm = fmath(nt, 'MULTIPLY', ramp(nt, fo.outputs['Fac'], [(.02, 0.), (.55, 1.)]), brk, True)
geo = node(nt, 'ShaderNodeNewGeometry'); z = node(nt, 'ShaderNodeSeparateXYZ'); nt.links.new(geo.outputs['Position'], z.inputs[0])
body = ramp(nt, fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', z.outputs[2], .32), .45), [(.25, (.002, .009, .014)), (.6, (.005, .030, .035)), (1, (.018, .105, .095))])   # light glowing through the crests
mx = node(nt, 'ShaderNodeMix', data_type='RGBA'); nt.links.new(fm, mx.inputs[0]); nt.links.new(body, mx.inputs[6]); mx.inputs[7].default_value = (.72, .77, .80, 1); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
nt.links.new(fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', fm, .6), .045), b.inputs['Roughness'])
me = bpy.data.meshes.new('sea'); me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)]); me.materials.append(m); ob = link(bpy.data.objects.new('sea', me))
o = ob.modifiers.new('ocean', 'OCEAN'); o.geometry_mode = 'GENERATE'; o.repeat_x = 5; o.repeat_y = 7; o.spatial_size = 90; o.size = 1
o.viewport_resolution = o.resolution = 17; o.wave_scale = 2.7; o.choppiness = 1.15; o.wind_velocity = 13; o.wave_scale_min = .02; o.wave_alignment = .35; o.wave_direction = math.radians(60); o.depth = 200; o.random_seed = 5
o.use_normals = False; o.use_foam = True; o.foam_layer_name = 'foam'; o.foam_coverage = .32
o.time = 2; o.keyframe_insert('time', frame=0); o.time = 2 + N / 24 * .9; o.keyframe_insert('time', frame=N); linear(ob)
ob.location = (-200, -45, 0); me.polygons.foreach_set('use_smooth', [True]); 
far = mesh_obj('horizon', [(-9000, 500, -.6), (9000, 500, -.6), (9000, 9000, -.6), (-9000, 9000, -.6)], [(0, 1, 2, 3)], m)
cam = camera(35, 4)
# ride the swell: sample the water height below the lens
def water(f, x, y):
    sc.frame_set(f); e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); d = e.data; v = np.empty(len(d.vertices) * 3, 'f4'); d.vertices.foreach_get('co', v); v = v.reshape(-1, 3) + np.array(ob.location, 'f4')
    k = (abs(v[:, 0] - x) < 1.3) & (abs(v[:, 1] - y) < 1.3); return float(v[k, 2].max()) if k.any() else 0.
ks = list(range(0, N + 1, 12)); hs = np.array([water(f, 0, 0) for f in ks]); hs = gaussian_filter(hs, .8, mode='nearest')
for f in range(-1, N + 3):
    h = float(np.interp(f, ks, hs)); h = float(sum(np.interp(f + k, ks, hs) for k in range(-8, 9)) / 17); shoot(cam, f, (.004 * f, .012 * f, h + .75), (3.2, 40, h * .55 + 2.2), (1, 14, 0), .035)
go(expo=-.15, bounces=(5, 2, 4, 2))
