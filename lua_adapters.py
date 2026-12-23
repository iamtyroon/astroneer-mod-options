"""Patch only verified local script files; none are included in the release."""
from pathlib import Path
import hashlib,re
from catalog import CANS
def incoming(runtime):
 path=(runtime/'overrides.lua').as_posix();assert ']=]' not in path
 return 'local okTC, TC = pcall(dofile, [=['+path+']=]); if not okTC or type(TC) ~= "table" then TC = {} end\n'
def adapt(name,orig,runtime):
 s=orig.decode('utf-8-sig');newline='\r\n' if '\r\n' in s else '\n';s=s.replace('\r\n','\n')
 if name=='canisters':
  assert s.count('return options')==1
  overrides=''.join('if TC.'+k+' ~= nil then options.'+v+'.'+('ItemTransferRate' if k.startswith('trans') else 'Capacity')+' = TC.'+k+' end\n' for k,v in CANS.items())
  s=s.replace('return options',incoming(runtime)+overrides+'return options')
 elif name=='terrain':
  assert s.count('return options')==1
  s=s.replace('return options',incoming(runtime)+'if TC.terrainfont then options.help_ui.font_size=TC.terrainfont end\nif TC.terrainx then options.help_ui.positionInViewport.X=TC.terrainx end\nif TC.terrainy then options.help_ui.positionInViewport.Y=TC.terrainy end\nreturn options')
 elif name=='jumps':
  s,n=re.subn(r'^return \{\s*$', 'local originalJumpOptions = {',s,count=1,flags=re.M);assert n==1
  s+='\n'+incoming(runtime)+'local first = originalJumpOptions.presets[1]\nif TC.jump then first.JumpVerticalImpulse=TC.jump end\nif TC.air then first.AirControlDampening=TC.air/100 end\nif TC.fall then first.MaxFallingDamageVelocity=TC.fall end\nreturn originalJumpOptions\n'
 elif name=='console':
  key='local IsDynamicViewport = false';assert s.count(key)==1
  s=s.replace(key,key+'\n'+incoming(runtime)+'if TC.extraConsole ~= nil then IsDynamicViewport=(TC.extraConsole==1) end')
 else:raise ValueError(name)
 return (b'\xef\xbb\xbf' if orig.startswith(b'\xef\xbb\xbf') else b'')+s.replace('\n',newline).encode()

def canonical_hash(raw):
 return hashlib.sha256(raw.decode('utf-8-sig').replace('\r\n','\n').encode()).hexdigest()
SCRIPTS={
 'JumpsTweaksMod':('jumps','Astro/Content/Paks/LogicMods/UE4SS/JumpsTweaksMod/options.lua'),
 'TerrainToolMod':('terrain','Astro/Binaries/Win64/ue4ss/Mods/TerrainToolMod/options.lua'),
 'ConsoleEnablerMod':('console','Astro/Binaries/Win64/ue4ss/Mods/ConsoleEnablerMod/Scripts/main.lua'),
 'UnifiedCanisters':('canisters','Astro/Binaries/Win64/ue4ss/Mods/UnifiedCanisters/options.lua'),
}
SCRIPT_HASHES={'jumps': '6ce7fc3fadff0013dd555af1bbad95f11636c14477e0e706240b16aa7e164c96', 'terrain': '401d883a9c21c899e96bdf68a90bd4a75abec0171e13e3665c082c19b9f163dd', 'console': 'cca1d2159b5a6bc1a61468aeb593fee229ecbb06cf48eeb8e7a4c81dd8e07830', 'canisters': '0265d22cc70d12681b4d60f5e9bf955237f45a8197862067df1cedec4db1f592'}
