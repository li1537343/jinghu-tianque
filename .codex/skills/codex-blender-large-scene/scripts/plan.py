#!/usr/bin/env python3
"""Local review checklist. Never contacts a service or submits a job."""
import argparse,json,math,struct,sys
from pathlib import Path
sample={"scene":"","reference":"","product":"","budget":None,"assets":[
 {"id":"P01","name":"","mode":"generate","copies":1,"placement":"","dimensions":"","material":"","contacts":"","source":"",
 "images":[{"view":"front","file":"","review":"pending","note":""}],
 "model":"","mesh_review":"pending","mesh_note":""}],
 "jobs":[]}
def number(n):return type(n) in (float,int) and math.isfinite(n) and n>=0
def check(f,phase):
 data=json.loads(f.read_text(encoding='utf-8-sig'))
 errors=[]
 def require(ok,text):
  if not ok:errors.append(text)
 def file(name,kind,label):
  if not isinstance(name,str) or not name.strip():errors.append(label+' 缺文件路径');return
  path=f.parent/name
  if not path.is_file() or path.stat().st_size<24:errors.append(label+' 文件不存在或过短');return
  with path.open('rb') as h:head=h.read(24)
  if kind=='image':
   ok=head.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff',b'II*\x00',b'MM\x00*',b'RIFF',b'v/1\x01')) or head[4:8]==b'ftyp'
   require(ok,label+' 图片头异常，请检查原件')
  elif kind=='glb' or path.suffix.lower()=='.glb':
   magic,ver,n=struct.unpack('<4sII',head[:12])
   require(magic==b'glTF' and ver==2 and n==path.stat().st_size and head[16:20]==b'JSON',label+' GLB 无效或截断')
 require(data.get('scene','').strip(),'缺场景名称')
 file(data.get('reference'),'image','设定或产品参考')
 if data.get('product'):file(data['product'],'image','产品图')
 items=data['assets'];require(isinstance(items,list) and items,'缺资产')
 seen=set()
 for a in items:
  k=a.get('id','').strip();mode=a.get('mode')
  require(k and k not in seen,'资产编号空或重复 '+k);seen.add(k)
  require(mode in ('generate','reuse','procedural'),k+' 类型无效')
  require(type(a.get('copies')) is int and a['copies']>0,k+' 实例数无效')
  for t in ['name','placement','dimensions','material','contacts']:
   require(a.get(t,'').strip(),k+' 缺 '+t)
  if mode!='generate':require(a.get('source','').strip(),k+' 缺资产来源或构造方法')
  else:
   views=a.get('images',[]);require(isinstance(views,list) and views,k+' 缺已验视图')
   used=set();names=set()
   for v in views:
    ident=v.get('view','').strip();lbl=k+'/'+ident
    require(ident and ident not in used,lbl+' 视角空或重复');used.add(ident)
    path=v.get('file','');file(path,'image',lbl)
    norm=(f.parent/path).resolve();require(norm not in names,lbl+' 重复引用同一文件');names.add(norm)
    require(v.get('review')=='pass' and v.get('note','').strip(),lbl+' 未核对或无检查记录')
  if phase=='meshes':
   if mode!='procedural':file(a.get('model'),'glb' if mode=='generate' else 'source',k)
   require(a.get('mesh_review')=='pass' and a.get('mesh_note','').strip(),k+' 模型或材质未验收')
 booked=0;spent=0;refs=set()
 for j in data.get('jobs',[]):
  uid=j.get('submitId','').strip();kind=j.get('state')
  require(uid and uid not in refs,'提交编号为空或重复');refs.add(uid)
  require(kind in ('reserved','submitted','unknown','settled','no_charge'),'未知记账状态')
  if kind=='no_charge':require(j.get('evidence','').strip(),'免扣缺少回执依据');continue
  value=j.get('actual' if kind=='settled' else 'reserve')
  if not number(value):errors.append('金额缺失或非法');continue
  if kind=='settled':spent+=value
  else:booked+=value
 budget=data.get('budget')
 if budget is not None:
  require(number(budget) and spent+booked<=budget,'预算无效或已超限')
 print(json.dumps({'phase':phase,'assets':len(items),'spent':spent,'reserved':booked,'remaining':budget-spent-booked if number(budget) else None,'problems':errors},ensure_ascii=False,indent=2))
 return int(bool(errors))
def main():
 parser=argparse.ArgumentParser(description=__doc__);p=parser.add_subparsers(dest='action',required=True)
 for name in ['init','check']:
  a=p.add_parser(name);a.add_argument('file',type=Path)
  if name=='check':a.add_argument('phase',choices=['images','meshes'])
 a=parser.parse_args()
 if a.action=='init':
  a.file.parent.mkdir(parents=True,exist_ok=True)
  with a.file.open('x',encoding='utf8') as out:json.dump(sample,out,ensure_ascii=False,indent=2)
  return 0
 return check(a.file,a.phase)
if __name__=='__main__':
 try:sys.exit(main())
 except (OSError,ValueError,TypeError,AttributeError,KeyError) as e:sys.exit('清单错误 '+str(e))
