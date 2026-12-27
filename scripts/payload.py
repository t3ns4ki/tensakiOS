#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install only the enumerated sources. No copying from home directories."""
from pathlib import Path as P
import os,shutil,sys,subprocess
BASE=P(__file__).resolve().parents[1]
def stage(name,root):
    assert root.is_absolute() and root!=P('/')
    def copy(source,target,mode=0o644):
        src=BASE/source; dest=root/target
        assert not src.is_symlink() and src.is_file() and root in dest.parents
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
        dest.chmod(mode)
    def write(target,code,mode=0o644):
        p=root/target;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(code);p.chmod(mode)
    def launcher(key,command):
        write('usr/bin/tensaki-'+key,'#!/bin/sh\nexec /usr/bin/python3 /usr/lib/tensakios/'+command+' "$@"\n',0o755)
    share='usr/share/tensakios/'
    if name=='release':
        copy('packages/tensakios-release/os-release','etc/os-release')
        copy('LICENSE','usr/share/licenses/tensakios-release/LICENSE')
    elif name=='branding':
        for file in (BASE/'branding').glob('*.*'):
            if file.suffix in ('.svg','.png'):copy(file,share+file.name)
        copy('branding/symbol-white.svg','usr/share/icons/hicolor/scalable/apps/tensakios.svg')
        for size in (16,24,32,48,64,96,128,192,256,512):
            copy(f'branding/symbol-white-{size}.png',f'usr/share/icons/hicolor/{size}x{size}/apps/tensakios.png')
        copy('themes/grub/branding.cfg','etc/default/grub.d/40-tensakios.cfg')
    elif name=='wallpapers':
        walls=list((BASE/'wallpapers').glob('*.png'))
        assert len(walls)==20
        for wallpaper in walls:copy(wallpaper,'usr/share/backgrounds/tensakios/'+wallpaper.name)
    elif name=='plymouth':
        dest='usr/share/plymouth/themes/tensakios/'
        for f in ['tensakios.script','tensakios.plymouth',*[f'frame-{i}.png' for i in range(24)]]:copy('plymouth/'+f,dest+f)
        copy('branding/logo-white-1024.png',dest+'logo.png')
        write('etc/mkinitcpio.conf.d/50-tensakios.conf','''# Place Plymouth after device discovery, retaining the current hook array.
for n in "${!HOOKS[@]}"; do
    if [[ ${HOOKS[n]} == udev || ${HOOKS[n]} == systemd ]]; then
        if [[ " ${HOOKS[*]} " != *" plymouth "* ]]; then
            HOOKS=("${HOOKS[@]:0:n+1}" plymouth "${HOOKS[@]:n+1}")
        fi
        break
    fi
done
''')
    elif name=='fastfetch':
        copy('branding/ascii/normal.txt','usr/share/fastfetch/logos/tensakios')
        copy('upstream/fastfetch/config.jsonc','etc/xdg/fastfetch/config.jsonc')
        copy('upstream/hyfetch/vendor/neofetch','usr/bin/neofetch',0o755)
        subprocess.run(['patch','-s','-p1','-i',str(BASE/'upstream/hyfetch/tensakios.patch')],cwd=root/'usr/bin',check=True)
        (root/'usr/bin/neowofetch').symlink_to('neofetch')
        copy('upstream/hyfetch/vendor/LICENSE.md','usr/share/licenses/tensakios-fastfetch/Neowofetch')
    elif name=='m3e':
        src='desktop-profiles/m3e/'
        for theme,ink in [('light','white'),('dark','black')]:
            copy(f'branding/symbol-{ink}.svg','usr/share/gnome-shell/extensions/m3e@tensakios/'+theme+'.svg')
        for f in ('extension.js','metadata.json','palette.js','dock.js','style.js'):
            copy(src+'m3e@tensakios/'+f,'usr/share/gnome-shell/extensions/m3e@tensakios/'+f)
        for f,dst in [('tensakim3e.desktop','share/wayland-sessions/'),
                      ('tensakim3e.session','share/gnome-session/sessions/'),
                      ('tensakim3e.conf','lib/systemd/user/gnome-session@tensakim3e.target.d/'),
                      ('tensakim3e.json','share/gnome-shell/modes/')]:
            copy(src+'session/'+f,'usr/'+dst+f)
        copy(src+'session/tensaki-m3e','usr/bin/tensaki-m3e',0o755)
        copy(src+'org.tensakios.m3e.gschema.xml','usr/share/glib-2.0/schemas/org.tensakios.m3e.gschema.xml')
    elif name in ('gnome','plasma','hyprland','caelestia'):
        if name in ('hyprland','caelestia'):
            title='Hyprland Pure' if name=='hyprland' else 'Hyprland + Caelestia'
            write(f'usr/share/wayland-sessions/tensakios-{name}.desktop',f"""[Desktop Entry]
Name={title}
Type=Application
Exec=/usr/bin/tensaki-hypr {name}
TryExec=/usr/bin/tensaki-hypr
DesktopNames=Hyprland
""")
        if name=='gnome':
            for ext in ('lock@tensakios','tiles@tensakios'):
                for f in (BASE/'desktop-profiles/gnome'/ext).iterdir():
                    copy(f,'usr/share/gnome-shell/extensions/'+ext+'/'+f.name)
            copy('branding/logo-white-256.png','usr/share/gnome-shell/extensions/lock@tensakios/wordmark.png')
            copy('desktop-profiles/gnome/org.tensakios.windows.gschema.xml','usr/share/glib-2.0/schemas/org.tensakios.windows.gschema.xml')
            for f in ('metadata.json','extension.js'):
                copy('desktop-profiles/gnome/tensaki-icons@tensakios/'+f,'usr/share/gnome-shell/extensions/tensaki-icons@tensakios/'+f)
            copy('desktop-profiles/gnome/90_tensakios.gschema.override','usr/share/glib-2.0/schemas/90_tensakios.gschema.override')
        elif name=='plasma':
            copy('desktop-profiles/plasma/start.js',share+'plasma-start.js')
            for f in ('metadata.json','contents/code/main.js'):
                copy('desktop-profiles/plasma/tiles/'+f,'usr/share/kwin/scripts/tensakitiles/'+f)
            copy('desktop-profiles/plasma/tensakios.colors','usr/share/color-schemes/tensakios.colors')
            for f,d in [('metadata.json','metadata.json'),('tensakios.colors','colors')]:
                copy('desktop-profiles/plasma/'+f,'usr/share/plasma/desktoptheme/tensakios/'+d)
        elif name=='caelestia':
            for f in ('tensaki-caelestia','tensaki-shelf'):
                copy('desktop-profiles/caelestia/'+f,'usr/bin/'+f,0o755)
            write('usr/share/applications/tensaki-launchpad.desktop','[Desktop Entry]\nType=Application\nName=Launchpad\nExec=tensaki-shelf\nIcon=tensakios\nCategories=Utility;\n')
            copy('desktop-profiles/caelestia/shell.json',share+'caelestia.json')
        else:
            for f,d in [('waybar.jsonc','waybar/config.jsonc'),('style.css','waybar/style.css'),('hyprlock.conf','hypr/hyprlock.conf'),('hypridle.conf','hypr/hypridle.conf')]:
                copy('desktop-profiles/hyprland/'+f, 'etc/skel/.config/'+d)
            launcher('power','session.py --power')
    elif name in ('settings','welcome','software','update','about','recovery'):
        if name=='settings':
            for f in ('tour.py','start.py','gallery.py','looks.py','profiles.py','session.py','ui.py','logic.py','releases.py','tensaki_icons.py','motion.py','desktop.py','desktop_ui.py'):copy('apps/'+f,'usr/lib/tensakios/'+f)
            subprocess.run([BASE/'scripts/app-icons',root],check=True)
            write('etc/xdg/autostart/tensaki-icons.desktop','[Desktop Entry]\nType=Application\nName=tensakiOS\nExec=tensaki-session --icons\nOnlyShowIn=GNOME;KDE;\nNoDisplay=true\n')
            for f in ('tokens.json','shapes.json','loading.json'):copy('themes/'+f,share+f)
            copy('themes/m3shapes/LICENSE','usr/share/licenses/tensakios-settings/m3shapes')
            copy('themes/zram.conf','usr/lib/systemd/zram-generator.conf.d/50-tensakios.conf')
            copy('apps/manage','usr/lib/tensakios/manage',0o755)
            copy('apps/manage.policy','usr/share/polkit-1/actions/org.tensakios.manage.policy')
            copy('apps/autostart.desktop','etc/xdg/autostart/tensakios.desktop')
            copy('desktop-profiles/hyprland/tensaki-waybar.service','usr/lib/systemd/user/tensaki-waybar.service')
            copy('desktop-profiles/hyprland.lua',share+'hyprland.lua')
            copy('desktop-profiles/tensaki-hypr','usr/bin/tensaki-hypr',0o755)
            copy('desktop-profiles/greetd.toml',share+'greetd.toml')
            launcher('session','session.py')
            launcher('start','start.py')
            launcher('tour','tour.py')
            write('usr/share/applications/tensaki-tour.desktop','''[Desktop Entry]
Type=Application
Name=tensakiOS Tour
Name[ru]=Тур по tensakiOS
Exec=tensaki-tour
Icon=tensakios
StartupWMClass=org.tensakios.tour
Categories=Utility;
Terminal=false
''')
            launcher('personalize','ui.py personalize')
            subprocess.run([BASE/'scripts/look-assets',root],check=True)
            entry="""[Desktop Entry]
Type=Application
Name=tensaki Start
Name[ru]=Пуск
Exec=tensaki-start
StartupWMClass=org.tensakios.start
Icon=tensakios
Categories=Utility;
X-KDE-Shortcuts=Meta+Shift+Space
Terminal=false
"""
            for folder in ('applications','kglobalaccel'):
                write('usr/share/'+folder+'/tensaki-start.desktop',entry)
        if name=='update':launcher('releases','releases.py')
        launcher(name,'ui.py '+name)
        categories={'settings':'Settings','welcome':'Utility','software':'System','update':'System','about':'System','recovery':'System'}
        generic=dict(settings='Settings',welcome='First steps',software='Applications',update='System Update',about='System information',recovery='Recovery')[name]
        write(f'usr/share/applications/tensaki-{name}.desktop',f"""[Desktop Entry]
Type=Application
Name=tensaki {name.title()}
GenericName={generic}
Exec=tensaki-{name}
Icon=tensakios
Categories={categories[name]};
Terminal=false
""")
    else:raise ValueError(name)
if __name__=='__main__':stage(sys.argv[1].removeprefix('tensakios-'),P(sys.argv[2]))
