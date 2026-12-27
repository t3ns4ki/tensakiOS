#!/usr/bin/env python3
"""Package the unmodified, hash-pinned upstream builds staged by scripts/components."""
from pathlib import Path as P
table = [
('libcava','1.0.0','MIT','fftw iniparser ncurses','cavaroot','cava-1.0.0',''),
('quickshell-git','0.3.2.r1.g9b0f339','LGPL-3.0-only','qt6-declarative qt6-base qt6-wayland jemalloc qt6-svg libpipewire libxcb wayland libdrm mesa cpptrace polkit','qsroot','quickshell','quickshell'),
('python-materialyoucolor','3.0.4','MIT','glibc gcc-libs python python-pillow','mycroot','materialyoucolor-python-3.0.4',''),
('caelestia-cli','1.1.4','GPL-3.0-only','python python-pillow python-materialyoucolor libnotify swappy grim dart-sass wl-clipboard slurp gpu-screen-recorder dconf cliphist fuzzel git ffmpeg','cliroot','caelestia-1.1.4',''),
('caelestia-shell','2.6.0','GPL-3.0-only','caelestia-cli quickshell-git glibc gcc-libs ddcutil brightnessctl libcava networkmanager lm_sensors aubio libpipewire libqalculate power-profiles-daemon ttf-material-symbols-variable ttf-rubik-vf ttf-cascadia-code-nerd qt6-base qt6-declarative qt6-imageformats qt6-multimedia qt6-m3shapes-git swappy fish bash','csroot','caelestia-shell-v2.6.0',''),
('qt6-m3shapes-git','r1.g8a6fe89','Apache-2.0','qt6-base qt6-declarative','m3root','m3shapes-HEAD','qt6-m3shapes'),
('ttf-rubik-vf','2.3.0','OFL-1.1','fontconfig','rubikroot','','')]
for name,version,license,deps,staging,source,alias in table:
    path=P('packages')/name
    path.mkdir(exist_ok=True)
    extra=f"provides=('{alias}')\nconflicts=('{alias}')\n" if alias else ''
    doc=f'    install -Dm644 "$tree/{source}/LICENSE" "$pkgdir/usr/share/licenses/$pkgname/LICENSE"\n' if source else ''
    if name=='caelestia-shell':
        doc+='    python3 "$startdir/../../scripts/caelestia-addon" "$pkgdir"\n'
    if name=='quickshell-git':
        doc+='    test -x "$pkgdir/usr/bin/quickshell"\n    ln -sfn quickshell "$pkgdir/usr/bin/qs"\n'
    (path/'PKGBUILD').write_text(f"""# Generated from scripts/components.py. Build inputs are locked in scripts/sources.lock.
pkgname={name}
pkgver={version}
pkgrel={8 if name=='caelestia-shell' else 2 if name=='quickshell-git' else 1}
pkgdesc='{name} for the tensakiOS Caelestia session'
arch=('x86_64')
license=('{license}')
depends=({' '.join(repr(d) for d in deps.split())})
{extra}options=('!debug')
package() {{
    local tree="$startdir/../../.build"
    cp -a {('--no-preserve=ownership ' if name in ('caelestia-shell','quickshell-git') else '')}"$tree/{staging}/." "$pkgdir/"
{doc}}}
""")
