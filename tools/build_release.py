"""Build on each target OS; share the version and source between both packages."""
from pathlib import Path
import ast
import platform
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]

def version():
    for node in ast.parse((ROOT/'main.py').read_text(encoding='utf-8')).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError('VERSION missing in main.py')

def main():
    release=version()
    if sys.platform not in ('win32','darwin'):
        raise SystemExit('Build on Windows or macOS.')
    if sys.platform=='darwin' and platform.machine()!='x86_64':
        raise SystemExit('Intel package requires x86_64 Python on an Intel Mac / x86_64 build host.')
    name=f'Vienna_Trainer_MH_{release}'
    args=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--windowed',
          '--name',name,'--distpath',str(ROOT/'dist'),
          '--workpath',str(ROOT/'build'/'dual'), '--specpath',str(ROOT/'build'),
          '--add-data',str(ROOT/'assets')+':assets']
    if sys.platform=='darwin':
        args += ['--collect-data','pygame','--onedir','--target-arch','x86_64','--osx-bundle-identifier',
                 'com.mingheng0810.vienna-trainer','--icon',str(ROOT/'assets'/'mh-icon.icns')]
    else:
        # Preserve the existing Windows SDL de-duplication in the reviewed spec.
        spec=(ROOT/'Vienna_Trainer.spec').read_text(encoding='utf-8')
        spec=spec.replace("name='Vienna_Trainer'",f'name={name!r}')
        temporary=ROOT/'Vienna_Trainer_release.spec'
        if temporary.exists():
            raise SystemExit('Temporary release spec exists; inspect before replacing.')
        try:
            temporary.write_text(spec,encoding='utf-8')
            subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--clean',
                            '--distpath',str(ROOT/'dist'),'--workpath',str(ROOT/'build'/'dual'),
                            str(temporary)],cwd=ROOT,check=True)
        finally:
            temporary.unlink(missing_ok=True)
        print(ROOT/'dist'/(name+'.exe'))
        return
    subprocess.run(args+[str(ROOT/'main.py')],cwd=ROOT,check=True)
    app=ROOT/'dist'/(name+'.app')
    import plistlib
    info=app/'Contents'/'Info.plist'
    data=plistlib.loads(info.read_bytes())
    data['CFBundleShortVersionString']=release.lstrip('vV')
    data['CFBundleVersion']=release.lstrip('vV')
    data['LSMinimumSystemVersion']='14.0'
    data['NSHighResolutionCapable']=True
    data['NSPrincipalClass']='NSApplication'
    info.write_bytes(plistlib.dumps(data))
    # Re-sign after adjusting metadata. This is ad-hoc, not Apple notarization.
    subprocess.run(['codesign','--force','--deep','--sign','-',str(app)],check=True)
    package=ROOT/'dist'/f'{name}_macOS_Intel.zip'
    subprocess.run(['ditto','-c','-k','--sequesterRsrc','--keepParent',str(app),str(package)],check=True)
    print(package)

if __name__=='__main__': main()
