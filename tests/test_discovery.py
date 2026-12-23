import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from discovery import *
from catalog import slot, class_id, Control
from core import read_selection, value
from test_core import fake
import native_mod_options as n
from setup_support import detect_games, find_tool, verify_tool, download_tool, TOOLS

SCHEMA={'type':'object','properties':{'speed':{'type':'number','minimum':1,'maximum':5,'multipleOf':0.25,'title':'Speed'},
 'enabled':{'type':'boolean'},'items':{'type':'integer','minimum':1,'maximum':8},
 'note':{'type':'string'},'unbounded':{'type':'number'},'nested':{'type':'object','properties':{'damping':{'type':'number','minimum':0,'maximum':1,'multipleOf':0.05}}}}}
ORIGINAL=b'{"speed":1.5,"enabled":true,"items":3,"note":"preserve me","unbounded":100,"nested":{"damping":0.25}}\n'
ROOT='Astro/Binaries/Win64/ue4ss/Mods/Example'
ASSET='Astro/Content/Mods/Test/Sample.uasset'
def setup_game(game):
    cfg=game/ROOT/'options.json';cfg.parent.mkdir(parents=True)
    cfg.write_bytes(ORIGINAL);cfg.with_name('options.schema.json').write_text(json.dumps(SCHEMA))
    return cfg
class DiscoveryTests(unittest.TestCase):
    def test_schema_and_stable_ids(self):
        rows=json_display_controls('Example',strict_json(ORIGINAL),SCHEMA,'options.json')
        self.assertEqual(len(rows),4)
        self.assertEqual([c.caption for c,r in rows],['Speed','enabled (0 off, 1 on)','items','damping'])
        self.assertEqual(len({slot(c) for c,r in rows}),4)
        for c,r in rows:self.assertEqual(len(slot(c)),16);self.assertTrue(class_id(c).startswith('NmoExternal'))
        again=json_display_controls('Example',strict_json(ORIGINAL),SCHEMA,'options.json')
        self.assertEqual([slot(c) for c,r in rows],[slot(c) for c,r in again])
    def test_discovery_preserves_native_and_unknown(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);game=p/'game';cfg=setup_game(game)
            pages,rules,skips=discover(game,{'Example','Opaque','Native'}, {'Native'}, {},{}, {},lambda *_:None,p/'adapters',p/'work')
            self.assertEqual(set(pages),{'Example'});self.assertEqual(len(rules),4)
            self.assertIn('no supported',skips['Opaque']);self.assertNotIn('Native',pages);self.assertEqual(cfg.read_bytes(),ORIGINAL)
    def test_schema_rejects_unsafe(self):
        s=copy.deepcopy(SCHEMA);s['if']={}
        with self.assertRaises(ValueError):json_display_controls('Example',strict_json(ORIGINAL),s,'options.json')
        with self.assertRaises(ValueError):strict_json(b'{"a":1,"a":2}')
        with self.assertRaises(ValueError):strict_json(b'{"a":NaN}')
        with self.assertRaises(ValueError):control('m','key','unsafe','number',1,0,5,0)
        with self.assertRaises(ValueError):control('m','key','unsafe','integer',True,0,5,1)
    def test_decimal_default_roundtrips(self):
        c=control('Example','decimal','Fraction','number',0.3,0,1,0.1)
        self.assertEqual(value(fake(c,c.initial),c),0.3)
        with self.assertRaises(ValueError):control('Example','precision','Fine','number',1000000,0,1000000,0.01)
    def test_escape_and_preserve(self):
        rows=json_display_controls('Example',strict_json(ORIGINAL),SCHEMA,'options.json')
        controls={c.key:c for c,r in rows};rules={c.key:r for c,r in rows}
        wanted={c.key:0 if r['type']=='boolean' else c.high for c,r in rows}
        new=strict_json(write_config(ORIGINAL,rules,wanted,controls))
        self.assertFalse(new['enabled']);self.assertEqual(new['speed'],5);self.assertEqual(new['nested']['damping'],1)
        self.assertEqual(new['note'],'preserve me');self.assertEqual(new['unbounded'],100)
        self.assertEqual(write_config(ORIGINAL,rules,{},controls),ORIGINAL)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'root').mkdir()
            try:
                (p/'root/link').symlink_to(p,target_is_directory=True)
                with self.assertRaises(ValueError):inside(p/'root','link/data')
            except OSError:
                # Windows without Developer Mode may not grant symlink creation.
                # Still exercise the guard deterministically without elevation.
                with patch.object(Path,'is_symlink',lambda self:self.name=='link'):
                    with self.assertRaises(ValueError):inside(p/'root','link/data')
            with self.assertRaises(ValueError):inside(p/'root','../bad')
    def test_fingerprinted_pak_rules(self):
        payload={ASSET:b'header',ASSET[:-7]+'.uexp':struct.pack('<f',3)}
        spec={'schema_version':1,'mod_id':'Test','mod_version':'1.0','settings':[{
         'key':'speed','label':'Speed','type':'number','min':1,'max':5,'step':1,'default':3,
         'asset':ASSET,'uasset_sha256':hash_bytes(payload[ASSET]),'uexp_sha256':hash_bytes(payload[ASSET[:-7]+'.uexp']),
         'property':'Speed','count':1}]}
        with tempfile.TemporaryDirectory() as td,patch('discovery.props',return_value=[('Speed',0,'f',3)]):
            rows=pak_rules('Test','1.0',spec,'test.pak',lambda n,p:payload[p],Path(td),{'test.pak':set(payload)})
            c,r=rows[0];raw,report=patch_asset(payload[ASSET[:-7]+'.uexp'],[('Speed',0,'f',3)],{c.key:r},{c.key:5})
            self.assertEqual(struct.unpack('<f',raw),(5.0,));self.assertEqual(report,{c.key:1})
            with self.assertRaises(ValueError):pak_rules('Test','1.0',spec,'test.pak',lambda n,p:payload[p],Path(td),{'test.pak':set(payload),'other.pak':{ASSET.lower()}})
            bad=copy.deepcopy(spec);bad['settings'][0]['uasset_sha256']='0'*64
            with self.assertRaises(ValueError):pak_rules('Test','1.0',bad,'test.pak',lambda n,p:payload[p],Path(td),{'test.pak':set(payload)})
            bad=copy.deepcopy(spec);bad['settings'][0]['command']='not allowed'
            with self.assertRaises(ValueError):pak_rules('Test','1.0',bad,'test.pak',lambda n,p:payload[p],Path(td),{'test.pak':set(payload)})
            with self.assertRaises(ValueError):pak_rules('Test','2.0',spec,'test.pak',lambda n,p:payload[p],Path(td),{'test.pak':set(payload)})
            self.assertFalse(safe_asset('Astro/Content/Integrator/evil.uasset'))
    def test_overlay_combines_verified_pak_rows(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);mods=p/'mods';mods.mkdir();work=p/'work';work.mkdir()
            c=control('Test','speed','Speed','number',3,1,5,1)
            raw1=b'asset header';raw2=struct.pack('<f',3)
            rule={'kind':'pak','source':'test.pak','asset':ASSET,'property':'Speed','fmt':'f','count':1,'default':3,'hashes':[hash_bytes(raw1),hash_bytes(raw2)]}
            def extract(rep,pak,path,folder):
                folder.mkdir(parents=True,exist_ok=True);f=folder/'asset.uasset';f.write_bytes(raw1);f.with_suffix('.uexp').write_bytes(raw2);return f
            def pack(rep,cooked,dest):
                self.assertEqual((cooked/ASSET).read_bytes(),raw1)
                self.assertEqual(struct.unpack('<f',(cooked/(ASSET[:-7]+'.uexp')).read_bytes()),(5.0,))
                dest.write_bytes(b'mocked output PAK')
            with patch.multiple(n,extract_pair=extract,props=lambda f:[('Speed',0,'f',3)],pack=pack):
                result,report=n.make_overlay(None,mods,{'Test':None},{c.key:5},work,{c.key:rule})
                self.assertEqual(report,{c.key:1});self.assertTrue(result.is_file())
class SetupTests(unittest.TestCase):
    def test_steam_library_and_invalid_game(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);steam=p/'Steam';(steam/'steamapps').mkdir(parents=True);lib=p/'Other Library'
            (steam/'steamapps/libraryfolders.vdf').write_text('"libraryfolders" { "1" { "path" "'+str(lib)+'" } }')
            apps=lib/'steamapps';apps.mkdir(parents=True);(apps/'appmanifest_361420.acf').write_text('"AppState" { "installdir" "ASTRONEER" }')
            game=apps/'common/ASTRONEER';(game/'Astro/Content/Paks').mkdir(parents=True);(game/'build.version').write_text('1.40.3.0')
            (game/'Astro/Content/Paks/pakchunk0-WindowsNoEditor.pak').write_bytes(b'fixture')
            self.assertEqual(detect_games(p,env={},steam_roots=[steam],drive_roots=[]),[game])
            (game/'build.version').write_text('wrong')
            self.assertEqual(detect_games(p,env={},steam_roots=[steam],drive_roots=[]),[])
    def test_wrong_tool_and_wrong_download_no_writes(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);wrong=p/'wrong.exe';wrong.write_bytes(b'not executable')
            with self.assertRaises(ValueError):verify_tool(wrong,'repak')
            self.assertIsNone(find_tool('repak',p,{'USERPROFILE':str(p),'PATH':''}))
            with self.assertRaises(ValueError):download_tool('repak',p,lambda _:b'wrong')
            self.assertFalse((p/'tools').exists())
    def test_verified_download_fixture(self):
        import zipfile,io
        exe=b'fake test executable';buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:z.writestr('release/repak.exe',exe)
        data=buf.getvalue()
        spec=dict(TOOLS['repak'],sha=hash_bytes(exe),download_sha=hash_bytes(data))
        with tempfile.TemporaryDirectory() as td, patch.dict(TOOLS,{'repak':spec}):
            result=download_tool('repak',Path(td),lambda _:data)
            self.assertEqual(result.read_bytes(),exe)
            self.assertEqual(verify_tool(result,'repak'),result)
class InstallFixture(unittest.TestCase):
    """Exercise real transaction logic; mock only game/process/tool interfaces.
    The menu PAK is synthetic, not a native UE runtime validation.
    """
    def test_preview_apply_reset_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);game=p/'game';cfg=setup_game(game);pa,mods,ue=n.paths(game)
            mods.mkdir(parents=True);base=mods/n.BASE;base.write_bytes(b'original integration')
            original=mods/'Other.pak';original.write_bytes(b'opaque original')
            reg={'Exports':[{'ObjectName':'Default__ID_to_ModConfig_Class_C','Data':[{'Name':'ID_to_ModConfig_Class','Value':[[{'Value':'Native'},{'Value':-2}]]}]}]}
            lst={'Exports':[{'ObjectName':'ListOfMods','Table':{'Data':[{'Name':x} for x in ('Example','Native','Unknown')]}}]}
            def entries(rep,path):return set()
            def build(rep,gui,base,vanilla,reg,data,active,work,pages):
                self.assertEqual(set(active),{'Example'});self.assertEqual(len(pages['Example']),4)
                result=work/'menu.pak';result.write_bytes(b'synthetic menu fixture');return result
            state=p/'state';args=SimpleNamespace()
            with patch.multiple(n,STATE=state,MAN=state/'installation.json',closed=lambda:None,worker=lambda:b'worker',
             verify_tool=lambda *_:None,as_local_config=lambda _:(game,p/'repak',p/'gui',mods,ue,pa),
             inspect_registry=lambda *a:(copy.deepcopy(reg),copy.deepcopy(lst),{}),entries=entries,build_menu=build):
                self.assertEqual(n.preview(args),1);self.assertFalse(state.exists());self.assertEqual(cfg.read_bytes(),ORIGINAL)
                n.install(args);manifest=n.manifest();self.assertEqual(cfg.read_bytes(),ORIGINAL);self.assertEqual(len(manifest['rules']),4)
                controls=[Control(**c) for c in manifest['pages']['Example']]
                folder=p/'saves';folder.mkdir();world=folder/'real-world-not-touched.savegame';world.write_bytes(b'save')
                for c in controls:(folder/(slot(c)+'.savecfg')).write_bytes(fake(c,c.low if c.initial!=c.low else c.high))
                result=n.apply_settings(folder);self.assertIn('Applied 4 settings',result)
                self.assertNotEqual(cfg.read_bytes(),ORIGINAL);self.assertEqual(world.read_bytes(),b'save')
                bad=folder/(slot(controls[0])+'.savecfg');before=cfg.read_bytes();bad.write_bytes(b'corrupt')
                with self.assertRaises(ValueError):n.apply_settings(folder)
                self.assertEqual(cfg.read_bytes(),before)
                for c in controls:(folder/(slot(c)+'.savecfg')).write_bytes(fake(c,c.initial))
                n.apply_settings(folder);self.assertEqual(cfg.read_bytes(),ORIGINAL)
                # Verify uninstall restores exact baseline, and unrelated mod PAKs are intact.
                n.uninstall();self.assertFalse(n.MAN.exists());self.assertFalse((mods/n.MENU).exists())
                self.assertEqual(base.read_bytes(),b'original integration');self.assertEqual(original.read_bytes(),b'opaque original')
                self.assertEqual(cfg.read_bytes(),ORIGINAL)
if __name__=='__main__':unittest.main()
