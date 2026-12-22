import sys, numpy as np, bpy, math, os
from mathutils import Vector
def scene(V,F,path,view='side',col=None,res=(1600,900),frame=None,samples=24,clear=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me=bpy.data.meshes.new('m'); me.vertices.add(len(V)); me.vertices.foreach_set('co',V.astype(np.float32).ravel())
    n=len(F); me.loops.add(3*n); me.loops.foreach_set('vertex_index',F.astype(np.int32).ravel())
    me.polygons.add(n); me.polygons.foreach_set('loop_start',np.arange(0,3*n,3,dtype=np.int32))
    me.update(calc_edges=True); me.shade_smooth()
    o=bpy.data.objects.new('m',me); S=bpy.context.scene; S.collection.objects.link(o)
    mat=bpy.data.materials.new('a'); mat.use_nodes=True; b=mat.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=.62
    b.inputs['Base Color'].default_value=(.42,.41,.39,1)
    if col is not None:
        a=me.color_attributes.new('Col','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.c_[col,np.ones(len(col))].astype(np.float32).ravel())
        t=mat.node_tree.nodes.new('ShaderNodeVertexColor'); t.layer_name='Col'; mat.node_tree.links.new(t.outputs[0],b.inputs['Base Color'])
    me.materials.append(mat)
    lo,hi=(V.min(0),V.max(0)) if frame is None else map(np.array,frame); c=(lo+hi)/2; sz=hi-lo
    dirs={'side':(0,-1,.02),'right':(0,1,.02),'front':(-1,0,.03),'back':(1,0,.05),'top':(0,-.001,1),'q':(-.75,-1,.3),'q2':(.8,-1,.35),'under':(-.3,-.6,-.8)}
    d=Vector(dirs[view]).normalized(); cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; co=bpy.data.objects.new('c',cam); S.collection.objects.link(co)
    co.location=Vector(c)+d*sz.max()*4; co.rotation_euler=d.to_track_quat('Z','Y').to_euler(); cam.clip_end=sz.max()*20
    q=co.rotation_euler.to_matrix().inverted(); P=np.array([[x,y,z] for x in(lo[0],hi[0]) for y in(lo[1],hi[1]) for z in(lo[2],hi[2])])-c
    p=np.array([q@Vector(x) for x in P]); w=np.ptp(p[:,0]); h=np.ptp(p[:,1]); cam.ortho_scale=1.06*max(w,h*res[0]/res[1])*max(1,res[1]/res[0]); S.camera=co
    for loc,e,s in(((-.6,-1,1.2),3.4,.3),((.9,-.5,.4),1.1,1.),((.2,1,.8),1.6,.6)):
        l=bpy.data.lights.new('s','SUN'); l.energy=e; l.angle=s; lo_=bpy.data.objects.new('s',l); lv=Vector(loc)
        if view in('right',): lv.y*=-1
        if view=='under': lv.z*=-1
        lo_.rotation_euler=lv.to_track_quat('Z','Y').to_euler(); S.collection.objects.link(lo_)
    W=bpy.data.worlds.new('w'); S.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.8,.84,.9,1); W.node_tree.nodes['Background'].inputs[1].default_value=.35
    S.render.engine='CYCLES'; S.cycles.device='CPU'; S.cycles.samples=samples; S.cycles.use_denoising=True; S.cycles.max_bounces=3
    S.view_settings.view_transform='Standard'
    S.render.resolution_x,S.render.resolution_y=res; S.render.filepath=path; S.render.image_settings.color_mode='RGBA'; S.render.film_transparent=clear; bpy.ops.render.render(write_still=True)
    R=np.array(q); k=max(res)/cam.ortho_scale
    return lambda X:np.c_[res[0]/2,res[1]/2]+((np.atleast_2d(X)-c)@R.T)[:,:2]*[k,-k]          # model mm -> image px
