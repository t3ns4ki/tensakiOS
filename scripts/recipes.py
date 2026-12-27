#!/usr/bin/env python3
from pathlib import Path
common='hyprland xdg-desktop-portal-hyprland xdg-desktop-portal-gtk xorg-xwayland greetd greetd-tuigreet foot thunar polkit-gnome brightnessctl wl-clipboard grim slurp '
deps={
 'release':'filesystem','branding':'tensakios-release','wallpapers':'tensakios-branding',
 'settings':'tensakios-branding tensakios-wallpapers python python-gobject python-cairo gtk4 polkit pacman-contrib zram-generator power-profiles-daemon',
 'welcome':'tensakios-settings tensakios-software','software':'tensakios-settings flatpak','update':'tensakios-settings>=0.1-2 libnotify','about':'tensakios-settings pciutils','recovery':'tensakios-settings',
 'fastfetch':'tensakios-release fastfetch hyfetch bash','plymouth':'tensakios-branding plymouth',
 'hyprland':'hyprland xdg-desktop-portal-hyprland xdg-desktop-portal-gtk xorg-xwayland greetd greetd-tuigreet foot thunar gvfs blueman nm-connection-editor papirus-icon-theme network-manager-applet pavucontrol libnotify xdg-utils tumbler polkit-gnome brightnessctl wl-clipboard grim slurp waybar fuzzel mako hypridle hyprlock swaybg',
 'caelestia':'hyprland xdg-desktop-portal-hyprland xdg-desktop-portal-gtk xorg-xwayland greetd greetd-tuigreet foot thunar gvfs blueman nm-connection-editor papirus-icon-theme network-manager-applet pavucontrol libnotify xdg-utils tumbler polkit-gnome brightnessctl wl-clipboard grim slurp caelestia-shell=2.6.0 caelestia-cli qt6-m3shapes-git quickshell-git>=0.3.2.r1.g9b0f339-2 mpv',
 'm3e':'tensakios-gnome>=0.6 tensakios-settings>=0.6 papirus-icon-theme breeze-cursors ttf-rubik-vf',
 'gnome':'gnome-shell gnome-tour mutter gnome-settings-daemon xorg-xwayland gvfs gnome-tweaks gnome-bluetooth-3.0 gnome-user-docs xdg-user-dirs-gtk gdm gnome-session gnome-control-center gnome-console gnome-text-editor gnome-software gnome-keyring gnome-system-monitor gnome-calendar gnome-disk-utility nautilus xdg-desktop-portal-gnome gnome-backgrounds',
 'plasma':'plasma-desktop plasma-workspace kwin sddm sddm-kcm systemsettings kscreen kscreenlocker powerdevil bluedevil breeze breeze-gtk ocean-sound-theme plasma-systemmonitor kdeplasma-addons kmenuedit polkit-kde-agent spectacle kwallet-pam kde-cli-tools plasma-integration kinfocenter discover kio-extras xorg-xwayland plasma-nm plasma-pa kde-gtk-config konsole dolphin kate ark breeze-icons xdg-desktop-portal-kde',
}
for name,depends in deps.items():
    directory=Path('packages/tensakios-'+name);directory.mkdir(exist_ok=True)
    if name in ('hyprland','caelestia'):depends+=' tensakios-settings>=0.6'
    if name in ('gnome','plasma'):depends+=' tensakios-settings'
    extra="provides=('neofetch' 'neowofetch')\nconflicts=('neofetch' 'neowofetch')\n" if name=='fastfetch' else ''
    licenses="'GPL-3.0-or-later'"+{'fastfetch':" 'MIT'",'settings':" 'Apache-2.0'"}.get(name,'')
    (directory/'PKGBUILD').write_text(f"""# SPDX-License-Identifier: GPL-3.0-or-later
pkgname=tensakios-{name}
pkgver={'0.6' if name in ('gnome','m3e','settings','release','caelestia','hyprland','plasma') else '0.1'}
pkgrel={1 if name in ('gnome','m3e','settings','release','caelestia','hyprland','plasma') else 6 if name in ('gnome','hyprland','caelestia') else 5 if name in ('release','plasma','welcome') else 2 if name in ('update','branding') else 1}
pkgdesc='tensakiOS {name}'
arch=('any')
license=({licenses})
depends=({' '.join(repr(dep) for dep in depends.split())})
makedepends=('python' 'patch'{" 'librsvg'" if name=='settings' else ''})
{extra}options=('!debug')
package() {{
    python3 "$startdir/../../scripts/payload.py" "$pkgname" "$pkgdir"
}}
""")
