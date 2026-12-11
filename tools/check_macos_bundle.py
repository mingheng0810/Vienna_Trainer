"""Fail if the Intel bundle contains a Mach-O requiring newer than Sonoma 14.8."""
from pathlib import Path
import subprocess,sys
from macholib.MachO import MachO
from macholib.mach_o import LC_BUILD_VERSION,LC_VERSION_MIN_MACOSX

app=Path(sys.argv[1]);count=0
for path in app.rglob('*'):
    if not path.is_file() or path.is_symlink():continue
    with path.open('rb') as stream: magic=stream.read(4)
    if magic not in (b'\xcf\xfa\xed\xfe',b'\xfe\xed\xfa\xcf',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca'):continue
    binary=MachO(str(path));count+=1
    for header in binary.headers:
        if header.header.cputype!=0x01000007:raise SystemExit(f'Not Intel x86_64: {path.name}')
        for command,data,_ in header.commands:
            version=data.minos if command.cmd==LC_BUILD_VERSION else data.version if command.cmd==LC_VERSION_MIN_MACOSX else None
            if version is not None and version>((14<<16)|(8<<8)):
                raise SystemExit(f'{path.name} requires macOS {version>>16}.{(version>>8)&255}, newer than Sonoma 14.8')
assert count>0
subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
print(f'PASS: {count} Intel Mach-O files, minimum macOS <=14.8, valid ad-hoc signature')
