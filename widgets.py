"""Generate widgets from local Classic and vanilla slider assets; no assets distributed."""
from pathlib import Path
import json,hashlib,subprocess,copy,uuid,shutil,sys,concurrent.futures
from catalog import *
ROOT=Path(__file__).resolve().parent
def run(*args,quiet=False):
 p=subprocess.run(list(map(str,args)),cwd=ROOT,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=115)
 if p.returncode: raise RuntimeError((args,p.stdout[-300:],p.stderr[-400:]))
 return p.stdout
def J(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def W(p,o):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=True,separators=(',',':')),encoding='utf-8')
def convert(gui,mode,src,dst):
 dst=Path(dst);dst.parent.mkdir(parents=True,exist_ok=True)
 run(gui,mode,src,dst,'27')
 if not dst.is_file():raise RuntimeError('Missing UAssetGUI result: '+str(dst))
def walk(x):
 if isinstance(x,dict):
  yield x
  for v in x.values():yield from walk(v)
 elif isinstance(x,list):
  for v in x:yield from walk(v)
def valid_names(d,names):
 for s in names:
  if s not in d['NameMap']:d['NameMap'].append(s)
def norm(g):return '{'+str(g).upper()+'}'
def attr(e,n):return next(x for x in e['Data'] if x['Name']==n)
def sval(prop,n,v):
 a=copy.deepcopy(prop);a.update(Name=n,Value=v);return a
def classname(c):return 'NmoCfg%03d'%INDEX[c.key][0]
PREFIX='/Game/Mods/NativeModOptions/Widgets/'
def widget(gui,work,cooked,data,vis,c,rest):
 name=classname(c);path=PREFIX+name; d=copy.deepcopy(data)
 names={'/Game/Integrator/ModConfig/ModConfigExample':path,'ModConfigExample_C':name+'_C','Default__ModConfigExample_C':'Default__'+name+'_C','ExecuteUbergraph_ModConfigExample':'ExecuteUbergraph_'+name}
 def rep(x):
  if isinstance(x,str):return names.get(x,x)
  if isinstance(x,list):return [rep(v) for v in x]
  if isinstance(x,dict):return {k:rep(v) for k,v in x.items()}
  return x
 d=rep(d);ex=d['Exports'];s=ex[16];prop=attr(s,'SliderMax')
 text=attr(s,'DisplayData')['Value'][0];text.update(CultureInvariantString=c.caption,Value=uuid.uuid5(uuid.NAMESPACE_URL,path+'.text').hex.upper())
 prop['Value']=c.high
 s['Data'].extend([sval(prop,'SliderMin',c.low),sval(prop,'DefaultSliderIncrement',c.step),sval(prop,'CurrSliderIncrement',c.step)])
 if c.step<1:
  digits=sval(prop,'NumFractionalDigits',2);digits['$type']=digits['$type'].replace('FloatPropertyData','IntPropertyData');s['Data'].append(digits)
 valid_names(d,['SliderMin','DefaultSliderIncrement','CurrSliderIncrement','NumFractionalDigits','Visibility','ESlateVisibility','ESlateVisibility::Collapsed','EnumProperty'])
 for row in [14,15,16]:
  p=copy.deepcopy(vis);p['Value']='ESlateVisibility::Collapsed';ex[row-1]['Data'].append(p)
 for elem in walk(ex):
  if elem.get('Value')=='ModConfigExample' and 'StringConst' in elem.get('$type',''):elem['Value']=slot(c)
 f=ex[5]; f['ScriptBytecode'].insert(0,{'$type':'UAssetAPI.Kismet.Bytecode.Expressions.EX_LocalVirtualFunction, UAssetAPI','VirtualFunctionName':'Set_Setting2','Parameters':[{'$type':'UAssetAPI.Kismet.Bytecode.Expressions.EX_FloatConst, UAssetAPI','Value':c.initial}]})
 ex[12]['Data'].append(sval(prop,'Setting2',c.initial))
 # Use engine-native nested UserWidgets to group secondary settings under their own mod only.
 templatew=copy.deepcopy(s);templateslot=copy.deepcopy(ex[20]);box=ex[17];refs=attr(box,'Slots')['Value']
 for j,child in enumerate(rest):
  sub=classname(child);subpath=PREFIX+sub
  imports=d['Imports']
  pkg=dict(imports[27],ObjectName=subpath);imports.append(pkg);pi=-len(imports)
  cls=dict(imports[41],ObjectName=sub+'_C',OuterIndex=pi);imports.append(cls);ci=-len(imports)
  cdo=dict(imports[25],ObjectName='Default__'+sub+'_C',ClassPackage=subpath,ClassName=sub+'_C',OuterIndex=pi);imports.append(cdo);ti=-len(imports)
  obj=copy.deepcopy(templatew); sl=copy.deepcopy(templateslot); oi=len(ex)+1;si=oi+1
  obj.update(ObjectName='Row'+sub,ClassIndex=ci,TemplateIndex=ti,Data=[sval(attr(templatew,'Slot'),'Slot',si)],CreateBeforeSerializationDependencies=[si],SerializationBeforeCreateDependencies=[ci,ti]);sl.update(ObjectName='NativeSlot'+str(j),CreateBeforeSerializationDependencies=[oi]);attr(sl,'Content')['Value']=oi
  ex.extend([obj,sl]);refs.append(dict(refs[0],Name=str(len(refs)),Value=si));box['CreateBeforeSerializationDependencies'].append(si)
  valid_names(d,[subpath,sub+'_C','Default__'+sub+'_C',obj['ObjectName'],sl['ObjectName']]);d['DependsMap'].extend([[],[]])
 d['Generations'][0].update(ExportCount=len(ex),NameCount=len(d['NameMap']))
 unique=norm(uuid.uuid5(uuid.NAMESPACE_URL,path));d['PackageGuid']=unique;d['PersistentGuid']=unique
 src=work/'rowjson'/(name+'.json');dst=cooked/'Astro/Content/Mods/NativeModOptions/Widgets'/(name+'.uasset'); W(src,d);convert(gui,'fromjson',src,dst)
 if not dst.with_suffix('.uexp').exists():raise RuntimeError('Missing cooked payload')
 return name
