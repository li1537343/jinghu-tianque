"""Record the camera viewport and tracked 3D centers in a dedicated Blender GUI process."""
import bpy as b, json, argparse,sys,traceback,struct
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True)
parser.add_argument('--range',nargs=2,type=int,metavar=('START','END'),required=True)
parser.add_argument('--view',choices=['clay','texture','wire','lights'],default='clay')
parser.add_argument('--track',action='append',default=[])
parser.add_argument('--hide',action='append',default=[])
parser.add_argument('--close-own',action='store_true')
if b.app.background or '--' not in sys.argv or '--factory-startup' not in sys.argv:raise RuntimeError('Use a new foreground Blender process with --factory-startup.')
opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
def shoot():
 w=b.context.window_manager.windows[0];s=w.scene
 if not s.camera or not b.data.filepath:raise RuntimeError('Load a file with a camera.')
 a=max([q for q in w.screen.areas if q.type=='VIEW_3D'],key=lambda k:k.width*k.height)
 r=next(q for q in a.regions if q.type=='WINDOW')
 tracked=[s.objects[obj] for obj in opt.track]
 for name in opt.hide:
  for ob in b.data.collections[name].all_objects:
   if ob.name in w.view_layer.objects:ob.hide_set(True)
 start,end=opt.range
 if end<start:raise ValueError('End frame must follow start')
 d=opt.out.resolve();d.mkdir(parents=True,exist_ok=False)
 prefs=b.context.preferences.view;prefs.smooth_view=0;prefs.show_tooltips=False
 v=a.spaces.active;v.camera=s.camera;v.show_region_ui=False;v.clip_end=10000
 v.region_3d.view_perspective='CAMERA';v.region_3d.view_camera_zoom=27
 v.region_3d.view_camera_offset=(0,0);v.overlay.show_cursor=False;v.overlay.show_relationship_lines=False
 v.overlay.show_extras=opt.view=='lights';v.overlay.show_floor=False
 v.shading.type='WIREFRAME' if opt.view=='wire' else 'SOLID'
 v.shading.color_type='TEXTURE' if opt.view in ['texture','lights'] else 'SINGLE'
 v.shading.single_color=(.62,.642,.65);v.shading.show_cavity=True;v.shading.cavity_type='BOTH'
 if tracked and tracked[0].name in w.view_layer.objects:
  for o in list(b.context.selected_objects):o.select_set(False)
  w.view_layer.objects.active=tracked[0];tracked[0].select_set(True)
 s.render.image_settings.file_format='PNG';s.render.image_settings.compression=7;s.render.image_settings.color_depth='8'
 yield .65
 frames=[]
 for n in range(start,end+1):
  s.frame_set(n);w.view_layer.update()
  with b.context.temp_override(window=w,area=a,region=r):
   b.ops.wm.redraw_timer(type='DRAW_WIN_SWAP',iterations=2 if n==start else 1)
   filename='%05d.png'%(n-start)
   if 'FINISHED' not in b.ops.screen.screenshot(filepath=str(d/filename)):raise RuntimeError(filename)
   if n==start:
    with (d/filename).open('rb') as png:sw,sh=struct.unpack('>II',png.read(24)[16:24])
   pts={}
   for o in tracked:
    if not o.visible_get(view_layer=w.view_layer):continue
    p=o.matrix_world@(sum((Vector(pt) for pt in o.bound_box),Vector())/8) if o.type in ('MESH','CURVE') else o.matrix_world.translation
    pos=location_3d_to_region_2d(r,v.region_3d,p)
    if pos and 0<=pos.x<r.width and 0<=pos.y<r.height:
     pts[o.name]=[round((r.x+pos.x)/sw,6),round(1-(r.y+pos.y)/sh,6)]
   frames.append(dict(frame=n,file=filename,points=pts))
  if (n-start)%4==0:yield .01
 (d/'markers.json').write_text(json.dumps(frames,ensure_ascii=False))
 print('CAPTURED',len(frames),flush=True)
stream=shoot()
def tick():
 try:return next(stream)
 except StopIteration:pass
 except Exception:traceback.print_exc()
 if opt.close_own:b.ops.wm.quit_blender()
 return None
b.app.timers.register(tick,first_interval=1.4)
