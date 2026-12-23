"""Setup step 5, run with the app's own Python: shortcuts to LinguaLocal.exe, then a launch test.

    pythonw.exe -I install_shortcuts.py <LinguaLocal.exe> <icon>

If the app does not open through LinguaLocal.exe, the shortcuts are recreated to start
pythonw.exe -I -m llwindow directly (the method used up to 5.1) and the app is tried again.
"""
import os,sys,time
from pathlib import Path
from win32com.client import Dispatch
from win32com.shell import shell,shellcon
APP_ID='LinguaLocal.Desktop.50'      # must match SetCurrentProcessExplicitAppUserModelID in llwindow
launcher,icon=Path(sys.argv[1]),sys.argv[2]
pythonw=Path(sys.executable).with_name('pythonw.exe')
root=Path(os.environ['LOCALAPPDATA'])/'LinguaLocal4'
ready=root/'started50.txt'
links=[Path(shell.SHGetFolderPath(0,f,0,0))/'LinguaLocal.lnk' for f in (shellcon.CSIDL_DESKTOPDIRECTORY,shellcon.CSIDL_PROGRAMS)]

def app_id(path):
    """Best effort: lets a pinned taskbar button and the running window share one icon."""
    try:
        import pythoncom
        from win32com.propsys import propsys,pscon
        link=pythoncom.CoCreateInstance(shell.CLSID_ShellLink,None,pythoncom.CLSCTX_INPROC_SERVER,shell.IID_IShellLink)
        persist=link.QueryInterface(pythoncom.IID_IPersistFile);persist.Load(str(path),2)
        store=link.QueryInterface(propsys.IID_IPropertyStore)
        store.SetValue(pscon.PKEY_AppUserModel_ID,propsys.PROPVARIANTType(APP_ID,pythoncom.VT_LPWSTR))
        store.Commit();persist.Save(str(path),True)
    except Exception as exc:print('Note: taskbar grouping not set:',exc,flush=True)

def make(target,arguments):
    w=Dispatch('WScript.Shell')
    for path in links:
        s=w.CreateShortcut(str(path))
        s.TargetPath=str(target);s.Arguments=arguments;s.WorkingDirectory=str(target.parent)
        s.IconLocation=icon;s.Description='Open LinguaLocal Desktop'
        s.Save()
        saved=w.CreateShortcut(str(path))
        if Path(saved.TargetPath)!=target or saved.Arguments!=arguments:raise RuntimeError('Shortcut check failed: '+str(path))
        app_id(path)

def opens(seconds):
    ready.unlink(missing_ok=True)
    try:os.startfile(str(links[0]))
    except OSError as exc:                       # e.g. the file was blocked or quarantined
        print('Could not start:',exc,flush=True);return False
    for _ in range(int(seconds*4)):
        if ready.is_file():return True
        time.sleep(0.25)
    return False

if not pythonw.is_file():raise RuntimeError('Missing Python GUI runtime')
if launcher.is_file():
    make(launcher,'')
    if opens(30):
        print('Started with',launcher,flush=True);sys.exit(0)
    print('WARNING: LinguaLocal.exe did not open the app (blocked by security software?).',flush=True)
    print('Shortcuts now start Python directly. LinguaLocal.exe stays in',launcher.parent,flush=True)
make(pythonw,'-I -m llwindow')
if not opens(30):raise RuntimeError('The Desktop shortcut did not open the app. Close older instances and retry.')
print('Started with',pythonw,flush=True)
