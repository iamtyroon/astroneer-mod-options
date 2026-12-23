import copy,struct,tempfile,unittest,zlib
from pathlib import Path
from catalog import INDEX,PAGES,slot
from core import fp,read_selection,value,lua_blob
from native_mod_options import add_mapping,mapping,safe_member
from lua_adapters import adapt
def fake(c,v):
    raw=(b'GVAS'+b'\0'*16+fp('/Game/Integrator/ModConfig/ModConfigExampleSaveGame.ModConfigExampleSaveGame_C')
         +fp('Setting2')+fp('FloatProperty')+struct.pack('<iiBf',4,0,0,float(v))+fp('None'))
    return bytes.fromhex('be40374aee0b74a3')+struct.pack('<II',1,len(raw))+zlib.compress(raw)
class SaveTests(unittest.TestCase):
    def test_defaults_and_limits(self):
        for _,c in INDEX.values():
            self.assertEqual(value(fake(c,c.initial),c),c.initial)
            self.assertEqual(value(fake(c,c.low),c),c.low)
            self.assertEqual(value(fake(c,c.high),c),c.high)
            with self.assertRaises(ValueError):value(fake(c,c.high+10000),c)
            with self.assertRaises(ValueError):value(fake(c,float('nan')),c)
    def test_empty_and_corrupt(self):
        c=INDEX['speed'][1]
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'unrelated-world.savegame').write_bytes(b'world')
            self.assertEqual(read_selection(p,['speed']),{})
            (p/(slot(c)+'.savecfg')).write_bytes(fake(c,1500))
            self.assertEqual(read_selection(p,['speed']),{'speed':1500})
            (p/(slot(c)+'.savecfg')).write_bytes(b'bad')
            with self.assertRaises(ValueError):read_selection(p,['speed'])
            self.assertEqual((p/'unrelated-world.savegame').read_bytes(),b'world')
    def test_lua_override_only_changes(self):
        result=lua_blob({'smallresource':64,'jump':2000,'soil':150})
        self.assertNotIn(b'smallresource',result)
        self.assertIn(b'["jump"] = 2000',result)
        self.assertNotIn(b'soil',result)
    def test_slot_names(self):
        names=[slot(c) for _,c in INDEX.values()]
        self.assertTrue(all(len(n)==len('ModConfigExample') for n in names))
        self.assertEqual(len(names),len(set(names)))
class RegistryTests(unittest.TestCase):
    def registry(self):
        return {'Imports':[{'ClassName':'Package','OuterIndex':0,'ObjectName':'/Game/Existing'},{'ClassName':'WidgetBlueprintGeneratedClass','OuterIndex':-1,'ObjectName':'Existing_C'}],
            'NameMap':['/Game/Existing','Existing_C'],'Generations':[{'NameCount':2}],
            'Exports':[{'ObjectName':'Default__ID_to_ModConfig_Class_C','Data':[{'Name':'ID_to_ModConfig_Class','Value':[[{'Value':'Existing'},{'Value':-2}]]}]}]}
    def test_preserve_and_add(self):
        d=self.registry();original=copy.deepcopy(mapping(d)[0])
        add_mapping(d,'MoveSpeedPlus',PAGES['MoveSpeedPlus'][0])
        self.assertEqual(mapping(d)[0],original)
        self.assertEqual(mapping(d)[1][0]['Value'],'MoveSpeedPlus')
        with self.assertRaises(RuntimeError):add_mapping(d,'Existing',PAGES['MoveSpeedPlus'][0])
    def test_safe_member(self):
        self.assertTrue(safe_member('Astro/Content/Vehicles/Hoverboard_BP.uasset'))
        for p in ('../../evil','Astro/Content/../../evil','Astro/Content/C:/bad',r'Astro/Content/evil\thing'):
            self.assertFalse(safe_member(p))
    def test_local_adapter(self):
        code=b'local options={}\nreturn options\n'
        result=adapt('canisters',code,Path('native-options'))
        self.assertIn(b'options.SmallResourceCanister_BP_C.Capacity',result)
        self.assertIn(b'return options',result)
if __name__=='__main__':unittest.main()
