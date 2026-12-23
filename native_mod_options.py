"""Local generation of the native menu and gameplay overlays. No game-data files ship."""
from pathlib import Path
import argparse, concurrent.futures, copy, hashlib, json, os, re, shutil, struct, subprocess, sys, tempfile
from catalog import *
from core import ASSET, ABSOLUTE, EXPECTED, CONFIGDIR, OUTPUTNAME, read_selection, lua_blob, digest, atomic, active_game
from widgets import J,W,convert,widget,run,walk,valid_names,classname,PREFIX
from tags import props
from dataclasses import asdict
from discovery import discover, inside, write_config, patch_asset, hash_bytes, safe_asset
from setup_support import verify_tool
from lua_adapters import adapt,canonical_hash,SCRIPTS,SCRIPT_HASHES
ROOT=Path(__file__).resolve().parent
STATE=ROOT/'local-state'
MAN=STATE/'installation.json'
MENU='zzzz-NativeModOptions_9_P.pak'
BASE='999-AstroModIntegrator_P.pak'
REG='Astro/Content/Integrator/ModConfig/UI/ID_to_ModConfig_Class'
LIST='Astro/Content/Integrator/ListOfMods'
EXAMPLE='Astro/Content/Integrator/ModConfig/ModConfigExample'
SLIDER='Astro/Content/UI/PauseMenu/Components/GameMenuEntrySlider'
KNOWN=J(ROOT/'known.json')
TEMPLATES=J(ROOT/'template-signatures.json')
PROTECTED=('BackpackRail','AstroCorpse','T2PrinterItemList','BaseGameInitialKnownItemList','Printer_Breadboards','MegaXPlatform','ExpandedCanisters')
def check(p,msg):
 if not p: raise RuntimeError(msg)
def sha(p): return digest(Path(p).read_bytes())
def closed():
 if active_game():raise RuntimeError('Close all Astroneer sessions first.')
def tool_check(rep,gui):
 verify_tool(rep,'repak');verify_tool(gui,'uassetgui')
 check(b'0.2.3' in run(rep,'--version'),'Expected repak CLI 0.2.3.')
def safe_member(name):
 return name.startswith('Astro/Content/') and '/' in name and not any(x in name.split('/') for x in ('..','.','')) and '\\' not in name and ':' not in name
def extract_pair(rep,pak,name,folder):
 dst=folder/(Path(name).name+'.uasset')
 dst.parent.mkdir(parents=True,exist_ok=True)
 for ext in ('.uasset','.uexp'):
  dst.with_suffix(ext).write_bytes(run(rep,'get',pak,name+ext))
 return dst
def entries(rep,pak): return set(run(rep,'list',pak).decode().splitlines())
def pack(rep,cooked,dest):
 run(rep,'pack','--version','V4',cooked,dest)
 check(entries(rep,dest)=={p.relative_to(cooked).as_posix() for p in cooked.rglob('*') if p.is_file()},'Archive contents failed readback.')
def table(d):
 export=next(x for x in d['Exports'] if x.get('ObjectName')=='ListOfMods')
 return {x['Name'] for x in export['Table']['Data']}
def mapping(d):
 export=next(x for x in d['Exports'] if x.get('ObjectName')=='Default__ID_to_ModConfig_Class_C')
 return next(x for x in export['Data'] if x.get('Name')=='ID_to_ModConfig_Class')['Value']
def add_mapping(d,mid,c):
 rows=mapping(d)
 existing=next((x for x in rows if x[0]['Value']==mid),None)
 check(not existing or existing[1]['Value']==0,'Refusing to replace an existing native page: '+mid)
 check(rows and len(rows[0])==2,'Unexpected registry format.')
 imports=d['Imports']
 pkg=next(x for x in imports if x['ClassName']=='Package' and x['OuterIndex']==0)
 cls=next(x for x in imports if x['ClassName']=='WidgetBlueprintGeneratedClass')
 name=classname(c);path=PREFIX+name
 imports.append(dict(pkg,ObjectName=path)); pi=-len(imports)
 imports.append(dict(cls,ObjectName=name+'_C',OuterIndex=pi));ci=-len(imports)
 if existing:existing[1]['Value']=ci
 else:
  row=copy.deepcopy(rows[0]);row[0]['Value']=mid;row[1]['Value']=ci;rows.append(row)
 valid_names(d,[path,name+'_C','WidgetBlueprintGeneratedClass'])
 d['Generations'][0].update(NameCount=len(d['NameMap']))
def inspect_registry(rep,gui,base,work):
 for name in (REG,LIST,EXAMPLE):
  f=extract_pair(rep,base,name,work/'classic')
  if name==EXAMPLE:
   for a in (f,f.with_suffix('.uexp')):check(sha(a)==TEMPLATES[a.name],'Unexpected Classic ModConfig example version.')
  convert(gui,'tojson',f,work/(f.stem+'.json'))
 return J(work/'ID_to_ModConfig_Class.json'),J(work/'ListOfMods.json'),J(work/'ModConfigExample.json')
def inventory(rep,mods,reg,modlist):
 allpaks={p.name:p for p in sorted(mods.glob('*.pak'))}
 check(MENU not in allpaks and OUTPUTNAME not in allpaks,'Existing Native Mod Options installation detected. Uninstall before a new install.')
 check('9999-TyroonNativeSettings_P.pak' not in allpaks,'An older personal prototype is installed. Remove/roll it back separately before installing this public version.')
 contents={k:entries(rep,p) for k,p in allpaks.items()}
 check(not any(REG+'.uasset' in files for name,files in contents.items() if name!=BASE),'Another active PAK overrides the native registry.')
 knownmap={}
 for p in allpaks.values():
  if p.name==BASE:continue
  if 'metadata.json' not in contents[p.name]:continue
  try: m=json.loads(run(rep,'get',p,'metadata.json').decode('utf-8-sig'))
  except (ValueError,RuntimeError):continue
  mid=m.get('mod_id')
  if mid not in KNOWN:continue
  check(mid not in knownmap,'Multiple copies found for '+mid)
  knownmap[mid]=p
 active={};unavailable={}
 registered=table(modlist)
 existing={k['Value'] for k,v in mapping(reg) if v['Value']!=0}
 for mid,p in knownmap.items():
  if mid not in registered or mid in existing:
   unavailable[mid]='not registered by Classic, or already has native settings';continue
  expected=KNOWN[mid]['files'];actual=contents[p.name]
  if not set(expected).issubset(actual) or any(digest(run(rep,'get',p,k))!=h for k,h in expected.items()):
   unavailable[mid]='version/asset fingerprint not supported';continue
  targets={path for path in expected if Path(path).suffix=='.uasset' and (Path(path).stem in ASSET[mid] or '*' in ASSET[mid])}
  conflict={name for name,files in contents.items() if name!=p.name and any(path in files for path in targets)}
  if conflict:unavailable[mid]='conflicting PAK override';continue
  active[mid]=p.name
 return active,unavailable,{name:sha(p) for name,p in allpaks.items()}
def build_menu(rep,gui,base,vanilla,reg,data,active,work,pages=PAGES):
 f=extract_pair(rep,vanilla,SLIDER,work/'vanilla')
 for a in (f,f.with_suffix('.uexp')):check(sha(a)==TEMPLATES[a.name],'Unexpected game slider asset version.')
 convert(gui,'tojson',f,work/'slider.json')
 vis=next(v for v in walk(J(work/'slider.json')) if v.get('Name')=='Visibility' and v.get('EnumType')=='ESlateVisibility')
 cooked=work/'menu'
 row_tasks=[(c,cs[1:] if j==0 else []) for mid in active for cs in [pages[mid]] for j,c in enumerate(cs)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  for n in pool.map(lambda pair:widget(gui,work,cooked,data,vis,*pair),row_tasks): print('Built',n,flush=True)
 for mid in active:add_mapping(reg,mid,pages[mid][0])
 W(work/'registry-patched.json',reg)
 dst=cooked/(REG+'.uasset');convert(gui,'fromjson',work/'registry-patched.json',dst)
 check(dst.with_suffix('.uexp').exists(),'Missing native registry payload.')
 convert(gui,'tojson',dst,work/'roundtrip.json')
 check(mapping(J(work/'roundtrip.json'))==mapping(reg),'Registry did not roundtrip.')
 dest=work/MENU;pack(rep,cooked,dest)
 check(all(n.startswith('Astro/Content/Mods/NativeModOptions/Widgets/') or n in (REG+'.uasset',REG+'.uexp') for n in entries(rep,dest)),'Unexpected menu asset.')
 return dest
def paths(game):
 pa=game/'Astro/Content/Paks'; mods=pa/'LogicMods'; ue=game/'Astro/Binaries/Win64/ue4ss/Mods'
 return pa,mods,ue
def resolved_path(s):return Path(s).expanduser().resolve()
def as_local_config(args):
 game,rep,gui=map(resolved_path,(args.game,args.repak,args.uassetgui))
 check((game/'build.version').read_text(encoding='utf-8-sig').split()[0]=='1.40.3.0','Only Astroneer 1.40.3.0 is supported.')
 tool_check(rep,gui)
 pa,mods,ue=paths(game)
 check(mods.is_dir() and ue.is_dir(),'Install AstroModLoader Classic and UE4SS first.')
 check((mods/BASE).is_file(),'The normal Classic integration PAK was not found. Integrate the existing working mods with Classic 1.8.2.0 before installing.')
 check((pa/'pakchunk0-WindowsNoEditor.pak').is_file(),'Expected local Astroneer game PAK.')
 return game,rep,gui,mods,ue,pa
def worker():
 py=Path(sys.executable).with_name('pythonw.exe').resolve()
 check(py.is_file(),'Use installed Windows Python with pythonw.exe.')
 cmd=str(Path(__file__).resolve())
 check(not any(c in str(py)+cmd for c in '"&|<>%!\n\r]'),'Unsupported characters in program location.')
 return ('-- Native Mod Options helper waits for Astroneer to close.\nlocal command = [==[start "" /b "'+str(py)+'" "'+cmd+'" watch]==]\nlocal ok = os.execute(command)\nif not ok then print("[NativeModOptions] After-exit helper did not start; see guide.\\n") end\n').encode()
def discover_plan(game,rep,gui,mods,ue,pa,work):
 reg,modlist,data=inspect_registry(rep,gui,mods/BASE,work)
 active,skipped,baselines=inventory(rep,mods,reg,modlist)
 registered=table(modlist);native={k['Value'] for k,v in mapping(reg) if v['Value']!=0}
 for mid,(kind,rel) in SCRIPTS.items():
  target=game/rel
  if mid in registered and mid not in native:
   if target.is_file() and canonical_hash(target.read_bytes())==SCRIPT_HASHES[kind]:active[mid]=None
   else:skipped[mid]='script baseline mismatches the audited template'
 allpaks={p.name:p for p in mods.glob('*.pak')}
 contents={n:entries(rep,p) for n,p in allpaks.items()}
 metadata={}
 for name,fs in contents.items():
  if name==BASE or 'metadata.json' not in fs:continue
  try:
   m=json.loads(run(rep,'get',allpaks[name],'metadata.json').decode('utf-8-sig'))
   if isinstance(m,dict):metadata[name]=m
  except (RuntimeError,ValueError):continue
 extra,rules,reasons=discover(game,registered,native,active,contents,metadata,
   lambda name,member:run(rep,'get',allpaks[name],member),ROOT/'adapters',work/'discovery')
 pages={mid:PAGES[mid] for mid in active}
 pages.update(extra)
 active.update({mid:None for mid in extra})
 skipped.update({mid:why for mid,why in reasons.items() if mid not in skipped})
 for mid in native:skipped[mid]='already has a native page; preserved'
 for mid in extra:skipped.pop(mid,None)
 # If source schema and PAK rules select the same file/property, discovery has already rejected them.
 return reg,data,active,skipped,baselines,pages,rules
def show_plan(plan):
 _,_,active,skipped,_,pages,rules=plan
 print('\nNative settings plan (restart-only):')
 for mid in active:print('  +',mid,':',len(pages[mid]),'controls', '(discovered)' if any(c.key in rules for c in pages[mid]) else '(audited)')
 for mid,why in sorted(skipped.items()):print('  -',mid,':',why)
 print(sum(len(cs) for cs in pages.values()),'controls across',len(active),'pages.')
def preview(args):
 closed();check(not MAN.exists(),'Uninstall the current version before previewing another installation.')
 game,rep,gui,mods,ue,pa=as_local_config(args)
 with tempfile.TemporaryDirectory(prefix='nmo-p-') as td:
  plan=discover_plan(game,rep,gui,mods,ue,pa,Path(td))
  show_plan(plan)
  print('Preview only. No changes to game or installation state.')
  return len(plan[2])
def install(args):
 closed();check(not MAN.exists(),'Already installed. Uninstall first.')
 game,rep,gui,mods,ue,pa=as_local_config(args)
 STATE.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='build-',dir=STATE) as td:
  work=Path(td);plan=discover_plan(game,rep,gui,mods,ue,pa,work)
  reg,data,active,skipped,baselines,pages,rules=plan;show_plan(plan)
  check(active,'No supported, already registered mods without native config found.')
  dest=build_menu(rep,gui,mods/BASE,pa/'pakchunk0-WindowsNoEditor.pak',reg,data,active,work,pages)
  files={mods/MENU:dest.read_bytes(),ue/'NativeModOptions/Scripts/main.lua':worker(),ue/'NativeModOptions/enabled.txt':b''}
  check(all(not p.exists() for p in files),'An installation target exists. Nothing overwritten.')
  backups={}
  for mid in active:
   if mid not in SCRIPTS or mid in {m for m,cs in pages.items() if any(c.key in rules for c in cs)}:continue
   kind,rel=SCRIPTS[mid];target=game/rel;original=target.read_bytes()
   check(canonical_hash(original)==SCRIPT_HASHES[kind],'Script changed during preparation.')
   backups[target.relative_to(game).as_posix()]={'name':kind+'.lua','sha':digest(original)}
   atomic(STATE/'backups'/(kind+'.lua'),original)
   files[target]=adapt(kind,original,STATE)
  # Back up declarative configuration byte-for-byte. Initial files are tracked without altering them.
  for rel in sorted({r['file'] for r in rules.values() if r['kind']=='json'}):
   target=inside(game,rel);original=target.read_bytes();name='config-'+digest(rel.encode())[:24]+'.json'
   check(all(digest(original)==r['source_sha'] for r in rules.values() if r.get('file')==rel),'Config changed since discovery: '+rel)
   backups[rel]={'name':name,'sha':digest(original)}
   atomic(STATE/'backups'/name,original);files[target]=original
  # Revalidate that config inputs and mod archives didn't change while generating the menu.
  for rel,b in backups.items():check(sha(inside(game,rel))==b['sha'],'Config changed while building: '+rel)
  check(all(sha(mods/n)==h for n,h in baselines.items()),'Mod installation changed while building.')
  closed();rows={p.relative_to(game).as_posix():digest(b) for p,b in files.items()}
  manifest={'game':str(game),'repak':str(rep),'uassetgui':str(gui),'active':active,'baselines':baselines,'files':rows,'backups':backups,'overlay_sha':None,'settings':{},'pages':{mid:[asdict(c) for c in cs] for mid,cs in pages.items()},'rules':rules}
  done=[]
  atomic(STATE/'overrides.lua',lua_blob({}))
  try:
   for p,b in files.items():atomic(p,b);done.append(p);check(sha(p)==digest(b),'Install readback failed.')
   atomic(MAN,json.dumps(manifest,indent=2).encode())
  except Exception:
   for p in reversed(done):
    if p.is_file() and sha(p)==rows[p.relative_to(game).as_posix()]:
     backup=backups.get(p.relative_to(game).as_posix())
     if backup:atomic(p,(STATE/'backups'/backup['name']).read_bytes())
     else:p.unlink()
   raise
 print('Installed',len(active),'native mod settings pages. Quit normally to apply changes at the next launch.')
def manifest():
 check(MAN.is_file(),'Not installed.');return J(MAN)
def validated(m):
 verify_tool(Path(m['repak']),'repak');verify_tool(Path(m['uassetgui']),'uassetgui')
 game=Path(m['game']);pa,mods,ue=paths(game)
 check({p.name for p in mods.glob('*.pak')}==set(m['baselines'])|{MENU}|({OUTPUTNAME} if m['overlay_sha'] else set()),'Mod set changed; uninstall or restore previous baseline first.')
 for n,h in m['baselines'].items():check(sha(mods/n)==h,'Mod PAK changed: '+n)
 for n,h in m['files'].items():check(sha(inside(game,n.replace(chr(92),'/')))==h,'Installed file changed: '+n)
 if m['overlay_sha']:check(sha(mods/OUTPUTNAME)==m['overlay_sha'],'Generated PAK changed.')
 return game,mods,ue
def make_overlay(rep,mods,active,selected,work,rules=None):
 cooked=work/'gameplay';cooked.mkdir()
 report={};rules=rules or {};dynamic_selected={k:v for k,v in selected.items() if k in rules and rules[k]['kind']=='pak'}
 assetkeys={key for mid in active if mid in ASSET for fields in ASSET[mid].values() for key in fields.values()}
 selected={k:v for k,v in selected.items() if k in assetkeys and abs(v-INDEX[k][1].initial)>1e-4}
 for mid,name in active.items():
  if mid not in ASSET or name is None:continue
  for path in KNOWN[mid]['files']:
   if not path.endswith('.uasset'):continue
   check(safe_member(path),'Unsafe PAK member path.')
   fields={n:k for n,k in ASSET[mid].get(Path(path).stem,ASSET[mid].get('*',{})).items() if k in selected}
   if not fields:continue
   f=extract_pair(rep,mods/name,path[:-7],work/'source'/mid/Path(path).parent)
   orig=f.with_suffix('.uexp').read_bytes();patched=bytearray(orig)
   for n,offset,fmt,old in props(f):
    key=fields.get(n)
    if not key:continue
    if key in ABSOLUTE and abs(old-EXPECTED[key])>1e-4:continue
    if key=='compass' and old not in (12,18):continue
    if key in ('power','battery') and old<=0:continue
    val=selected[key] if key in ABSOLUTE else old*selected[key]/100
    if fmt=='i':val=max(1,round(val))
    target=struct.pack('<'+fmt,val)
    if target==orig[offset:offset+len(target)]:continue
    patched[offset:offset+len(target)]=target
    report[key]=report.get(key,0)+1
   if patched==orig:continue
   check(not any(x in path for x in PROTECTED),'Protected gameplay asset cannot be changed.')
   dst=cooked/path;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dst);dst.with_suffix('.uexp').write_bytes(patched)
   for ext in ('.ubulk','.uptnl'):
    rel=path[:-7]+ext
    if rel in KNOWN[mid]['files']:dst.with_suffix(ext).write_bytes(run(rep,'get',mods/name,rel))
 check(not set(selected)-set(report),'No verified target for: '+str(set(selected)-set(report)))
 grouped={}
 for key in dynamic_selected:
  r=rules[key];grouped.setdefault((r['source'],r['asset']),{})[key]=r
 for (name,path),rr in grouped.items():
  check(safe_asset(path) and Path(name).name==name and '/' not in name and chr(92) not in name,'Unsafe manifest asset location.')
  f=extract_pair(rep,mods/name,path[:-7],work/'external'/digest(path.encode())[:12])
  raw1=f.read_bytes();raw2=f.with_suffix('.uexp').read_bytes()
  check(all([digest(raw1),digest(raw2)]==r['hashes'] for r in rr.values()),'External asset changed.')
  new,counts=patch_asset(raw2,list(props(f)),rr,dynamic_selected)
  dst=cooked/path;check(not dst.exists(),'Overlapping adapter target.')
  dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw1);dst.with_suffix('.uexp').write_bytes(new)
  report.update(counts)
 check(not set(dynamic_selected)-set(report),'Dynamic target missing.')

 if not report:return None,report
 out=work/OUTPUTNAME;pack(rep,cooked,out)
 return out,report
def apply_settings(folder=None):
 closed();m=manifest();game,mods,ue=validated(m)
 pages={mid:[Control(**c) for c in cs] for mid,cs in m['pages'].items()} if 'pages' in m else {mid:PAGES[mid] for mid in m['active']}
 controls={c.key:c for cs in pages.values() for c in cs};rules=m.get('rules',{})
 vals=read_selection(Path(folder) if folder else CONFIGDIR,controls,controls)
 wanted={k:v for k,v in vals.items() if v!=controls[k].initial}
 if wanted==m['settings']:return 'No changes.'
 with tempfile.TemporaryDirectory(prefix='apply-',dir=STATE) as td:
  out,report=make_overlay(Path(m['repak']),mods,m['active'],wanted,Path(td),rules)
  closed();validated(m);target=mods/OUTPUTNAME
  before=target.read_bytes() if target.exists() else None
  oldlua=(STATE/'overrides.lua').read_bytes()
  writes={}; originals={}
  for rel in sorted({r['file'] for r in rules.values() if r['kind']=='json'}):
   p=inside(game,rel);b=m['backups'][rel];original=(STATE/'backups'/b['name']).read_bytes()
   check(digest(original)==b['sha'],'Backup changed: '+rel)
   writes[p]=write_config(original,{k:r for k,r in rules.items() if r.get('file')==rel},wanted,controls)
   originals[p]=p.read_bytes()
  try:
   if out:atomic(target,out.read_bytes())
   elif target.exists():target.unlink()
   for p,raw in writes.items():
    atomic(p,raw);m['files'][p.relative_to(game).as_posix()]=digest(raw)
   atomic(STATE/'overrides.lua',lua_blob(wanted))
   m.update(settings=wanted,overlay_sha=sha(target) if target.exists() else None)
   atomic(MAN,json.dumps(m,indent=2).encode())
  except Exception:
   for p,raw in originals.items():atomic(p,raw)
   atomic(STATE/'overrides.lua',oldlua)
   if before is not None:atomic(target,before)
   elif target.exists():target.unlink()
   raise
 return 'Applied '+str(len(wanted))+' settings; '+str(sum(report.values()))+' changed asset fields.'
def uninstall():
 closed();m=manifest();game=Path(m['game']);_,mods,_=paths(game)
 # Restore safely even if unrelated original mods have subsequently changed; never delete foreign files.
 rows=m['files'].copy()
 if m['overlay_sha']:rows[(mods/OUTPUTNAME).relative_to(game).as_posix()]=m['overlay_sha']
 for name,h in rows.items():
  p=inside(game,name.replace(chr(92),'/'));check(p.is_file() and sha(p)==h,'File changed; refusing uninstall: '+name)
 backups=m.get('backups',{})
 for name,b in backups.items():check(sha(STATE/'backups'/b['name'])==b['sha'],'Backup changed: '+name)
 closed()
 for name in rows:
  p=inside(game,name.replace(chr(92),'/'))
  if name in backups:atomic(p,(STATE/'backups'/backups[name]['name']).read_bytes())
  else:p.unlink()
 atomic(STATE/'last-uninstalled.json',MAN.read_bytes());MAN.unlink()
 print('Removed only Native Mod Options files and restored backed-up option scripts. Original PAKs and saves were not modified.')
def watch():
 import ctypes,csv
 from ctypes import wintypes
 from datetime import datetime
 k=ctypes.WinDLL('kernel32',use_last_error=True)
 k.CreateMutexW.argtypes=(wintypes.LPVOID,wintypes.BOOL,wintypes.LPCWSTR);k.CreateMutexW.restype=wintypes.HANDLE
 k.OpenProcess.argtypes=(wintypes.DWORD,wintypes.BOOL,wintypes.DWORD);k.OpenProcess.restype=wintypes.HANDLE
 k.WaitForSingleObject.argtypes=(wintypes.HANDLE,wintypes.DWORD);k.WaitForSingleObject.restype=wintypes.DWORD
 k.CloseHandle.argtypes=(wintypes.HANDLE,);k.CloseHandle.restype=wintypes.BOOL
 lock=k.CreateMutexW(None,False,'Local\\AstroneerNativeModOptionsWorker')
 if not lock:raise OSError('Cannot establish session mutex.')
 if ctypes.get_last_error()==183:k.CloseHandle(lock);return
 try:
  p=subprocess.run(['tasklist','/fo','csv','/nh','/fi','IMAGENAME eq Astro-Win64-Shipping.exe'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=12)
  ids=[int(row[1]) for row in csv.reader(p.stdout.decode(errors='replace').splitlines()) if len(row)>1 and row[0].casefold()=='astro-win64-shipping.exe']
  check(len(ids)==1,'Expected exactly one Astroneer process.')
  proc=k.OpenProcess(0x00100000,False,ids[0]);check(proc,'Could not wait for Astroneer exit.')
  try:check(k.WaitForSingleObject(proc,0xffffffff)==0,'Game exit not verified.')
  finally:k.CloseHandle(proc)
  result=apply_settings()
 except Exception as e:result='Not applied: '+str(e)
 finally:k.CloseHandle(lock)
 atomic(STATE/'last-session.txt',(datetime.now().isoformat(timespec='seconds')+' | '+result+'\n').encode())
def main():
 p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True)
 for action in ('install','preview'):
  i=sub.add_parser(action)
  for k in ('game','repak','uassetgui'):i.add_argument('--'+k,required=True)
 for name in ('apply','uninstall','status','watch'):sub.add_parser(name)
 a=p.parse_args()
 if a.action=='install':install(a)
 elif a.action=='preview':
  if not preview(a):raise RuntimeError('No settings eligible. Review skip reasons.')
 elif a.action=='apply':print(apply_settings())
 elif a.action=='uninstall':uninstall()
 elif a.action=='status':
  m=manifest();validated(m);print('Installed:',', '.join(m['active']));print('Selected:',m['settings'])
 else:watch()
if __name__=='__main__':
 try:main()
 except Exception as e:
  print('Native Mod Options:',e,file=sys.stderr);sys.exit(1)
