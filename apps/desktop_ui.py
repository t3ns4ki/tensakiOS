# SPDX-License-Identifier: GPL-3.0-or-later
"""Additional pages for tensaki Settings on Hyprland."""
from gi.repository import Gtk
import desktop
import session

def build(w):
    say=w.say
    edition=w.cfg['profiles']
    base=w.form
    old=dict(w.cfg)
    try:opened=desktop.read(session,edition)
    except (ValueError,OSError) as exc:
        base.append(w.text(say('Cannot read desktop settings. Your files are unchanged.',
            'Не удалось прочитать настройки. Файлы оставлены без изменений.',
            'Параметрлер оқылмады. Файлдар өзгертілмеді.')+'\n'+str(exc)))
        return
    values=dict(opened)
    stack=Gtk.Stack(vhomogeneous=False,hhomogeneous=False)
    stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE if w.motion else Gtk.StackTransitionType.NONE)
    stack.set_transition_duration(140)
    tabs=Gtk.StackSwitcher(stack=stack,halign=Gtk.Align.CENTER)
    nav=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,vscrollbar_policy=Gtk.PolicyType.NEVER)
    nav.set_child(tabs)
    base.append(nav)
    base.append(stack)
    def tab(key,title):
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        stack.add_titled(box,key,title)
        w.form=box
    def add(key,widget,title):
        widget.set_name('tensaki-'+key)
        widget.update_property([Gtk.AccessibleProperty.LABEL],[title])
        w.row(widget,title)
    def number(key,title):
        lo,hi=desktop.LIMITS[key]
        control=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,lo,hi,1)
        control.set_size_request(128,-1)
        control.set_draw_value(True)
        control.set_value_pos(Gtk.PositionType.RIGHT)
        control.set_digits(0)
        control.set_value(values[key])
        control.connect('value-changed',lambda x:values.update({key:round(x.get_value())}))
        add(key,control,title)
    def switch(key,title):
        control=Gtk.Switch(active=values[key],valign=Gtk.Align.CENTER)
        control.connect('notify::active',lambda x,_:values.update({key:x.get_active()}))
        add(key,control,title)
    def choice(key,title,labels):
        obj=w.cfg if key=='keymap' else values
        options=session.OPTIONS['keymap'] if key=='keymap' else desktop.CHOICES[key]
        control=Gtk.DropDown.new_from_strings(labels)
        control.set_selected(options.index(obj[key]))
        control.connect('notify::selected',lambda x,_:obj.update({key:options[x.get_selected()]}))
        add(key,control,title)
    tab('appearance',say('Appearance','Оформление','Безендіру'))
    w.appearance()
    tab('windows',say('Windows','Окна','Терезелер'))
    number('gap',say('Gap between windows','Зазор между окнами','Терезелер арасы'))
    number('margin',say('Space at screen edges','Отступ от края экрана','Экран шетіндегі орын'))
    number('corners',say('Corner radius','Скругление углов','Бұрыш радиусы'))
    number('border',say('Border width','Толщина рамки','Жақтау ені'))
    switch('focus',say('Focus follows the pointer','Фокус следует за указателем','Фокус меңзерге ілеседі'))
    switch('blur',say('Blur behind windows','Размытие за окнами','Терезе артындағы бұлыңғырлық'))
    w.form.append(w.text(say('Sizes are in pixels. Lightweight mode always skips blur.',
        'Размеры в пикселях. В профиле lightweight размытие всегда отключено.',
        'Өлшемдер пиксельмен. lightweight режимінде бұлыңғырлық өшіріледі.')))
    tab('input',say('Input','Ввод','Енгізу'))
    number('speed',say('Pointer speed','Скорость указателя','Меңзер жылдамдығы'))
    switch('tap',say('Tap the touchpad to click','Касание тачпада вместо щелчка','Басу үшін сенсорлық тақтаны түрту'))
    switch('natural',say('Scroll with your fingers','Естественная прокрутка','Табиғи айналдыру'))
    choice('keymap',say('Second layout','Вторая раскладка','Екінші пернетақта'),
        [say('US only','Только US','Тек US'),'Русский','Қазақша','Deutsch','English (UK)','Français','Español','Türkçe','Українська'])
    w.form.append(w.text(say('Alt + Shift switches between US and the second layout.',
        'Alt + Shift переключает английскую и вторую раскладку.',
        'Alt + Shift арқылы US және екінші пернетақта арасында ауысыңыз.')))
    if edition=='caelestia':
        tab('shell','Caelestia')
        switch('sidebar',say('Open sidebar on hover','Открывать боковую панель при наведении','Меңзер жақындаса бүйірлік панельді ашу'))
        switch('dashboard',say('Open dashboard on hover','Открывать обзор при наведении','Меңзер жақындаса шолуды ашу'))
        auto=say('Automatic','Автоматически','Автоматты')
        choice('clock',say('Time format','Формат времени','Уақыт пішімі'),['23:45','11:45 PM',auto])
        choice('weather',say('Weather','Погода','Ауа райы'),['°C','°F','K',auto])
        choice('sensors',say('Hardware temperatures','Температура устройств','Құрылғы температурасы'),['°C','°F','K',auto])
    w.form=base
    stack.set_visible_child_name(getattr(w,'last_desktop_page','appearance'))
    stack.connect('notify::visible-child-name',lambda item,_:setattr(w,'last_desktop_page',item.get_visible_child_name()))
    status=w.text(getattr(w,'desktop_status',''))
    status.set_visible(bool(status.get_text()))
    base.append(status)
    def submit(config,desired,undo=False):
        def action():
            try:desktop.apply(session,old,config,opened,desired)
            except ValueError as e:
                if str(e)=='conflict':raise ValueError(say('Settings changed elsewhere. Reopen this window.',
                    'Настройки изменились в другом окне. Откройте настройки заново.',
                    'Параметрлер өзгерді. Терезені қайта ашыңыз.'))
                if str(e)=='custom':raise ValueError(say('Custom Hyprland configuration detected. Nothing was overwritten.',
                    'Найден собственный конфиг Hyprland. Файлы не перезаписаны.',
                    'Жеке Hyprland конфигурациясы табылды. Файлдар өзгертілмеді.'))
                raise
            return True
        def applied():
            w.desktop_undo=None if undo else (old,opened)
            w.desktop_status=say('Changes undone','Изменения отменены','Өзгерістер қайтарылды') if undo else say('Applied','Настройки применены','Қолданылды')
            w.cfg=session.settings()
            w.show_page()
        w.job(action,applied)
    actions=Gtk.Box(spacing=10)
    if getattr(w,'desktop_undo',None):
        actions.append(w.button(say('Undo','Отменить','Болдырмау'),lambda:submit(*w.desktop_undo,undo=True)))
    button=w.button(say('Apply','Применить','Қолдану'),lambda:submit(dict(w.cfg),dict(values)),True)
    button.set_hexpand(True)
    button.set_name('tensaki-apply')
    actions.append(button)
    base.append(actions)
