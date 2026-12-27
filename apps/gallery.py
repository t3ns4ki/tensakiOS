# SPDX-License-Identifier: GPL-3.0-or-later
"""Personalization page shared by the launcher and tensaki Settings."""
import looks,session
from gi.repository import GdkPixbuf,Gtk,GLib

def picture(path,width,height):
    try:small=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path),width,height,True)
    except GLib.Error:
        missing=Gtk.Image(icon_name='image-missing-symbolic',tooltip_text=path.name)
        missing.set_size_request(width,height)
        return missing
    result=Gtk.Picture.new_for_pixbuf(small)
    result.set_content_fit(Gtk.ContentFit.COVER)
    result.set_size_request(width,height)
    result.set_overflow(Gtk.Overflow.HIDDEN)
    result.add_css_class('wall')
    return result

def build(win):
    say=win.say
    data=win.cfg
    def group():
        flow=Gtk.FlowBox(homogeneous=True,min_children_per_line=1,max_children_per_line=2,
                         column_spacing=6,row_spacing=6,selection_mode=Gtk.SelectionMode.NONE)
        win.form.append(flow)
        return flow
    def choose(key):
        if key=='system':
            data.update(look='system',iconset='system',dynamic=True,theme='dark',wallpaper='main-fhd',
                        accent='lilac',secondary='sage')
        else:looks.apply(data,key)
        win.show_page()
    title=Gtk.Box(spacing=8)
    title.append(win.text(say('Themes','Темы','Тақырыптар'),'brand'))
    title.append(win.button(say('Defaults','По умолчанию','Әдепкі'),lambda:choose('system')))
    title.append(win.button(say('Apply','Применить','Қолдану'),win.apply,True))
    win.form.append(title)
    grid=group()
    for key,look in looks.LOOKS.items():
        tile=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        tile.append(picture(session.WALL/(key+'-fhd.png'),200,95))
        line=Gtk.Box(spacing=8)
        line.append(win.text(look.name,'brand'))
        for name in ('folder','utilities-terminal','preferences-system'):
            icon=session.SHARE.parent/'icons'/looks.icon_name(key)/'scalable'/(name+'.svg')
            line.append(picture(icon,23,23))
        tile.append(line)
        button=win.button(look.name,lambda k=key:choose(k))
        button.set_child(tile)
        button.set_tooltip_text(look.name)
        if data['look']==key:button.add_css_class('chosen')
        grid.insert(button,-1)
    win.form.append(win.text(say('Mix and match','Своя комбинация','Өз үйлесіміңіз'),'brand'))
    keys=['system',*looks.LOOKS]
    icons=Gtk.DropDown.new_from_strings([say('System','Системные','Жүйелік')]+[v.name for v in looks.LOOKS.values()])
    icons.set_selected(keys.index(data['iconset']))
    icons.connect('notify::selected',lambda w,_:data.update(iconset=keys[w.get_selected()]))
    win.row(icons,say('Icon style','Стиль значков','Белгішелер'))
    win.choice('theme',say('Light or dark','Светлая или тёмная тема','Ашық не қараңғы'))
    wallpapers=session.OPTIONS['wallpaper']
    background=Gtk.DropDown.new_from_strings([v.replace('-',' ').title() for v in wallpapers])
    background.set_selected(wallpapers.index(data['wallpaper']))
    preview=Gtk.Box(halign=Gtk.Align.CENTER)
    def display(*_):
        key=wallpapers[background.get_selected()]
        data['wallpaper']=key
        if preview.get_first_child():preview.remove(preview.get_first_child())
        preview.append(picture(session.WALL/(key+'.png'),240,135))
    background.connect('notify::selected',display)
    win.row(background,say('Wallpaper','Обои','Тұсқағаз'))
    display()
    win.form.append(preview)
    win.form.append(win.button(say('Apply','Применить','Қолдану'),win.apply,True))
