import os,sys,subprocess as sp,shutil,traceback,platform
from pathlib import Path
src=Path(__file__).resolve().parent
local=Path(os.environ['LOCALAPPDATA'])
root=local/'LinguaLocal4'
env=root/'runtime50'
py=env/'Scripts/python.exe'
exe=env/'Scripts/LinguaLocal.exe'
os.environ['OLLAMA_MAX_LOADED_MODELS']='1'
os.environ['OLLAMA_NUM_PARALLEL']='1'
os.environ['OLLAMA_HOST']='127.0.0.1:11434'
def run(*args):
    sp.run([str(x) for x in args],check=True)
def setup():
    if platform.machine().upper()!='AMD64' or sys.maxsize<2**32:raise RuntimeError('Windows x64 required')
    root.mkdir(exist_ok=True)
    (root/'complete50.txt').unlink(missing_ok=True)
    free=shutil.disk_usage(root).free/2**30
    print(f'LinguaLocal Desktop 5.0 setup. {free:.1f} GiB free. 25 GiB recommended for a new installation.',flush=True)
    if free<2: raise RuntimeError('Insufficient disk space for runtime')
    import winreg,ctypes
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,'Environment') as key:
        try:old=winreg.QueryValueEx(key,'OLLAMA_MAX_LOADED_MODELS')[0]
        except FileNotFoundError:old='(not set)'
        record=root/'previous-model-limit.txt'
        if not record.exists():record.write_text(str(old),encoding='utf8')
        winreg.SetValueEx(key,'OLLAMA_MAX_LOADED_MODELS',0,winreg.REG_SZ,'1')
    ctypes.windll.user32.SendMessageTimeoutW(65535,26,0,ctypes.c_wchar_p('Environment'),2,1000,None)
    print('[1/5] Checking Ollama...',flush=True)
    ollama=local/'Programs/Ollama/ollama.exe'
    if not ollama.exists() and shutil.which('ollama.exe'):ollama=Path(shutil.which('ollama.exe'))
    if not ollama.exists():
        if free<17:raise RuntimeError('Free at least 17 GiB for a fresh installation.')
        run('winget.exe','install','--id','Ollama.Ollama','--exact','--source','winget')
    if not ollama.is_file():raise RuntimeError('Ollama not found. Restart your session after installing Ollama and retry.')
    (root/'engine.txt').write_text(str(ollama),encoding='utf8')
    print('[2/5] Installing isolated Python runtime and application...',flush=True)
    run(sys.executable,'-I','-m','venv',env)
    pip=[py,'-I','-m','pip','--disable-pip-version-check']
    run(*pip,'install','--only-binary=:all:','--require-hashes','-r',src/'requirements.txt')
    # Release ZIP: prebuilt wheel. Source checkout: build from src/.
    wheels=sorted(src.glob('lingualocal_desktop-*-py3-none-any.whl'))
    run(*pip,'install','--force-reinstall','--no-deps',wheels[-1] if wheels else src/'src')
    run(*pip,'check')
    if not exe.exists():raise RuntimeError('Windows launcher is missing.')
    run(py,'-I','-c','import llwindow; llwindow.smoke()')
    print('[3/5] Checking local server and both model downloads...',flush=True)

    print('[4/5] Testing translation and tone with both models...',flush=True)
    result=sp.run([str(py),'-I','-X','utf8','-c','import llengine; llengine.prepare()'],stderr=sp.PIPE,encoding='utf-8',errors='replace')
    if result.returncode:
        (root/'validation-error50.txt').write_text(result.stderr,encoding='utf8')
        print('Validation failed. See',root/'translation-checks-5.0.txt')
        print('Technical log:',root/'validation-error50.txt')
        raise SystemExit(1)
    print('[5/5] Creating Desktop and Start menu shortcuts...',flush=True)
    run(py,'-I','-c',"""from win32com.client import Dispatch
from win32com.shell import shell,shellcon
import sys
from pathlib import Path
w=Dispatch('WScript.Shell')
target=Path(sys.executable).with_name('pythonw.exe')
if not target.is_file():raise RuntimeError('Missing Python GUI runtime')
for folder in [shellcon.CSIDL_DESKTOPDIRECTORY,shellcon.CSIDL_PROGRAMS]:
    shortcut=Path(shell.SHGetFolderPath(0,folder,0,0))/'LinguaLocal.lnk'
    s=w.CreateShortcut(str(shortcut))
    s.TargetPath=str(target)
    s.Arguments='-I -m llwindow'
    s.WorkingDirectory=str(target.parent)
    s.Description='Open LinguaLocal Desktop'
    s.Save()
    saved=w.CreateShortcut(str(shortcut))
    if Path(saved.TargetPath)!=target or saved.Arguments!='-I -m llwindow':
        raise RuntimeError('Shortcut check failed: '+str(shortcut))
    if folder==shellcon.CSIDL_DESKTOPDIRECTORY:desktop=shortcut
import time,os
ready=Path(os.environ['LOCALAPPDATA'])/'LinguaLocal4'/'started50.txt'
ready.unlink(missing_ok=True)
os.startfile(str(desktop))
for _ in range(120):
    if ready.is_file():break
    time.sleep(0.25)
else:raise RuntimeError('Desktop shortcut did not open the app. Close older instances and retry.')
""")
    (root/'complete50.txt').write_text('Setup complete. See translation-checks-5.0.txt for results by model and language.')

if __name__=='__main__':
    try: setup()
    except Exception:
        if root.exists():(root/'install-error50.txt').write_text(traceback.format_exc(),encoding='utf8')
        raise
