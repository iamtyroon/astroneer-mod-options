from pathlib import Path
from dataclasses import asdict
import sys,json,math,struct,zlib,tempfile,hashlib,shutil,os,re,subprocess
from widgets import run,J,W
from catalog import *
from tags import props
CONFIGDIR=Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData/Local'))/'Astro/Saved/SaveGames'
OUTPUTNAME='zzzz-NativeModOptionsGameplay_9_P.pak'
def fp(s): b=s.encode('ascii')+b'\0';return struct.pack('<i',len(b))+b
def value(raw,c):
 if len(raw)>1_000_000:raise ValueError('Oversized config')
 if not raw.startswith(b'GVAS'):
  if len(raw)<17 or raw[:8]!=bytes.fromhex('be40374aee0b74a3'):raise ValueError('Unknown Astroneer configuration header')
  expected=struct.unpack_from('<i',raw,12)[0]
  if not (0<expected<1_000_000):raise ValueError('Invalid config size')
  dec=zlib.decompressobj();raw=dec.decompress(raw[16:],expected+1)
  if not dec.eof or len(raw)!=expected:raise ValueError('Incomplete configuration')
 if not raw.startswith(b'GVAS') or b'ModConfigExampleSaveGame_C' not in raw:raise ValueError('Unexpected configuration class')
 tag=fp('Setting2')+fp('FloatProperty')+struct.pack('<iiB',4,0,0)
 if raw.count(tag)>1: raise ValueError('Ambiguous slider property')
 pos=raw.find(tag)
 if pos<0:
  if fp('Setting2') in raw:raise ValueError('Unsupported slider field encoding')
  val=0.
 else:val=struct.unpack_from('<f',raw,pos+len(tag))[0]
 if not math.isfinite(val) or val<c.low-.001 or val>c.high+.001:raise ValueError(f'{c.caption}: {val} outside [{c.low}, {c.high}]')
 # Stock slider uses an absolute step; preserve meaningful UI defaults exactly.
 from decimal import Decimal
 normalized=float(Decimal(round(val/c.step))*Decimal(str(c.step)))
 return max(c.low,min(c.high,normalized))
def read_selection(folder=CONFIGDIR, keys=INDEX, controls=None):
 out={}
 for key in keys:
  c=controls[key] if controls is not None else INDEX[key][1]
  f=folder/(slot(c)+'.savecfg')
  if not f.exists():f=folder/(slot(c)+'.sav')
  if f.is_file():
   try:
    if f.stat().st_size>1_000_000:raise ValueError('Oversized config')
    out[key]=value(f.read_bytes(),c)
   except Exception as e:raise ValueError(f'{f.name}: {e}') from e
 return out
ASSET={'AstralCompass':{'ASHUD_WBP':{'Size':'compass'}},
'BetterLighting75%':{'WorkLight':{'AttenuationRadius':'light'}},
'BetterVehiclesMod':{**{x:{'MaxSpeed':'rover'} for x in ('Rover_Large','Rover_XL','RoverT1','RoverT2','RoverT2B')},'RailCar_Engine_Personal':{'MaxSpeed':'rail'},'VTOL_BP':{'MaxFlightSpeedScalar':'vtol'}},
'HoverboardBoost':{'Hoverboard_BP':{'MaxSpeedScalar':'hover'}},
'LongerJetpackFlightTimex5':{x:{'ConsumptionRate':'fuel'} for x in ('HydrazineJetpack_BP','ConsumableJumpjet_BP')},
'MegaLevelingBlock':{'LevelingBlock':{'StampSize':'stamp','NumUsesRemaining':'uses','TotalUses':'uses'}},
'MoreResourcex20':{x:{'Amount':'yield'} for x in ('Decorator_MineralFlecks','Decorator_MineralFlecks_UG','Decorator_OrganicCollectible')},
'MoreSoilx100':{x:{'SedimentDeformationRatio':'soil'} for x in ('Drill_T2_HardTerrain_1','Drill_T2_HardTerrain_2','Drill_T2_HardTerrain_3')},
'MoveSpeedPlus':{'DesignAstro':{'MaxSpeed':'speed'}},
'PowerOverhaulx10':{'*':{'NetPowerOutput':'power','MinPowerOutput':'power','MaxPowerOutput':'power','StorageCapacity':'battery','CurrentCharge':'battery'}},
'SoilCentrifugeRecipesx8':{'SoilConversionTable':{'OutputRatio':'centrifuge'}},
'TetherBundleCapacityx50InstantFull':{'TetherBundle':{'Capacity':'tether','StartingAmount':'tether'}}}
ABSOLUTE={'speed','hover','stamp','uses','centrifuge','tether'}
EXPECTED={'hover':3,'speed':1275,'uses':1000,'stamp':1500,'centrifuge':8,'tether':550}


def lua_blob(s):
 allowed=set(CANS)|{'air','fall','jump','terrainfont','terrainx','terrainy','extraConsole'}
 return ('-- Numeric overrides chosen in the native AstroModLoader menu. Generated.\nreturn {\n'+''.join('    ["'+k+'"] = '+format(float(v),'.8g')+',\n' for k,v in sorted(s.items()) if k in allowed and float(v)!=INDEX[k][1].initial)+'}\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def atomic(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists() and path.read_bytes()==data:return
 tmp=path.parent/(path.name+'.nmo-tmp')
 if tmp.exists():raise RuntimeError('A prior update is incomplete: '+str(tmp))
 tmp.write_bytes(data)
 try:os.replace(tmp,path)
 finally:
  if tmp.exists():tmp.unlink()
def active_game():
 import csv
 p=subprocess.run(['tasklist','/fo','csv','/nh','/fi','IMAGENAME eq Astro-Win64-Shipping.exe'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=12)
 if p.returncode: raise RuntimeError('Cannot verify closed game')
 return any(len(row)>1 and row[0].casefold()=='astro-win64-shipping.exe' for row in csv.reader(p.stdout.decode(errors='replace').splitlines()))
