#!/usr/bin/python3
"""Overlay only project-owned files onto the verified Alpha 4 pseudo-file archive."""
import os, shlex, sys
from pathlib import Path as P
work=P(sys.argv[1])
base=work/'alpha4.pf'
beta=os.getenv('TENSAKIOS_BETA')=='1'
root=P('archiso/airootfs')
changes={str(f.relative_to(root)):f for f in root.rglob('*') if f.is_symlink() or f.is_file()}
branding=P('installer/branding/tensakios')
for name in ['branding.desc','tensaki.qml','stylesheet.qss','show.qml','Morph.js','LoadingMark.qml','Loading.js']:
    changes['etc/calamares/branding/tensakios/'+name]=branding/name
changes['etc/calamares/branding/tensakios/logo-black.png']=P('branding/logo-black-512.png')
changes['etc/calamares/branding/tensakios/welcome.png']=P('branding/logo-white-1024.png')
changes['etc/calamares/settings.conf']=P('installer/settings.conf')
pacconf=work/'installer.conf'
pacconf.write_text(P('archiso/pacman.conf').read_text().rstrip()+
    '\n[tensakios]\nSigLevel = Required DatabaseRequired TrustedOnly\nServer = file:///var/lib/tensakios/repo/testing/$arch\n')
changes['etc/tensakios/installer.conf']=pacconf
changes['usr/share/polkit-1/actions/org.tensakios.install.policy']=P('installer/installer.policy')
changes['etc/polkit-1/rules.d/50-tensaki-live.rules']=P('installer/live.rules')
changes['etc/os-release']=P('archiso/live-release')
changes['usr/lib/tensakios/installer']=P('installer/installer')
changes['usr/lib/tensakios/catalog.json']=P('installer/catalog.json')
for name in ('hyprland','caelestia','plasma','gnome','m3e'):
    changes['usr/share/tensakios/screens/'+name+'.png']=P('installer/screens',name+'.png')
module='libcalamares_viewmodule_tensaki.so'
changes['usr/lib/calamares/modules/tensaki/'+module]=work/module
trust='usr/share/tensakios/trust/'
for name in ['signer','channel','repo.asc']:
    changes[trust+name]=P('out/beta06/trust' if beta else 'out/alpha5-next/trust')/name
(work/'image').write_text('0.1-alpha5\n')
changes[trust+'image']=work/'image'
if beta:
    for name in ('github','installed.conf','image'):
        changes[trust+name]=P('out/beta06/trust')/name
    assert changes[trust+'image'].read_text().strip()=='0.6-beta'
    primary=pacconf.read_text().replace(
        'file:///var/lib/tensakios/repo/testing/$arch','https://raw.githubusercontent.com/t3ns4ki/tensakiOS/pacman-testing/$arch')
    assert changes[trust+'installed.conf'].read_text() in (primary,primary+'Server = https://cdn.jsdelivr.net/gh/t3ns4ki/tensakiOS@pacman-testing/$arch\n')
stage=work/'layer-next'
# Override only the Live autostart in the transient media layer.
autostart="etc/xdg/autostart/tensakios.desktop"
assert (stage/autostart).is_file() and not (stage/autostart).is_symlink()
(stage/autostart).write_bytes(changes[autostart].read_bytes())
obsolete={'etc/systemd/system/multi-user.target.wants/tensaki-keyring.service',trust+'local-only'}
old=tuple('var/lib/pacman/local/tensakios-'+pkg for pkg in ('release-0.1-4','settings-0.1-2','welcome-0.1-1'))
for name in ['profiles.py','looks.py','tour.py','start.py','gallery.py','ui.py','logic.py','session.py','releases.py','tensaki_icons.py','motion.py','desktop.py','desktop_ui.py']:
    changes['usr/local/lib/tensakios/'+name]=P('apps')/name
live_versions=dict(line.split() for line in (work/'live-packages-next').read_text().splitlines())
for name in ('release','settings','welcome'):
    pkg=name+'-'+live_versions['tensakios-'+name]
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
