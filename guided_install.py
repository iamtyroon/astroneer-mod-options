"""One-entry-point setup; show plan before touching game files."""
import subprocess
import sys
from pathlib import Path
from setup_support import detect_games, find_tool, verify_tool, download_tool, TOOLS, game_valid
ROOT=Path(__file__).resolve().parent
def prompt_path(title):
    try:
        from tkinter import Tk, filedialog
        window=Tk();window.withdraw()
        try:
            result=filedialog.askdirectory(title=title) if 'game' in title.lower() else filedialog.askopenfilename(title=title,filetypes=[('Executable','*.exe')])
        finally:window.destroy()
        if result:return Path(result)
    except Exception:pass
    text=input(title+' (paste path): ').strip().strip('"')
    return Path(text) if text else None
def choose_game():
    found=detect_games(ROOT)
    if found:
        print('Astroneer installation(s) found:')
        for i,p in enumerate(found,1):print('  '+str(i)+'. '+str(p))
        choice=input('Select [1] (or B to browse): ').strip().lower()
        if not choice:return found[0]
        if choice.isdigit() and 1<=int(choice)<=len(found):return found[int(choice)-1]
        if choice!='b':raise ValueError('Invalid selection.')
    p=prompt_path('Choose the Astroneer game folder')
    if p is None or not game_valid(p):raise ValueError('No Astroneer 1.40.3.0 installation selected.')
    return p
def choose_tool(kind):
    found=find_tool(kind,ROOT)
    if found:print('Found verified',TOOLS[kind]['name'],':',found);return found
    spec=TOOLS[kind]
    print('\nMissing '+spec['name']+' '+spec['version'])
    print('Official download: '+spec['url'])
    print('Setup will verify its exact SHA-256 before saving or running it.')
    choice=input('D = download official pinned copy, B = browse existing copy, Enter = cancel: ').strip().lower()
    if choice=='d':return download_tool(kind,ROOT)
    if choice=='b':
        p=prompt_path('Choose '+spec['name'])
        if p:return verify_tool(p,kind)
    raise ValueError('Cancelled; no game changes made.')
def call(action,*args):
    return subprocess.call([sys.executable,str(ROOT/'native_mod_options.py'),action,*map(str,args)])
def main():
    print('Native Mod Options 0.2 alpha\nClose Astroneer before managing settings.')
    if (ROOT/'local-state/installation.json').exists():
        while True:
            print('\n1. Check installation  2. Apply saved sliders  3. Uninstall  4. Exit')
            answer=input('Select [1]: ').strip() or '1'
            if answer=='1':call('status')
            elif answer=='2':call('apply')
            elif answer=='3':
                if input('Restore original mod settings and remove Native Mod Options? [y/N] ').lower()=='y':return call('uninstall')
            elif answer=='4':return 0
            else:print('Invalid choice.')
    print('Existing AstroModLoader Classic integration and UE4SS are required.')
    game=choose_game()
    if not (game/'Astro/Content/Paks/LogicMods/999-AstroModIntegrator_P.pak').is_file():
        raise ValueError('Classic integration not found. Install and integrate Classic before running Setup.')
    rep,gui=choose_tool('repak'),choose_tool('uassetgui')
    args=['--game',game,'--repak',rep,'--uassetgui',gui]
    if call('preview',*args)!=0:return 1
    if input('\nInstall these native pages and back up the listed configs? [y/N] ').strip().lower()!='y':
        print('Cancelled. No game changes.');return 0
    return call('install',*args)
if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError,RuntimeError,KeyboardInterrupt) as e:print('Setup:',e);raise SystemExit(1)
