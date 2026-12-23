"""Local generation of the native menu and gameplay overlays. No game-data files ship."""
from pathlib import Path
import argparse, concurrent.futures, copy, hashlib, json, os, re, shutil, struct, subprocess, sys, tempfile
from catalog import *
from core import ASSET, ABSOLUTE, EXPECTED, CONFIGDIR, OUTPUTNAME, read_selection, lua_blob, digest, atomic, active_game
from widgets import J,W,convert,widget,run,walk,valid_names,classname,PREFIX
from tags import props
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
 check(rep.is_file() and gui.is_file(),'Find repak.exe and UAssetGUI.exe (see README).')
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
def build_menu(rep,gui,base,vanilla,reg,data,active,work):
 f=extract_pair(rep,vanilla,SLIDER,work/'vanilla')
 for a in (f,f.with_suffix('.uexp')):check(sha(a)==TEMPLATES[a.name],'Unexpected game slider asset version.')
 convert(gui,'tojson',f,work/'slider.json')
 vis=next(v for v in walk(J(work/'slider.json')) if v.get('Name')=='Visibility' and v.get('EnumType')=='ESlateVisibility')
 cooked=work/'menu'
 row_tasks=[(c,cs[1:] if j==0 else []) for mid in active for cs in [PAGES[mid]] for j,c in enumerate(cs)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  for n in pool.map(lambda pair:widget(gui,work,cooked,data,vis,*pair),row_tasks): print('Built',n,flush=True)
 for mid in active:add_mapping(reg,mid,PAGES[mid][0])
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
def install(args):
 closed();check(not MAN.exists(),'Already installed. Uninstall first.')
 game,rep,gui,mods,ue,pa=as_local_config(args)
 STATE.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='build-',dir=STATE) as td:
  work=Path(td);reg,modlist,data=inspect_registry(rep,gui,mods/BASE,work)
  active,skipped,baselines=inventory(rep,mods,reg,modlist)
  for mid,(kind,rel) in SCRIPTS.items():
   target=game/rel
   if mid in table(modlist) and mid not in {k['Value'] for k,v in mapping(reg) if v['Value']!=0}:
    if target.is_file() and canonical_hash(target.read_bytes())==SCRIPT_HASHES[kind]:active[mid]=None
    else:skipped[mid]='script baseline mismatches the audited template'
  for mid,why in skipped.items():print('Skipping',mid,':',why)
  check(active,'No supported, already registered mods without native config found.')
  dest=build_menu(rep,gui,mods/BASE,pa/'pakchunk0-WindowsNoEditor.pak',reg,data,active,work)
  files={mods/MENU:dest.read_bytes(),ue/'NativeModOptions/Scripts/main.lua':worker(),ue/'NativeModOptions/enabled.txt':b''}
  check(all(not p.exists() for p in files),'An installation target exists. Nothing overwritten.')
  backups={}
  for mid in active:
   if mid not in SCRIPTS:continue
   kind,rel=SCRIPTS[mid];target=game/rel;original=target.read_bytes()
   check(canonical_hash(original)==SCRIPT_HASHES[kind],'Script changed during preparation.')
   backups[str(target.relative_to(game))]={'name':kind+'.lua','sha':digest(original)}
   atomic(STATE/'backups'/(kind+'.lua'),original)
   files[target]=adapt(kind,original,STATE)
  check(all(sha(mods/n)==h for n,h in baselines.items()),'Mod installation changed while building.')
  closed();rows={str(p.relative_to(game)):digest(b) for p,b in files.items()}
  manifest={'game':str(game),'repak':str(rep),'uassetgui':str(gui),'active':active,'baselines':baselines,'files':rows,'backups':backups,'overlay_sha':None,'settings':{}}
  done=[]
  atomic(STATE/'overrides.lua',lua_blob({}))
  try:
   for p,b in files.items():atomic(p,b);done.append(p);check(sha(p)==digest(b),'Install readback failed.')
   atomic(MAN,json.dumps(manifest,indent=2).encode())
  except Exception:
   for p in reversed(done):
    if p.is_file() and sha(p)==rows[str(p.relative_to(game))]:
     backup=backups.get(str(p.relative_to(game)))
     if backup:atomic(p,(STATE/'backups'/backup['name']).read_bytes())
     else:p.unlink()
   raise
 print('Installed',len(active),'native mod settings pages. Quit normally to apply changes at the next launch.')
def manifest():
 check(MAN.is_file(),'Not installed.');return J(MAN)
def validated(m):
 game=Path(m['game']);pa,mods,ue=paths(game)
 check({p.name for p in mods.glob('*.pak')}==set(m['baselines'])|{MENU}|({OUTPUTNAME} if m['overlay_sha'] else set()),'Mod set changed; uninstall or restore previous baseline first.')
 for n,h in m['baselines'].items():check(sha(mods/n)==h,'Mod PAK changed: '+n)
 for n,h in m['files'].items():check(sha(game/n)==h,'Installed file changed: '+n)
 if m['overlay_sha']:check(sha(mods/OUTPUTNAME)==m['overlay_sha'],'Generated PAK changed.')
 return game,mods,ue
def make_overlay(rep,mods,active,selected,work):
 cooked=work/'gameplay';cooked.mkdir()
 report={}
 assetkeys={key for mid in active if mid in ASSET for fields in ASSET[mid].values() for key in fields.values()}
 selected={k:v for k,v in selected.items() if k in assetkeys and abs(v-INDEX[k][1].initial)>1e-4}
 for mid,name in active.items():
  if mid not in ASSET:continue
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
 if not report:return None,report
 out=work/OUTPUTNAME;pack(rep,cooked,out)
 return out,report
def apply_settings(folder=None):
 closed();m=manifest();game,mods,ue=validated(m)
 keys=[c.key for mid in m['active'] for c in PAGES[mid]]
 vals=read_selection(Path(folder) if folder else CONFIGDIR,keys)
 wanted={k:v for k,v in vals.items() if v!=INDEX[k][1].initial}
 if wanted==m['settings']:return 'No changes.'
 with tempfile.TemporaryDirectory(prefix='apply-',dir=STATE) as td:
  out,report=make_overlay(Path(m['repak']),mods,m['active'],wanted,Path(td))
  closed();validated(m);target=mods/OUTPUTNAME
  before=target.read_bytes() if target.exists() else None
  oldlua=(STATE/'overrides.lua').read_bytes()
  try:
   if out:atomic(target,out.read_bytes())
   elif target.exists():target.unlink()
   atomic(STATE/'overrides.lua',lua_blob(wanted))
   m.update(settings=wanted,overlay_sha=sha(target) if target.exists() else None)
   atomic(MAN,json.dumps(m,indent=2).encode())
  except Exception:
   atomic(STATE/'overrides.lua',oldlua)
   if before is not None:atomic(target,before)
   elif target.exists():target.unlink()
   raise
 return 'Applied '+str(len(wanted))+' settings; '+str(sum(report.values()))+' changed asset fields.'
def uninstall():
 closed();m=manifest();game=Path(m['game']);_,mods,_=paths(game)
 # Restore safely even if unrelated original mods have subsequently changed; never delete foreign files.
 rows=m['files'].copy()
 if m['overlay_sha']:rows[str((mods/OUTPUTNAME).relative_to(game))]=m['overlay_sha']
 for name,h in rows.items():check((game/name).is_file() and sha(game/name)==h,'File changed; refusing uninstall: '+name)
 backups=m.get('backups',{})
 for name,b in backups.items():check(sha(STATE/'backups'/b['name'])==b['sha'],'Backup changed: '+name)
 closed()
 for name in rows:
  if name in backups:atomic(game/name,(STATE/'backups'/backups[name]['name']).read_bytes())
  else:(game/name).unlink()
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
 p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True);i=sub.add_parser('install')
 for k in ('game','repak','uassetgui'):i.add_argument('--'+k,required=True)
 for name in ('apply','uninstall','status','watch'):sub.add_parser(name)
 a=p.parse_args()
 if a.action=='install':install(a)
 elif a.action=='apply':print(apply_settings())
 elif a.action=='uninstall':uninstall()
 elif a.action=='status':
  m=manifest();validated(m);print('Installed:',', '.join(m['active']));print('Selected:',m['settings'])
 else:watch()
if __name__=='__main__':
 try:main()
 except Exception as e:
  print('Native Mod Options:',e,file=sys.stderr);sys.exit(1)
