#!/usr/bin/env python3
"""Resolve profiles against signed local repo and Arch databases without installing."""
from pathlib import Path as P
import argparse, itertools, runpy, subprocess as sp, tempfile, shutil, os
a=argparse.ArgumentParser()
a.add_argument('sync',type=P,help='directory with Arch core.db and extra.db')
a.add_argument('keyring',type=P,help='pacman read-only verification keyring with signer trusted')
a.add_argument('profiles',nargs='*')
a.add_argument('--all-options', action='store_true')
a.add_argument('--multi', action='store_true',help='resolve all nonempty desktop subsets with all three kernels')
a.add_argument('--metadata',type=P,help='optional DB index with ISIZE and CSIZE for capacity planning')
a.add_argument('--root',default='out',type=P)
a.add_argument('--kernel',default='linux')
args=a.parse_args()
mod=runpy.run_path('installer/installer')
c=mod['C']
channel=(args.root/'trust/channel').read_text().strip()
repo=(args.root/'repository'/channel/'x86_64').resolve()
with tempfile.TemporaryDirectory() as td:
    base=P(td);db=base/'sync'; db.mkdir()
    for name in ['core.db','extra.db']:
        shutil.copyfile(args.sync/name,db/name)
    for ext in ['db','db.sig']:
        name='tensakios.'+ext
        shutil.copyfile(repo/name,db/name)
    conf=base/'config'
    conf.write_text(P('archiso/pacman.conf').read_text()+'\n[tensakios]\nSigLevel = Required DatabaseRequired TrustedOnly\nServer = '+repo.as_uri()+'\n')
    subsets=([name] for name in (args.profiles or c['profiles']))
    if args.multi:
        subsets=(list(combo) for n in range(1,len(c['profiles'])+1) for combo in itertools.combinations(c['profiles'],n))
    for desktops in subsets:
        profile=desktops[0]
        req={k:v[0] for k,v in c.items() if isinstance(v,list)}
        req.update(profiles=profile,desktops=desktops,zone='Asia/Almaty',user='tester',lowercase=True,nvidia=args.all_options,apps=c['apps'] if args.all_options else [],kernel=c['kernel'] if args.multi or args.all_options else args.kernel)
        pkg=mod['packages'](req)
        names=sp.check_output(['pacman','--config',str(conf),'--gpgdir',str(args.keyring.resolve()),'--dbpath',td,'--logfile',str(base/'log'),'-Sp','--print-format','%n','--noconfirm','--',*pkg],text=True).splitlines()
        mod['validate_packages'](set(names),req)
        if args.root.name in ('alpha5','alpha5-next','beta','beta06','next'):
            required={'gnome':['gdm','mutter','gnome-shell','nautilus','gnome-control-center'],
                      'plasma':['sddm','plasma-workspace','kwin','dolphin','systemsettings'],
                      'hyprland':['greetd','hyprland','foot','waybar','thunar','hyprlock'],
                      'caelestia':['greetd','caelestia-shell','caelestia-cli','quickshell-git','hyprland','thunar']}
            if args.root.name=='beta06':required['gnome'].append('gnome-tour')
            required['m3e']=required['gnome']+['tensakios-m3e','papirus-icon-theme','breeze-cursors']
            for desktop in desktops:assert set(required[desktop]).issubset(set(names))
            if 'caelestia' not in desktops:assert not set(names)&{'caelestia-shell','caelestia-cli','quickshell','quickshell-git'}
            assert set(names)&{'gdm','sddm','greetd','plasma-login-manager'}=={required[p][0] for p in desktops}|{mod['login_for'](req)}
            assert 'archlinux-keyring' in names
        print('+'.join(desktops),'+'.join(mod['kernels_for'](req)),len(names),'packages, login',mod['login_for'](req),flush=True)
        if args.metadata:
            import json
            meta=json.loads(args.metadata.read_text())
            for field in ('ISIZE','CSIZE'):
                total=sum(int(meta[n][field][0]) for n in names if n in meta)
                print('Arch',field,round(total/1024**3,2),'GiB')
