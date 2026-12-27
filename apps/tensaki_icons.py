# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-user, event-driven XDG application icons. The system icon stays intact."""
from pathlib import Path
import configparser
import json
import os
import re

APPS = ('welcome','settings','software','update','about','recovery')
ENTRIES = {'tensaki-'+key+'.desktop' for key in (*APPS,'launchpad','start','tour')} | {'tensakios-install.desktop'}
MARKER = 'X-tensakios-managed=true'
MODES = ('dark','light')


def mode_for(edition, fallback, gnome, kde, scheme):
    if edition == 'plasma':
        data = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            data.read(kde, encoding='utf-8')
            rgb = data.get('Colors:Window','BackgroundNormal',fallback='')
            if re.fullmatch(r'\s*\d{1,3}(?:\s*,\s*\d{1,3}){2,3}\s*',rgb):
                r,g,b = map(int,rgb.split(',')[:3])
                if max(r,g,b) <= 255:
                    return 'light' if .2126*r + .7152*g + .0722*b >= 128 else 'dark'
            preset = data.get('General','ColorScheme',fallback='').lower()
            if 'light' in preset or preset=='breeze':return 'light'
            if 'dark' in preset or preset=='tensakios':return 'dark'
        except (OSError,UnicodeError,configparser.Error):
            pass
    elif edition == 'caelestia':
        try:
            mode = json.loads(scheme.read_text())['mode']
            if mode in MODES:return mode
        except (OSError,ValueError,TypeError,KeyError):
            pass
    elif gnome in ('prefer-dark','prefer-light','default'):
        return 'dark' if gnome=='prefer-dark' else 'light'
    return fallback


def refresh(source, target, mode, lower, save, caption):
    """Shadow only the distribution's own identifiers. Never replace a custom shortcut."""
    if mode not in MODES:raise ValueError(mode)
    changed = False
    for basename in sorted(ENTRIES):
        src, dst = source/basename, target/basename
        if dst.is_symlink() or (dst.exists() and not dst.is_file()):continue
        old = dst.read_text() if dst.exists() else None
        if old is not None and MARKER not in old.splitlines():continue
        text = src.read_text() if src.is_file() else ''
        if 'Icon=tensakios' not in text.splitlines():
            if old is not None:
                dst.unlink()
                changed = True
            continue
        text = re.sub(r'^Icon=tensakios$', 'Icon=tensakios-'+mode, text, flags=re.M)
        key = src.stem.removeprefix('tensaki-')
        if key in APPS and 'StartupWMClass=' not in text:
            text = text.rstrip()+'\nStartupWMClass=org.tensakios.'+key+'\n'
        if lower:
            text = re.sub(r'^(GenericName(?:\[[^\]]+\])?=)(.*)$',lambda m:m[1]+caption(m[2]),text,flags=re.M)
        text = text.rstrip()+'\n'+MARKER+'\n'
        if old != text:
            save(dst,text)
            changed = True
    return changed


def watch(session):
    """One listener per Wayland session. No timers other than the event debounce."""
    import fcntl, socket
    from gi.repository import Gio, GLib
    display = os.environ.get('WAYLAND_DISPLAY')
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])
    if not display:return
    lock = (runtime/('tensaki-icons-'+Path(display).name+'.lock')).open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return
    # Compositor closure terminates the listener even when a TTY is still logged in.
    link = socket.socket(socket.AF_UNIX)
    link.connect(str(runtime/display))
    loop = GLib.MainLoop()
    GLib.io_add_watch(link.fileno(),GLib.PRIORITY_DEFAULT, GLib.IO_HUP | GLib.IO_ERR, lambda *_:loop.quit())
    edition = session.edition_for(session.settings())
    scheme = Path(os.environ.get('XDG_STATE_HOME',Path.home()/'.local/state'))/'caelestia/scheme.json'
    kde = session.CONFIG/'kdeglobals'
    gnome = None
    pending = 0
    def update():
        nonlocal pending
        pending = 0
        data = session.settings()
        mode = mode_for(edition,data['theme'],gnome.get_string('color-scheme') if gnome else '',kde,scheme)
        session.icons(data,mode)
        return False
    def schedule(*args):
        nonlocal pending
        if pending:GLib.source_remove(pending)
        pending = GLib.timeout_add(230,update)
    if edition in ('gnome','m3e','hyprland','labwc'):
        schemas = Gio.SettingsSchemaSource.get_default()
        if schemas and schemas.lookup('org.gnome.desktop.interface',True):
            gnome = Gio.Settings.new('org.gnome.desktop.interface')
            gnome.connect('changed::color-scheme',schedule)
    listeners = []
    def listen(folder, relevant):
        monitor = Gio.File.new_for_path(str(folder)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES,None)
        def notify(_monitor, file, other, _event):
            if any(f and relevant(f.get_basename()) for f in (file,other)):schedule()
        monitor.connect('changed',notify)
        listeners.append(monitor)
    session.STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    listen(session.STATE,lambda name:name=='settings.json')
    listen(session.APPLICATIONS,lambda name:name in ENTRIES)
    if edition=='plasma':listen(kde.parent,lambda name:name==kde.name)
    if edition=='caelestia':
        scheme.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
        listen(scheme.parent,lambda name:name==scheme.name)
    update()
    loop.run()
