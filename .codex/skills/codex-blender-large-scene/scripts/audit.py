"""Blender background inspection. Writes a report and optional studio tests. Never saves the scene."""
import argparse,bpy as b,json,math,numpy as np,sys
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
def sample(mesh,xform):
 uv=mesh.uv_layers.active
 if not uv or len(mesh.loop_triangles)==0:return None
 ts=mesh.loop_triangles
 step=max(1,math.ceil(len(ts)/4500))
 mat=np.array(xform.to_3x3(),dtype=float)
 t=[ts[i] for i in range(0,len(ts),step)]
 p=np.array([[mesh.vertices[v].co[:] for v in a.vertices] for a in t])@mat.T
 z=np.array([[uv.data[v].uv[:] for v in a.loops] for a in t])
 e=p[:,1:]-p[:,:1];q=z[:,1:]-z[:,:1]
 area=np.linalg.norm(np.cross(e[:,0],e[:,1]),axis=1)
 a=np.abs(np.linalg.det(q));valid=(area>1e-15)&(a>1e-14)&np.isfinite(a+area)
 out={'tested':len(t),'collapsed_uv':int(((a<=1e-14)&(area>1e-15)).sum()),'degenerate_geo':int((area<=1e-15).sum())}
 if valid.any():
  jac=np.linalg.inv(q[valid])@e[valid]
  sv=np.linalg.svd(jac,compute_uv=False)
  ratio=sv[:,0]/np.maximum(sv[:,1],1.e-14)
  order=ratio.argsort()[::-1][:6];indices=np.flatnonzero(valid)[order]
  pct=np.percentile(ratio,[50,95]);dens=np.sqrt(a[valid]/area[valid]);lo,hi=np.percentile(dens,[5,95])
  out.update(median=round(float(pct[0]),3),p95=round(float(pct[1]),3),density_p95_over_p05=round(float(hi/lo),3),worst_faces=[[int(t[j].polygon_index),round(float(ratio[k]),2)] for k,j in zip(order,indices)])
 return out
def studio(s,objects,d,width):
 pts=[o.matrix_world@Vector(v) for o in objects for v in o.bound_box]
 if not pts:raise ValueError('No mesh to inspect')
 lo=Vector(min(v[i] for v in pts) for i in range(3));hi=Vector(max(v[i] for v in pts) for i in range(3))
 mid=(lo+hi)/2;r=max(.001,(hi-lo).length)
 for o in s.objects:
  if o.type=='LIGHT':o.hide_render=True
 def add(kind,name,vec):
  data=b.data.cameras.new(name) if kind=='CAMERA' else b.data.lights.new(name,'AREA')
  o=b.data.objects.new(name,data);s.collection.objects.link(o)
  o.location=mid+Vector(vec)*r;o.rotation_euler=(mid-o.location).to_track_quat('-Z','Y').to_euler()
  return o
 cam=add('CAMERA','Audit camera',(1,-2,.6));s.camera=cam
 cam.data.type='ORTHO';cam.data.clip_start=r*.001;cam.data.clip_end=r*20
 for j,(v,e) in enumerate([((-1.3,-1.5,1.8),78),((1.65,1,1.2),92),((.8,-.3,.1),10)]):
  l=add('LIGHT','Softbox '+str(j),v);l.data.energy=e*r*r;l.data.size=r*1.5
 s.world=b.data.worlds.new('Neutral');s.world.color=(.27,.27,.27)
 s.render.resolution_x=s.render.resolution_y=width;s.render.resolution_percentage=100
 s.render.engine='CYCLES';s.cycles.samples=4;s.cycles.max_bounces=2;s.cycles.use_denoising=True
 s.render.image_settings.file_format='PNG';s.render.use_compositing=False
 s.view_settings.view_transform='AgX'
 for name,vec in [('front',(0,-2,.04)),('angle',(1.2,-1.8,.69)),('back',(-1,1.7,.52)),('checker',(1.2,-1.8,.69))]:
  if name=='checker':
   ma=b.data.materials.new('UV checker');ma.use_nodes=True;nt=ma.node_tree
   checker=nt.nodes.new('ShaderNodeTexChecker');checker.inputs['Scale'].default_value=44
   tex=nt.nodes.new('ShaderNodeTexCoord')
   nt.links.new(tex.outputs['UV'],checker.inputs['Vector'])
   nt.links.new(checker.outputs[0],next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'])
   for o in objects:
    if not o.data.materials:o.data.materials.append(ma)
    for sl in o.material_slots:sl.material=ma
  cam.location=mid+Vector(vec)*r;cam.rotation_euler=(mid-cam.location).to_track_quat('-Z','Y').to_euler()
  b.context.view_layer.update()
  corners=[cam.matrix_world.inverted()@v for v in pts]
  cam.data.ortho_scale=2.22*max(abs(v[k]) for k in (0,1) for v in corners)
  s.render.filepath=str(d/(name+'.png'));b.ops.render.render(write_still=True)
def main():
 a=argparse.ArgumentParser();a.add_argument('--glb',type=Path);a.add_argument('--out',type=Path,required=True);a.add_argument('--views',action='store_true');a.add_argument('--width',type=int,default=960)
 p=a.parse_args(sys.argv[sys.argv.index('--')+1:])
 if not b.app.background or (p.glb and b.data.filepath) or (p.views and not p.glb):raise ValueError('Use a new background session. Studio views are for GLB only.')
 if p.glb:
  b.ops.wm.read_factory_settings(use_empty=True)
  if 'FINISHED' not in b.ops.import_scene.gltf(filepath=str(p.glb.resolve())):raise ValueError('Cannot import GLB')
 elif not b.data.filepath:raise ValueError('Open a scene or pass --glb')
 d=p.out.resolve();d.mkdir(parents=True,exist_ok=False);s=b.context.scene;cam=s.camera;b.context.view_layer.update()
 meshes=[o for o in s.objects if o.type=='MESH' and not o.hide_render]
 report={'name':p.glb.name if p.glb else Path(b.data.filepath).name,'camera':None,'objects':[],'missing_images':[]}
 if cam:report['camera']={'name':cam.name,'lens':cam.data.lens,'dof':cam.data.dof.use_dof,'focus':getattr(cam.data.dof.focus_object,'name',None),'fstop':cam.data.dof.aperture_fstop,'size':[s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage]}
 for img in b.data.images:
  if img.source=='FILE' and not img.packed_file and not Path(b.path.abspath(img.filepath,library=img.library)).is_file():report['missing_images'].append(img.name)
 cache={}
 for o in meshes:
  me=o.data
  key=(me.as_pointer(),tuple(round(v/max(o.dimensions.length,1e-16),6) for v in o.matrix_world.to_scale()))
  if key not in cache:cache[key]=sample(me,o.matrix_world)
  uv=cache[key]
  item=dict(name=o.name,faces=len(me.polygons),materials=[getattr(sl.material,'name',None) for sl in o.material_slots],uv=uv)
  if cam:
   v=world_to_camera_view(s,cam,o.matrix_world@(sum((Vector(v) for v in o.bound_box),Vector())/8))
   item['screen_center']=[round(v.x,4),round(1-v.y,4),round(v.z,3)]
  report['objects'].append(item)
 (d/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 print('AUDIT',len(meshes),'meshes',len(report['missing_images']),'missing images',flush=True)
 if not meshes:raise ValueError('No mesh to inspect')
 if p.views:studio(s,meshes,d,p.width)
if __name__=='__main__':main()
