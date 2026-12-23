"""Discovery and verified downloads for the user-controlled setup wizard."""
import hashlib
import io
import json
import os
import re
import shutil
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

# Official release pages:
# https://github.com/trumank/repak/releases/expanded_assets/v0.2.3
# https://github.com/atenfyr/UAssetGUI/releases/expanded_assets/v1.1.0
TOOLS={
 'repak':{'name':'repak.exe','version':'0.2.3','url':'https://github.com/trumank/repak/releases/download/v0.2.3/repak_cli-x86_64-pc-windows-msvc.zip',
          'download_sha':'6720d602144d75df477a99d5bedb6ea780997546afc335901d4937cafeaa73fa',
          'sha':'fcd538e5994b9bb833622d425ae346f4e0692f02d4b0025114a559f9b6286022','zip':True},
 'uassetgui':{'name':'UAssetGUI.exe','version':'1.1.0','url':'https://github.com/atenfyr/UAssetGUI/releases/download/v1.1.0/UAssetGUI.exe',
          'download_sha':'b7d75c0893f1a60e565853ae638bc21f2416cd12c2d9d854e297abb87ceb3263',
          'sha':'b7d75c0893f1a60e565853ae638bc21f2416cd12c2d9d854e297abb87ceb3263','zip':False}
}
MAX_DOWNLOAD=32*1024*1024
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def verify_tool(path,kind):
    path=Path(path); spec=TOOLS[kind]
    if not path.is_file() or path.stat().st_size>MAX_DOWNLOAD:
        raise ValueError('Missing '+spec['name']+' '+spec['version'])
    if hash_bytes(path.read_bytes())!=spec['sha']:
        raise ValueError('Unverified/wrong '+spec['name']+'; expected official '+spec['version']+'. Setup can download the pinned version.')
    return path
def find_tool(kind,root,env=None):
    env=os.environ if env is None else env
    name=TOOLS[kind]['name']; user=Path(env.get('USERPROFILE',str(Path.home())))
    candidates=[root/'tools'/(kind+'-'+TOOLS[kind]['version'])/name,root/'tools'/name,root/name,user/'Downloads'/name,user/'Downloads'/name.replace('.exe','')/name]
    p=shutil.which(name,path=env.get('PATH',''))
    if p:candidates.append(Path(p))
    dl=user/'Downloads'
    if dl.is_dir():
        # Only common extraction directory names, not recursive drive crawling.
        candidates.extend(q/name for q in dl.iterdir() if q.is_dir() and q.name.casefold().startswith(('repak','uassetgui')))
    for c in candidates:
        try:return verify_tool(c,kind).resolve()
        except (ValueError,OSError):continue
    return None
def download_tool(kind,root,fetch=None):
    """Must be invoked after explicit user selection. No package manager/elevated install."""
    spec=TOOLS[kind]
    if fetch is None:
        def fetch(url):
            request=urllib.request.Request(url,headers={'User-Agent':'Native-Mod-Options/0.2'})
            with urllib.request.urlopen(request,timeout=45) as r:
                final=urllib.parse.urlsplit(r.geturl())
                if final.scheme!='https' or final.hostname not in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com'):
                    raise ValueError('Unexpected download redirect.')
                return r.read(MAX_DOWNLOAD+1)
    blob=fetch(spec['url'])
    if len(blob)>MAX_DOWNLOAD or hash_bytes(blob)!=spec['download_sha']:
        raise ValueError('Dependency download failed its official SHA-256 check; nothing installed.')
    if spec['zip']:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            entry=[x for x in z.infolist() if x.filename.split('/')[-1].casefold()==spec['name'].casefold() and not x.is_dir()]
            if len(entry)!=1 or entry[0].file_size>MAX_DOWNLOAD:raise ValueError('Unexpected official archive layout.')
            blob=z.read(entry[0])
    if hash_bytes(blob)!=spec['sha']:raise ValueError('Dependency executable hash mismatch.')
    dest=root/'tools'/(kind+'-'+spec['version'])/spec['name'];dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():return verify_tool(dest,kind)
    with dest.open('xb') as f:f.write(blob)
    return verify_tool(dest,kind)
def game_valid(path):
    p=Path(path)
    try:
        return (p/'build.version').read_text(encoding='utf-8-sig').split()[0]=='1.40.3.0' and (p/'Astro/Content/Paks/pakchunk0-WindowsNoEditor.pak').is_file()
    except (OSError,IndexError,UnicodeError):return False
def steam_candidates(steam):
    steam=Path(steam);libraries=[steam]
    vdf=steam/'steamapps/libraryfolders.vdf'
    try:
        # Steam escapes backslashes in quoted path values.
        for p in re.findall(r'"path"\s*"((?:\\.|[^"\\])*)"',vdf.read_text(encoding='utf-8-sig')):
            libraries.append(Path(p.replace('\\\\','\\').replace('\\"','"')))
    except (OSError,UnicodeError):pass
    for lib in libraries:
        apps=lib/'steamapps'; acf=apps/'appmanifest_361420.acf'
        try:
            match=re.search(r'"installdir"\s*"([^"\\/]+)"',acf.read_text(encoding='utf-8-sig'))
            if match and match.group(1) not in ('.','..'):yield apps/'common'/match.group(1)
        except (OSError,UnicodeError):pass
        yield apps/'common/ASTRONEER'
def detect_games(root,env=None,steam_roots=None,drive_roots=None):
    env=os.environ if env is None else env
    roots=list(steam_roots or [])
    for var in ('ProgramFiles(x86)','ProgramFiles'):
        if env.get(var):roots.append(Path(env[var])/'Steam')
    if os.name=='nt':
        import winreg
        for hive,key,val in [(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam','SteamPath'),
                             (winreg.HKEY_LOCAL_MACHINE,r'Software\WOW6432Node\Valve\Steam','InstallPath')]:
            try:
                with winreg.OpenKey(hive,key) as k:roots.append(Path(winreg.QueryValueEx(k,val)[0]))
            except OSError:pass
    candidates=[root,root.parent]
    if env.get('ASTRONEER_GAME_DIR'):candidates.append(Path(env['ASTRONEER_GAME_DIR']))
    for steam in roots:candidates.extend(steam_candidates(steam))
    if drive_roots is None:
        drive_roots=[Path(chr(i)+':/') for i in range(ord('C'),ord('Z')+1)] if os.name=='nt' else []
    for drive in drive_roots:
        candidates.extend([drive/'Games/Astroneer',drive/'Astroneer',drive/'SteamLibrary/steamapps/common/ASTRONEER',
                           drive/'XboxGames/ASTRONEER/Content'])
    for var in ('ProgramFiles(x86)','ProgramFiles'):
        if env.get(var):
            candidates.extend([Path(env[var])/'Epic Games/Astroneer',Path(env[var])/'Astroneer'])
    seen=set();found=[]
    for p in candidates:
        if game_valid(p):
            path=p.resolve()
            if str(path).casefold() not in seen:seen.add(str(path).casefold());found.append(path)
    return found
