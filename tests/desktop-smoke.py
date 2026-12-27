#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""GTK smoke test. Run with a test display and staged usr/share or on an installed system."""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch

def walk(widget):
    yield widget
    child=widget.get_first_child()
    while child:
        yield from walk(child)
        child=child.get_next_sibling()

def check(home,share):
    os.environ.update(HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_DATA_HOME=str(home/'.local/share'),
                      XDG_CACHE_HOME=str(home/'.cache'),GSETTINGS_BACKEND='memory',GTK_A11Y='none',
                      LANGUAGE='en',GSETTINGS_SCHEMA_DIR=str(share/'glib-2.0/schemas'))
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps'))
    import session
    session.SHARE=share/'tensakios'
    session.WALL=share/'backgrounds/tensakios'
    assert session.STATE.is_relative_to(home)
    import ui,start,tour
    from ui import Gtk,Gio
    app=Gtk.Application(application_id='org.tensakios.Smoke',flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.register()
    for edition in session.profiles.EDITIONS:
        os.environ.update(TENSAKIOS_HYPR_PROFILE=edition,XDG_CURRENT_DESKTOP={
            'm3e':'tensakim3e:GNOME','gnome':'GNOME','plasma':'KDE'}.get(edition,'Hyprland'))
        for theme in ('light','dark'):
            session.save(session.STATE/'settings.json',json.dumps(dict(profiles=edition,theme=theme)))
            assert session.edition_for(session.settings())==edition
            with patch.object(start,'entries',return_value={}):
                menu=start.Start(app)
            sample=Mock()
            sample.get_display_name.return_value='Files'
            sample.get_icon.return_value=None
            sample.launch.return_value=True
            menu.items={'files.desktop':(sample,'files nautilus папки')}
            menu.search.set_text('not-installed')
            menu.refresh()
            menu.open_first()
            sample.launch.assert_not_called()
            menu.search.set_text('ПАПКИ FiLeS')
            menu.refresh()
            menu.prefs.set_boolean('remember-app-usage',True)
            menu.open_first()
            sample.launch.assert_called_once()
            assert start.recent()==['files.desktop']
            with patch.object(start,'entries',return_value=menu.items):
                again=start.Start(app)
            again.clear()
            assert not start.recent()
            again.prefs.set_boolean('remember-app-usage',False)
            again.open_first()
            assert sample.launch.call_count==2 and not start.recent()
            guide=tour.Tour(app)
            labels=[w.get_text() for w in walk(guide) if isinstance(w,Gtk.Label)]
            assert any('tensakiOS' in s for s in labels) and not any('Arch Linux' in s for s in labels)
            assert (guide.pages[0][-1]=='gnome-tour')==(edition in ('gnome','m3e'))
            links=[w for w in walk(guide) if isinstance(w,Gtk.Button) and w.get_label()=='GNOME Tour']
            assert len(links)==int(edition in ('gnome','m3e'))
            if links:
                with patch.object(ui.GLib,'spawn_command_line_async') as spawn:
                    links[0].emit('clicked')
                    spawn.assert_called_once_with('gnome-tour')
            assert len(guide.pages)==5
            for i in range(1,len(guide.pages)):
                guide.forward.emit('clicked')
                assert guide.stack.get_visible_child_name()==str(i)
            guide.back.emit('clicked')
            assert guide.index==3
            guide.finish()
            assert (session.STATE/'welcomed').read_text()=='1'
            guide.destroy()
            gallery=ui.Window(app,'personalize')
            for key,look in session.looks.LOOKS.items():
                button=next(w for w in walk(gallery) if isinstance(w,Gtk.Button) and w.get_tooltip_text()==look.name)
                button.emit('clicked')
                assert gallery.cfg['look']==key and gallery.cfg['theme']==look.theme
            gallery.destroy()
        print(edition,'light + dark, Start, privacy, Tour, presets OK')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory),Path(sys.argv[1] if len(sys.argv)>1 else '/usr/share').resolve())
