#!/usr/bin/python3
"""Overlay only project-owned files onto the verified Alpha 3 pseudo-file archive."""
import os, shlex, sys
from pathlib import Path as P
work=P(sys.argv[1])
base=work/'alpha3.pf'
root=P('archiso/airootfs')
changes={str(f.relative_to(root)):f for f in root.rglob('*') if f.is_symlink() or f.is_file()}
branding=P('installer/branding/tensakios')
for name in ['branding.desc','tensaki.qml','stylesheet.qss','show.qml','Morph.js']:
    changes['etc/calamares/branding/tensakios/'+name]=branding/name
changes['etc/calamares/settings.conf']=P('installer/settings.conf')
changes['usr/share/polkit-1/actions/org.tensakios.install.policy']=P('installer/installer.policy')
changes['etc/polkit-1/rules.d/50-tensaki-live.rules']=P('installer/live.rules')
changes['etc/os-release']=P('archiso/live-release')
changes['usr/lib/tensakios/installer']=P('installer/installer')
changes['usr/lib/tensakios/catalog.json']=P('installer/catalog.json')
module='libcalamares_viewmodule_tensaki.so'
changes['usr/lib/calamares/modules/tensaki/'+module]=work/module
trust='usr/share/tensakios/trust/'
for name in ['signer','channel','repo.asc']:
    changes[trust+name]=P('out/alpha4/trust')/name
(work/'image').write_text('0.1-alpha4\n')
changes[trust+'image']=work/'image'
stage=work/'layer'
# Override only the Live autostart in the transient media layer.
autostart="etc/xdg/autostart/tensakios.desktop"
assert (stage/autostart).is_file() and not (stage/autostart).is_symlink()
(stage/autostart).write_bytes(changes[autostart].read_bytes())
obsolete={'etc/systemd/system/multi-user.target.wants/tensaki-keyring.service',trust+'local-only'}
old=tuple('var/lib/pacman/local/tensakios-'+pkg+'-0.1-1' for pkg in ('release','branding','update','settings'))
for pkg in ('release-0.1-4','branding-0.1-2','update-0.1-2','settings-0.1-2'):
    assert (stage/'var/lib/pacman/local'/('tensakios-'+pkg)/'desc').is_file()
staged={str(f.relative_to(stage)) for f in stage.rglob('*')}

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
        if name in changes or name in staged or name in obsolete or name.startswith(old):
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
