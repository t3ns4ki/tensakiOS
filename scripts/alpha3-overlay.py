#!/usr/bin/python3
"""Overlay only project-owned files onto the verified Alpha 2 pseudo-file archive."""
import os, shlex, sys
from pathlib import Path as P
work=P(sys.argv[1])
base=work/'base.pf'
root=P('archiso/airootfs')
changes={str(f.relative_to(root)):f for f in root.rglob('*') if f.is_symlink() or f.is_file()}
branding=P('installer/branding/tensakios')
for name in ['branding.desc','tensaki.qml','stylesheet.qss','show.qml']:
    changes['etc/calamares/branding/tensakios/'+name]=branding/name
changes['etc/os-release']=P('archiso/live-release')
changes['usr/lib/tensakios/installer']=P('installer/installer')
changes['usr/lib/tensakios/catalog.json']=P('installer/catalog.json')
module='libcalamares_viewmodule_tensaki.so'
changes['usr/lib/calamares/modules/tensaki/'+module]=P('.build/cbuild/src/modules/tensaki')/module
trust='usr/share/tensakios/trust/'
for name in ['signer','channel','repo.asc','local-only']:
    changes[trust+name]=P('out/alpha3/trust')/name
(work/'image').write_text('0.1-alpha3\n')
changes[trust+'image']=work/'image'
# Keep the original pacman-managed Live binaries untouched. Ship updated userland
# in /usr/local for this remaster. New installs receive the actual signed packages.
for name in ['ui.py','logic.py','session.py','releases.py']:
    changes['usr/local/lib/tensakios/'+name]=P('apps')/name
changes['usr/local/bin/tensaki-releases']=P('apps/releases.py')
(work/'update').write_text('#!/bin/sh\nexec /usr/bin/python3 /usr/local/lib/tensakios/ui.py update\n')
changes['usr/local/bin/tensaki-update']=work/'update'
stage=work/'root'
staged={str(f.relative_to(stage)) for f in stage.rglob('*')}
staged.update(line.split(' ',1)[0] for line in (work/'large.pf').read_text().splitlines())
for path in set(changes)&staged:
    if changes[path].is_symlink() or changes[path].read_bytes()!=(stage/path).read_bytes():
        raise SystemExit('Conflicting files in Live staging: '+path)
    del changes[path]
existing=set(staged)
for name,src in changes.items():
    if not (src.is_symlink() or src.is_file()):raise SystemExit('Missing '+str(src))
with base.open('r+b') as stream:
    while True:
        pos=stream.tell()
        line=stream.readline()
        if line.startswith(b'# START OF DATA'):break
        if not line:raise ValueError('incomplete export')
        if line.startswith(b'#'):continue
        name=line.split(b' ',1)[0].decode()
        if name in changes or name in staged:
            stream.seek(pos)
            stream.write(b'#')
            stream.seek(pos+len(line))
        else:existing.add(name)
with (work/'overlay.pf').open('w') as out:
    for name,src in sorted(changes.items()):
        for parent in reversed(P(name).parents):
            path=str(parent)
            if path!='.' and path not in existing:
                print(path,'d 755 0 0',file=out)
                existing.add(path)
        if src.is_symlink():print(name,'s 777 0 0',src.readlink(),file=out)
        else:
            executable=(name.startswith('usr/local/bin/') or name.endswith(('/autostart','/installer','.so')))
            print(name,'f','755' if executable else '644','0 0 cat',shlex.quote(str(src.resolve())),file=out)
