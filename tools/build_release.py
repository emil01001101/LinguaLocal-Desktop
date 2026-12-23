"""Build the release ZIP: python tools/build_release.py

Produces dist/LinguaLocal-Desktop-<version>.zip containing the installer, the
hash-pinned requirements, the application wheel, the documentation and the tests.
Needs: pip (with network access to download setuptools for the build).
"""
import re,subprocess,sys,shutil,tempfile,zipfile
from pathlib import Path
root=Path(__file__).resolve().parent.parent
version=re.search(r'version="([^"]+)"',(root/'src/pyproject.toml').read_text()).group(1)
dist=root/'dist';dist.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    build=Path(tmp)/'src'
    shutil.copytree(root/'src',build,ignore=shutil.ignore_patterns('__pycache__','*.egg-info','build'))
    subprocess.run([sys.executable,'-m','pip','wheel','--disable-pip-version-check','-q','--no-deps','-w',tmp,str(build)],check=True)
    wheel=next(Path(tmp).glob(f'lingualocal_desktop-{version}-py3-none-any.whl'))
    target=dist/f'LinguaLocal-Desktop-{version}.zip'
    files=['Install.cmd','install.py','requirements.txt','README.md','CHANGELOG.md','LICENSE']
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for name in files:
            if (root/name).exists():z.write(root/name,name)
        for folder in ('docs','tests','src'):
            for path in sorted((root/folder).rglob('*')):
                if path.is_file() and '__pycache__' not in path.parts and 'egg-info' not in str(path):
                    z.write(path,path.relative_to(root).as_posix())
        z.write(wheel,wheel.name)
print(target)
