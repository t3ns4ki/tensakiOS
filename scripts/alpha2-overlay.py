"""Apply only Live changes to the pseudo-file export of the first 0.1 image."""
from pathlib import Path as P
import sys,shlex
work=P(sys.argv[1])
pf=work/'base.pf'
root=P('archiso/airootfs')
changes={str(f.relative_to(root)):f for f in root.rglob('*') if f.is_symlink() or f.is_file()}
changes['etc/calamares/branding/tensakios/branding.desc']=P('installer/branding/tensakios/branding.desc')
changes['etc/os-release']=work/'os-release'
(work/'os-release').write_text(P('packages/tensakios-release/os-release').read_text().replace('0.1 Alpha','0.1 Alpha 2'))
existing=set()
with pf.open('r+b') as stream:
    while True:
        pos=stream.tell()
        line=stream.readline()
        if line.startswith(b'# START OF DATA'):break
        if not line:raise ValueError('incomplete export')
        name=line.split(b' ',1)[0].decode()
        existing.add(name)
        if name in changes:
            stream.seek(pos)
            stream.write(b'#')
            stream.seek(pos+len(line))
with (work/'overlay.pf').open('w') as fp:
    for name,src in sorted(changes.items()):
        for folder in reversed(P(name).parents):
            if str(folder)!='.' and str(folder) not in existing:
                print(folder,'d 755 0 0',file=fp)
                existing.add(str(folder))
        if src.is_symlink():
            print(name,'s 777 0 0',src.readlink(),file=fp)
        else:
            mode='755' if name.startswith('usr/local/bin/') or name.endswith('/autostart') else '644'
            print(name,'f',mode,'0 0 cat',shlex.quote(str(src.resolve())),file=fp)
