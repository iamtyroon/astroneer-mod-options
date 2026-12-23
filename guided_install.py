"""Simple interactive installer: the user picks their already installed dependencies."""
import os, shutil, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parent
def pick(title,program=None):
    try:
        from tkinter import Tk, filedialog
        window=Tk();window.withdraw()
        try:
            result=(filedialog.askopenfilename(title=title,filetypes=[('Executable','*.exe')]) if program else filedialog.askdirectory(title=title))
        finally:window.destroy()
        if result:return Path(result)
    except Exception:
        pass
    text=input(title+' (paste path): ').strip().strip('"')
    if not text:raise SystemExit('Cancelled; no changes made.')
    return Path(text)
print('Native Mod Options - experimental alpha')
print('Close Astroneer. Keep this folder after installing. Requires a working Classic 1.8.2.0 and UE4SS setup.')
game=pick('Choose Astroneer game folder containing Astro and build.version')
rep=shutil.which('repak.exe') or str(root/'tools/repak.exe')
if not Path(rep).is_file():rep=pick('Choose your repak.exe 0.2.3','repak')
gui=shutil.which('UAssetGUI.exe') or str(root/'tools/UAssetGUI.exe')
if not Path(gui).is_file():gui=pick('Choose your UAssetGUI.exe 1.1.0','UAssetGUI')
print('Game:',game);print('repak:',rep);print('UAssetGUI:',gui)
if input('Build native settings from these local files and install? [y/N] ').strip().casefold()!='y':raise SystemExit('Cancelled.')
raise SystemExit(subprocess.call([sys.executable,str(root/'native_mod_options.py'),'install','--game',str(game),'--repak',str(rep),'--uassetgui',str(gui)]))
