#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""On-demand application launcher. No desktop-wide activity monitor."""
import json, os, sys
from gi.repository import Gio, GLib
import gi
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,Gdk,Pango
from session import SHARE,looks,settings,STATE,save
from ui import tr, vertical, TOKENS

HISTORY=STATE/'start-recent.json'

def recent():
    try:
        ids=json.loads(HISTORY.read_text())
        if isinstance(ids,list):return [key for key in ids if isinstance(key,str)][:6]
    except (ValueError,OSError):pass
    return []

def remember(key):
    if key:save(HISTORY,json.dumps([key]+[k for k in recent() if k!=key][:5]))

def entries():
    items={}
    for app in Gio.AppInfo.get_all():
        key=app.get_id()
        if not key or key=='tensaki-start.desktop' or not app.should_show():continue
        tags=app.get_keywords() or [] if hasattr(app,'get_keywords') else []
        words=' '.join([app.get_display_name(),key,app.get_executable() or '',*tags])
        items[key]=(app,words.casefold())
    return dict(sorted(items.items(),key=lambda e:e[1][0].get_display_name().casefold()))

def matches(items,query):
    words=query.casefold().split()
    return [k for k,(_,text) in items.items() if all(w in text for w in words)]

class Start(Gtk.ApplicationWindow):
    def __init__(self,app):
        super().__init__(application=app,title='tensaki Start',default_width=600,
                         default_height=530,decorated=False)
        self.items=entries()
        self.set_icon_name('tensakios-'+settings()['theme'])
        self.prefs=Gio.Settings.new('org.gnome.desktop.privacy')
        data=settings()
        colors=looks.colors(data,TOKENS)
        colors['accent']=TOKENS['accents'][data['accent']][int(data['theme']=='light')]
        if data['profiles']=='m3e':
            from profiles import tone
            cfg=Gio.Settings.new('org.tensakios.m3e')
            colors['accent']=tone(cfg.get_string('primary'),data['theme']=='light')
        if data['look']=='system':
            colors.update(bg='#191825',surface='#2d2c40') if data['theme']=='dark' else colors.update(bg='#e5e4f0',surface='#f3f1ff')
        self.provider=Gtk.CssProvider()
        self.provider.load_from_string("""
        window.start {background:%(bg)s;color:%(text)s;border-radius:28px;border:1px solid %(surface)s;}
        .start searchentry,.start button {background:%(surface)s;border-radius:19px;color:%(text)s;
             box-shadow:none;border:0;padding:7px 10px;}
        .start searchentry {min-height:36px;padding:4px 14px;}
        .start button:hover,.start button:focus-visible {background:%(accent)s;color:%(bg)s;}
        .start .heading {color:%(accent)s;font-weight:bold;font-size:15px;}
        .start button.launch {padding:10px 4px;min-width:85px;}
        .start button.launch label {font-size:13px;}
        .start button.custom {color:%(bg)s;background:%(accent)s;padding:10px 18px;}
        """%colors)
        self.add_css_class('start')
        Gtk.StyleContext.add_provider_for_display(self.get_display(),self.provider,600)
        body=vertical(13)
        for side in ('top','bottom','start','end'):getattr(body,'set_margin_'+side)(20)
        self.set_child(body)
        top=Gtk.Box(spacing=10)
        self.search=Gtk.SearchEntry(hexpand=True,placeholder_text=tr('Find an application','Найти приложение','Қолданбаны табу'))
        self.search.connect('search-changed',lambda *_:self.refresh())
        self.search.connect('activate',lambda *_:self.open_first())
        self.search.connect('stop-search',lambda *_:self.close())
        mark=Gtk.Image.new_from_file(str(SHARE/('symbol-black-128.png' if data['theme']=='light' else 'symbol-white-128.png')))
        mark.set_pixel_size(30)
        top.append(mark)
        top.append(self.search)
        close=Gtk.Button(icon_name='window-close-symbolic',tooltip_text=tr('Close','Закрыть','Жабу'))
        close.connect('clicked',lambda *_:self.close())
        top.append(close)
        body.append(top)
        self.scroll=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        body.append(self.scroll)
        self.status=Gtk.Label(xalign=0,wrap=True,visible=False)
        body.append(self.status)
        bottom=Gtk.Box(spacing=10)
        bottom.append(Gtk.Label(label='tensakiOS',xalign=0,hexpand=True,css_classes=['heading']))
        customize=Gtk.Button(label=tr('Personalization','Персонализация','Даралау'),css_classes=['custom'])
        customize.connect('clicked',lambda *_:self.personalize())
        bottom.append(customize)
        body.append(bottom)
        self.refresh()
        self.search.grab_focus()
        self.connect('notify::is-active',self.active)
        self.entered=False
    def active(self,win,_):
        if win.is_active():self.entered=True
        elif self.entered:self.close()
    def personalize(self):
        try:GLib.spawn_command_line_async('tensaki-personalize')
        except GLib.Error as e:self.error(e);return
        self.close()
    def error(self,e):
        self.status.set_text(str(e))
        self.status.set_visible(True)
    def clear(self,*_):
        try:HISTORY.unlink(missing_ok=True)
        except OSError as e:self.error(e)
        self.refresh()
    def launch(self,key):
        try:
            context=self.get_display().get_app_launch_context()
            if not self.items[key][0].launch([],context):return
        except GLib.Error as e:self.error(e);return
        if self.prefs.get_boolean('remember-app-usage'):
            try:remember(key)
            except OSError:pass
        self.close()
    def open_first(self):
        found=matches(self.items,self.search.get_text())
        if found:self.launch(found[0])
    def grid(self,keys):
        grid=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True,
                         min_children_per_line=1,max_children_per_line=5,column_spacing=5,row_spacing=6)
        for key in keys:
            app=self.items[key][0]
            title=app.get_display_name()
            button=Gtk.Button(tooltip_text=title,css_classes=['launch'])
            tile=vertical(7)
            icon=app.get_icon() or Gio.ThemedIcon.new('application-x-executable')
            image=Gtk.Image.new_from_gicon(icon)
            image.set_pixel_size(38)
            tile.append(image)
            tile.append(Gtk.Label(label=title,ellipsize=Pango.EllipsizeMode.END,max_width_chars=11))
            button.set_child(tile)
            button.connect('clicked',lambda _,k=key:self.launch(k))
            grid.insert(button,-1)
        return grid
    def refresh(self):
        column=vertical(10)
        query=self.search.get_text().strip()
        used=[k for k in recent() if k in self.items] if self.prefs.get_boolean('remember-app-usage') else []
        if not query and used:
            line=Gtk.Box(spacing=6)
            line.append(Gtk.Label(label=tr('Recently opened','Недавние','Соңғы қолданбалар'),xalign=0,hexpand=True,css_classes=['heading']))
            clear=Gtk.Button(label=tr('Clear','Очистить','Тазарту'))
            clear.connect('clicked',self.clear)
            line.append(clear)
            column.append(line)
            column.append(self.grid(used))
        results=matches(self.items,query)
        label=tr('All applications','Все приложения','Барлық қолданбалар') if not query else tr('Results','Результаты','Нәтижелер')
        if not results:label=tr('No applications found','Приложения не найдены','Қолданбалар табылмады')
        column.append(Gtk.Label(label=label,xalign=0,css_classes=['heading']))
        column.append(self.grid(results))
        self.scroll.set_child(column)
        self.scroll.get_vadjustment().set_value(0)

if __name__=='__main__':
    if os.geteuid()==0:sys.exit(2)
    GLib.set_prgname('tensaki-start')
    app=Gtk.Application(application_id='org.tensakios.start')
    def activate(a):
        old=a.get_active_window()
        if old:old.close()
        else:Start(a).present()
    app.connect('activate',activate)
    sys.exit(app.run([sys.argv[0]]))
