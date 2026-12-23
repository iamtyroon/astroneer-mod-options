"""Audited adapter catalog. Slot IDs remain stable across installs."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Control:
    key: str; caption: str; initial: float; low: float; high: float; step: float=1
def C(key, caption, default, low, high, step=1): return Control(key,caption,default,low,high,step)
# Pages preserve original mod IDs. Percent settings scale the *installed* value, not an assumed game constant.
PAGES={
 'AstralCompass':[C('compass','Compass label size (% of installed)',100,50,150,5)],
 'BetterLighting75%':[C('light','Work light radius (% of installed)',100,25,150,5)],
 'BetterVehiclesMod':[C('rover','Rover speed (% of installed)',100,25,150,5),C('rail','Rail engine speed (% of installed)',100,25,150,5),C('vtol','VTOL speed (% of installed)',100,25,150,5)],
 'HoverboardBoost':[C('hover','Hoverboard speed multiplier',3,1,5,.25)],
 'JumpsTweaksMod':[C('jump','Jump impulse',1800,700,2600,50),C('air','Air control (%)',60,10,100,5),C('fall','Max fall damage velocity',5900,2950,8000,50)],
 'LongerJetpackFlightTimex5':[C('fuel','Jetpack fuel usage (% of installed)',100,25,200,5)],
 'MegaLevelingBlock':[C('stamp','Leveling block stamp size',1500,250,2000,50),C('uses','Uses per new block',1000,1,1500,1)],
 'MoreResourcex20':[C('yield','Resource yield (% of installed)',100,10,150,5)],
 'MoreSoilx100':[C('soil','Drill soil yield (% of installed)',100,10,150,5)],
 'MoveSpeedPlus':[C('speed','Walking speed',1275,425,2000,25)],
 'PowerOverhaulx10':[C('power','Power output (% of installed)',100,10,150,5),C('battery','Battery capacity (% of installed)',100,10,150,5)],
 'SoilCentrifugeRecipesx8':[C('centrifuge','Centrifuge output ratio',8,1,12)],
 'TetherBundleCapacityx50InstantFull':[C('tether','Tethers per new bundle',550,11,1100,11)],
 'TerrainToolMod':[C('terrainfont','Terrain help: font size',14,10,32),C('terrainx','Help panel X position',0,0,400,10),C('terrainy','Help panel Y position',0,0,250,10)],
 'UnifiedCanisters':[
 C('smallresource','Small resource capacity',64,4,131072,1),
 C('mediumres','Medium resource capacity',320,32,7500,1),
 C('largeres','Large resource capacity',5000,100,7500,1),
 C('xlres','Extra-large resource capacity',7500,100,7500,1),
 C('medgas','Medium gas capacity',1600,32,7500,1),
 C('largegas','Large gas capacity',7500,100,7500,1),
 C('medfluid','Medium fluid / soil capacity',320,32,7500,1),
 C('largefluid','Large fluid / soil capacity',1500,100,7500,1),
 C('smallsoil','Small soil capacity',10,1,100,1),
 C('oxygen','Oxygen tank capacity',2,1,10,1),
 C('transsmall','Small resource transfer rate',5,1,10,1),
 C('transmedium','Medium resource transfer rate',1,1,10,1),
 C('translarge','Large resource transfer rate',1,1,10,1),
 C('transxl','Extra-large resource transfer rate',3,1,10,1),
 C('transmedgas','Medium gas transfer rate',5,1,10,1),
 C('translargegas','Large gas transfer rate',5,1,10,1),
 C('transmedfluid','Medium fluid / soil transfer rate',1,1,10,1),
 C('translargefluid','Large fluid / soil transfer rate',1,1,10,1)],
}
FIXED={'Backpack16':'Fixed 16-slot geometry and death storage; no user setting.',
       'DestroyBuggedNuggets.Gerbil':'One cleanup action; no safe range setting.',
       'MegaXPlatform':'Five physical sockets and a preset recipe. Kept intact.',
       'CheatManagerEnablerMod':'Engine compatibility helper; no player setting.',
       'ConsoleCommandsMod':'Console command provider; no configuration options.'}
# Directly configurable without disabling the working F10 console key.
PAGES['ConsoleEnablerMod']=[C('extraConsole','Refresh console after respawn (0 off, 1 on)',0,0,1,1)]
INDEX={c.key:(i+1,c) for i,c in enumerate(c for rows in PAGES.values() for c in rows)}
def slot(c):
    # Exactly 16 characters as required by the cooked Kismet template.
    if c.key in INDEX:return 'NMO_CFG_V1_%05d'%INDEX[c.key][0]
    import hashlib
    return 'NMOX_'+hashlib.sha256(c.key.encode()).hexdigest()[:11]
def class_id(c):
    if c.key in INDEX:return 'NmoCfg%03d'%INDEX[c.key][0]
    return 'NmoExternal'+slot(c)[5:]

CANS={'smallresource':'SmallResourceCanister_BP_C','mediumres':'MediumResourceCanister_BP_C','largeres':'LargeResourceCanister_BP_C','xlres':'ExtraLargeResourceCanister_BP_C','medgas':'MediumGasCanister_BP_C','largegas':'LargeGasCanister_BP_C','medfluid':'ResourceCanister_Reusable_T2_C','largefluid':'ResourceCanister_Reusable_T3_C','smallsoil':'ResourceCanister_Reusable_C','oxygen':'Oxygen_Tank_Small_C','transsmall':'SmallResourceCanister_BP_C','transmedium':'MediumResourceCanister_BP_C','translarge':'LargeResourceCanister_BP_C','transxl':'ExtraLargeResourceCanister_BP_C','transmedgas':'MediumGasCanister_BP_C','translargegas':'LargeGasCanister_BP_C','transmedfluid':'ResourceCanister_Reusable_T2_C','translargefluid':'ResourceCanister_Reusable_T3_C'}
