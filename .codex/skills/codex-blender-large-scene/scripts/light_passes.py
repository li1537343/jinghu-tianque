"""Non-destructive local Cycles lighting comparisons for an existing project."""
import bpy as b,sys,json,argparse,math
from pathlib import Path
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--plan',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
 parser.add_argument('--width',type=int,default=1600);parser.add_argument('--samples',type=int,default=16)
 a=parser.parse_args(sys.argv[sys.argv.index('--')+1:]);s=b.context.scene
 if not b.app.background or not b.data.filepath or not s.camera:raise ValueError('Open a saved scene with an active camera in background mode')
 data=json.loads(a.plan.read_text());lamps={o.name:o for o in s.objects if not o.hide_render and o.type=='LIGHT'}
 off=data.get('disable_emission',[]);fog=[s.objects[n] for n in data.get('mist_objects',[])]
 def group(key):
  objs=[]
  for name in data.get(key,[]):
   if name not in lamps:raise ValueError('Unknown or hidden light '+name)
   objs.append(lamps[name])
  return objs
 key=group('key');warm=group('warm')
 if not key or set(warm)&set(key):raise ValueError('Specify key lights and non-overlapping warm lights')
 if not warm and not off:raise ValueError('Set a second group of lights or emissive materials')
 if not 0.0<data.get('dim',.07)<1.0 or a.samples<1 or a.width<64:raise ValueError('Check dim, width and samples')
 for ob in lamps.values():
  if ob.data.users>1:ob.data=ob.data.copy()
 stock={o:o.data.energy for o in lamps.values()};hidden={o:o.hide_render for o in fog}
 switches=[]
 for name in off:
  mat=b.data.materials[name];nt=mat.node_tree
  if not nt:raise ValueError('No nodes in '+name)
  count=len(switches)
  for n in list(nt.nodes):
   if n.type not in ('BSDF_PRINCIPLED','EMISSION'):continue
   sock=n.inputs['Emission Strength' if n.type=='BSDF_PRINCIPLED' else 'Strength']
   if not sock.is_linked and not sock.default_value:continue
   fac=nt.nodes.new('ShaderNodeMath');fac.operation='MULTIPLY'
   if sock.is_linked:nt.links.new(sock.links[0].from_socket,fac.inputs[0])
   else:fac.inputs[0].default_value=sock.default_value
   nt.links.new(fac.outputs[0],sock);switches.append(fac.inputs[1])
  if len(switches)==count:raise ValueError('No top-level emissive shader in '+name)
 d=a.out.resolve();d.mkdir(parents=True,exist_ok=False)
 sx=s.render.resolution_x;sy=s.render.resolution_y
 s.render.resolution_x=a.width;s.render.resolution_y=round(a.width*sy/sx);s.render.resolution_percentage=100
 s.render.engine='CYCLES';s.render.image_settings.file_format='PNG';s.render.image_settings.color_depth='16'
 s.render.use_border=False;s.render.use_persistent_data=True;s.cycles.samples=a.samples;s.cycles.use_denoising=True
 dof=s.camera.data.dof.use_dof
 for i,label in enumerate(['01-dim','02-key','03-local','04-all']):
  for o,e in stock.items():
   o.data.energy=e*(1 if i>=2 else (0 if o in warm else (1 if i and o in key else data.get('dim',.07))))
  for pin in switches:pin.default_value=float(i>=2)
  for o in fog:o.hide_render=True if i<3 else hidden[o]
  s.camera.data.dof.use_dof=bool(i==3 and dof)
  s.render.filepath=str(d/(label+'.png'));b.ops.render.render(write_still=True)
  print('LIGHT PASS',label,flush=True)
if __name__=='__main__':main()
