"""Build the release ZIP: python tools/build_release.py

Produces dist/LinguaLocal-Desktop-<version>.zip containing the installer, the
hash-pinned requirements, the application wheel, the documentation, the tests and the evaluation set.
Needs: pip (with network access to download setuptools for the build) and, for
LinguaLocal.exe, the MinGW-w64 cross compiler (apt install gcc-mingw-w64-x86-64).
"""
import re,subprocess,sys,shutil,tempfile,zipfile
from pathlib import Path
root=Path(__file__).resolve().parent.parent
def contents():
    """Repository files in the ZIP. Evaluation results stay out: they hold message text."""
    files=['Install.cmd','install.py','install_shortcuts.py','requirements.txt','README.md','CHANGELOG.md','LICENSE']
    found=[root/name for name in files if (root/name).exists()]
    for folder in ('docs','tests','src','launcher','eval'):
        found+=[path for path in sorted((root/folder).rglob('*')) if path.is_file() and '__pycache__' not in path.parts
                and 'egg-info' not in str(path) and root/'eval/results' not in path.parents]
    return found
def main():
    version=re.search(r'version="([^"]+)"',(root/'src/pyproject.toml').read_text()).group(1)
    dist=root/'dist';dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        build=Path(tmp)/'src'
        shutil.copytree(root/'src',build,ignore=shutil.ignore_patterns('__pycache__','*.egg-info','build'))
        subprocess.run([sys.executable,'-m','pip','wheel','--disable-pip-version-check','-q','--no-deps','-w',tmp,str(build)],check=True)
        wheel=next(Path(tmp).glob(f'lingualocal_desktop-{version}-py3-none-any.whl'))
        target=dist/f'LinguaLocal-Desktop-{version}.zip'
        launcher=Path(tmp)/'LinguaLocal.exe'
        subprocess.run(['sh',str(root/'launcher/build.sh'),version,str(launcher)],check=True)
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for path in contents():z.write(path,path.relative_to(root).as_posix())
            z.write(wheel,wheel.name)
            z.write(launcher,'LinguaLocal.exe')
    print(target)
if __name__=='__main__':main()
