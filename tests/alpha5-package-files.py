#!/usr/bin/python3
"""Compare the actual signed testing archives with this snapshot's reviewed sources."""
import hashlib,json,subprocess as sp,sys,struct,xml.etree.ElementTree as ET
from pathlib import Path as P
if sys.argv[1:] not in ([],['--next']):sys.exit('usage: alpha5-package-files.py [--next]')
upcoming=sys.argv[1:]==['--next']
repo=P('out/alpha5-next' if upcoming else 'out/alpha5')/'repository/testing/x86_64'
# Reviewed files as shipped on a77c9342f360, predating the adaptive icon update.
snapshot={
    'desktop-profiles/tensaki-hypr':'57b3b827c992bc093160d0e8e0f69d6de627ef228a1a04de1ea383d18dc4e6d0',
    'apps/session.py':'f13f5b355097f79f9278e1d843084db8d81559443f3a594f714e9bcfa3b422ca',
    'apps/ui.py':'c6c48cb074d140656372680a1af94347f5c576b0ca153a42643c2f2f737a1116',
    'desktop-profiles/hyprland.lua':'120c4ff1c6024ca773713e88b4e13881247fd9f2baf33c82457ea6734b362267',
    'desktop-profiles/caelestia/TensakiShelf.qml':'fc1adfe9b61572bec053c8aa1a6fe61ce47e593e9c06709afd0f689463125d8c',
}
def archive(package):
    file,=repo.glob(package+'-*.pkg.tar.zst')
    return file
def extract(package,path):
    return sp.check_output(['bsdtar','-xOf',archive(package),path])
def same(package,inside,source):
    expected=snapshot[source] if not upcoming and source in snapshot else hashlib.sha256(P(source).read_bytes()).hexdigest()
    if hashlib.sha256(extract(package,inside)).hexdigest()!=expected:raise ValueError('mismatch '+package+' /'+inside)
    print('OK',package,inside)
for name in ('session.py','ui.py','releases.py','logic.py'):
    same('tensakios-settings','usr/lib/tensakios/'+name,'apps/'+name)
for name in ('hyprland.lua','greetd.toml'):
    same('tensakios-settings','usr/share/tensakios/'+name,'desktop-profiles/'+name)
same('tensakios-settings','usr/bin/tensaki-hypr','desktop-profiles/tensaki-hypr')
same('tensakios-hyprland','etc/skel/.config/waybar/config.jsonc','desktop-profiles/hyprland/waybar.jsonc')
for name in ('tensaki-caelestia','tensaki-shelf'):
    same('tensakios-caelestia','usr/bin/'+name,'desktop-profiles/caelestia/'+name)
same('tensakios-caelestia','usr/share/tensakios/caelestia.json','desktop-profiles/caelestia/shell.json')
qs='etc/xdg/quickshell/caelestia/'
if upcoming:
    for profile in ('hyprland','caelestia'):
        entry=extract('tensakios-'+profile,'usr/share/wayland-sessions/tensakios-'+profile+'.desktop').decode().splitlines()
        assert 'Exec=/usr/bin/tensaki-hypr '+profile in entry and 'DesktopNames=Hyprland' in entry
        assert 'depend = tensakios-settings>=0.1-9' in extract('tensakios-'+profile,'.PKGINFO').decode()
        print('OK',profile,'Wayland login entry')
    same('tensakios-settings','usr/lib/tensakios/tensaki_icons.py','apps/tensaki_icons.py')
    same('tensakios-settings','usr/lib/tensakios/motion.py','apps/motion.py')
    for name in ('desktop.py','desktop_ui.py'):
        same('tensakios-settings','usr/lib/tensakios/'+name,'apps/'+name)
    for name in ('loading.json','shapes.json'):
        same('tensakios-settings','usr/share/tensakios/'+name,'themes/'+name)
    for name in ('metadata.json','extension.js'):
        same('tensakios-gnome','usr/share/gnome-shell/extensions/tensaki-icons@tensakios/'+name,
             'desktop-profiles/gnome/tensaki-icons@tensakios/'+name)
    same('tensakios-gnome','usr/share/glib-2.0/schemas/90_tensakios.gschema.override','desktop-profiles/gnome/90_tensakios.gschema.override')
    assert b'Exec=tensaki-session --icons' in extract('tensakios-settings','etc/xdg/autostart/tensaki-icons.desktop')
    assert b'Colours.light' in extract('caelestia-shell',qs+'modules/launcher/items/AppItem.qml')
    for mode,mark in [('light','black'),('dark','white')]:
        svg=ET.fromstring(extract('tensakios-settings','usr/share/icons/hicolor/scalable/apps/tensakios-'+mode+'.svg'))
        ref=ET.parse('branding/symbol-'+mark+'.svg').getroot()
        assert ET.tostring(svg.find('{*}g'))==ET.tostring(ref.find('{*}g'))
        for size in (16,24,32,48,64,96,128,192,256,512):
            png=extract('tensakios-settings',f'usr/share/icons/hicolor/{size}x{size}/apps/tensakios-{mode}.png')
            assert png[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',png[16:24])==(size,size)
        print('OK',mode,mark,'original symbol geometry, SVG + 10 PNGs')
same('caelestia-shell',qs+'tensaki/TensakiShelf.qml','desktop-profiles/caelestia/TensakiShelf.qml')
same('caelestia-shell',qs+'tensaki/Morph.js','installer/branding/tensakios/Morph.js')
if b'source: "tensaki/TensakiShelf.qml"' not in extract('caelestia-shell',qs+'shell.qml'):raise ValueError('missing Loader')
if b'root.keepWarm' not in extract('caelestia-shell',qs+'modules/sidebar/Wrapper.qml'):raise ValueError('old sidebar')
links=sp.check_output(['bsdtar','-tvf',archive('quickshell-git'),'usr/bin/qs','usr/bin/quickshell']).splitlines()
if not any(s.startswith(b'l') and s.endswith(b'usr/bin/qs -> quickshell') for s in links):raise ValueError('qs symlink')
if not any(s.startswith(b'-rwx') and s.endswith(b'usr/bin/quickshell') for s in links):raise ValueError('missing executable')
print('OK Loader, sidebar and executable quickshell with relative qs link')
for name,profile in json.loads(P('installer/catalog.json').read_text())['profiles'].items():
    meta=extract('tensakios-'+name,'.PKGINFO').decode().splitlines()
    if 'depend = '+profile['service'] not in meta:raise ValueError(name+' display manager')
    if name=='hyprland' and any('quickshell' in s or 'caelestia' in s for s in meta):raise ValueError('mixed desktops')
    print('OK',name,profile['service'])
