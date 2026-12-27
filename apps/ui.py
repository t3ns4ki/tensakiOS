#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
import subprocess as sp
from session import *
from logic import about,history,backup,restore,check,packages,MANAGER
import gi,threading,time
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,Gdk,GLib,Gio,GObject
TOKENS=json.loads((SHARE/'tokens.json').read_text())
from motion import LoadingMotion,ease
LOADING=LoadingMotion.load(SHARE)
LANG=(os.getenv('LANGUAGE') or os.getenv('LANG','en'))[:2]
def tr(en,ru,kk):return {'ru':ru,'kk':kk}.get(LANG,en)
PAGES=['welcome','settings','software','update','about','recovery']
TITLES=['Welcome','Settings','Software','Update','About','Recovery']
def vertical(gap=12):return Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=gap)
def later(fn,*args):
    def deliver():fn(*args);return False
    GLib.idle_add(deliver)
class Window(Gtk.ApplicationWindow):
    def __init__(self,app,page):
        super().__init__(application=app,title='tensaki '+page.title(),default_width=740,default_height=610)
        self.page=page; self.cfg=settings()
        # Some compositors provide no server-side decorations.
        self.bar=Gtk.HeaderBar(show_title_buttons=True,decoration_layout=':minimize,maximize,close')
        if edition_for(self.cfg)=='caelestia':
            self.bar.set_show_title_buttons(False)
            controls=Gtk.Box(spacing=1,valign=Gtk.Align.CENTER)
            for color,icon,fn,label in [
                ('red','window-close-symbolic',self.close,tr('Close','Закрыть','Жабу')),
                ('yellow','window-minimize-symbolic',self.minimize,tr('Minimize','Свернуть','Кішірейту')),
                ('green','window-maximize-symbolic',lambda:self.unmaximize() if self.is_maximized() else self.maximize(),tr('Maximize or restore','Развернуть или восстановить','Үлкейту не қалпына келтіру'))]:
                btn=Gtk.Button(icon_name=icon,tooltip_text=label,css_classes=['traffic',color])
                btn.connect('clicked',lambda _,f=fn:f())
                controls.append(btn)
            self.bar.pack_start(controls)
        self.set_titlebar(self.bar)
        STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.icon_monitor=Gio.File.new_for_path(str(STATE)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES,None)
        self.icon_monitor.connect('changed',self.icon_changed)
        self.icon_changed()
        self.provider=Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(self.get_display(),self.provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.busy=False
        self.show_page()
    def icon_changed(self,monitor=None,file=None,other=None,event=None):
        if monitor and not any(f and f.get_basename()=='icon-theme' for f in (file,other)):return
        try:mode=(STATE/'icon-theme').read_text().strip()
        except OSError:mode=self.cfg['theme']
        if mode in tensaki_icons.MODES:self.set_icon_name('tensakios-'+mode)
    def style(self):
        d=self.cfg
        self.light=d['theme']=='light'
        self.palette=looks.colors(d,TOKENS)
        accent=TOKENS['accents'][d['accent']][int(self.light)]
        self.palette['accent']=accent
        self.palette['secondary']=TOKENS['accents'][d['secondary']][int(self.light)]
        if edition_for(d)=='m3e':
            file=current_wallpaper(d,WALL/(d['wallpaper']+'.png'))
            primary,secondary,extra=profiles.palette(d,file)
            accent=profiles.tone(primary,self.light)
            self.palette.update(accent=accent,secondary=profiles.tone(secondary,self.light),
                                highlight=profiles.tone(extra,self.light))
        else:self.palette['highlight']=accent
        self.color=Gdk.RGBA()
        self.color.parse(accent)
        self.motion=bool(d['motion'] and d['performance']!='lightweight' and Gtk.Settings.get_default().get_property('gtk-enable-animations'))
        css="""window, headerbar {background:%(bg)s; color:%(text)s;}
label {color:%(text)s;} .minor {color:%(secondary)s;font-size:15px;}
.title {font-size:32px; font-weight:800;letter-spacing:-1.2px;}
.brand {font-size:15px;font-weight:bold;}
picture.wall {border-radius:16px;}
button.chosen {outline:3px solid %(accent)s;outline-offset:-2px;}
button.traffic {min-height:16px;min-width:16px;padding:0;margin:0 3px;border-radius:18px;color:#19191e;}
button.red {background:#ff655c;} button.yellow {background:#ffbf44;} button.green {background:#42cb6e;}
button.traffic image {opacity:0;} button.traffic:hover image,button.traffic:focus image {opacity:1;}
.panel {background:%(surface)s;border-radius:22px;padding:18px;}
button,entry,dropdown {border-radius:20px;min-height:34px;}
button {background:%(surface)s;color:%(text)s;border:0;padding:4px 15px;}
button:hover {outline:1px solid %(sub)s;}
button:focus-visible, entry:focus-visible, switch:focus-visible {outline:2px solid %(highlight)s;}
button.primary,button.primary label,switch:checked,progress {background:%(accent)s;color:%(bg)s;}
switch {min-width:52px;min-height:27px;border-radius:20px;}
switch:checked slider {background:%(bg)s;}
switch slider {border-radius:18px;min-width:21px;min-height:21px;}
textview,textview text, entry, popover contents {background:%(surface)s;color:%(text)s;}
progressbar trough, progressbar progress {min-height:7px;border-radius:8px;}
""" % self.palette
        if not self.motion:css+='* { transition:none; animation:none; }'
        self.provider.load_from_data(css.encode())
    def control(self,label):
        return caption(label,self.cfg)
    def say(self,en,ru,kk):return self.control(tr(en,ru,kk))
    def text(self,text,kind='minor',user=False):
        label=Gtk.Label(label=str(text),xalign=0,wrap=True,selectable=user,hexpand=True)
        label.set_max_width_chars(60)
        label.add_css_class(kind)
        return label
    def button(self,name,fn,primary=False):
        b=Gtk.Button(label=name)
        if primary:b.add_css_class('primary')
        b.connect('clicked',lambda *_:self.attempt(fn))
        return b
    def attempt(self,fn):
        try:fn()
        except Exception as exc:self.message(str(exc))
    def row(self,widget,label=None):
        r=Gtk.Box(spacing=12)
        if label:r.append(self.text(label))
        r.append(widget); self.form.append(r)
        if self.page=='settings' and label:
            self.rows.append((label.casefold(),r,self.form))
    def draw(self,area,cr,w,h):
        rest=['Cookie9Sided','Cookie6Sided','Clover4Leaf','SoftBurst','Cookie12Sided','Cookie7Sided'][1 if self.page=='personalize' else PAGES.index(self.page)]
        cr.set_source_rgb(self.color.red,self.color.green,self.color.blue)
        LOADING.draw(cr,w,h,self.position,rest,ease(self.activity))
    def tick(self,area,clock):
        if area!=self.badge:return False
        now=clock.get_frame_time()
        if self.last_frame is None:self.last_frame=now
        dt=(now-self.last_frame)/1e6
        if dt<.015:return True
        self.last_frame=now
        dt=min(dt,.065)
        active=self.busy or self.intro>0
        self.intro=max(0,self.intro-dt)
        self.activity=min(1,max(0,self.activity+(dt/.26 if active else -dt/.26)))
        self.position=(self.position+dt*(1 if active else ease(self.activity)))%LOADING.period
        area.queue_draw()
        if self.busy and not self.measured:self.progress.pulse()
        if active or self.activity>0:return True
        self.tick_id=None
        return False
    def animate(self):
        self.badge.queue_draw()
        if self.motion and self.tick_id is None:
            self.last_frame=None
            self.tick_id=self.badge.add_tick_callback(self.tick)
    def show_page(self):
        self.style()
        root=vertical(0)
        sc=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,vexpand=True)
        sc.set_child(root);self.set_child(sc)
        for edge in ('start','end','top','bottom'):getattr(root,'set_margin_'+edge)(22)
        header=Gtk.Box(spacing=12)
        # Keep the 4.36:1 wordmark at its intrinsic ratio without a square icon allocation.
        logo=Gtk.DrawingArea(content_width=134,content_height=32,valign=Gtk.Align.CENTER)
        from gi.repository import GdkPixbuf
        image=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(SHARE/('logo-black-512.png' if self.light else 'logo-white-512.png')),134,32,True)
        def paint(area,cr,width,height):
            Gdk.cairo_set_source_pixbuf(cr,image,0,(height-image.get_height())/2)
            cr.paint()
        logo.set_draw_func(paint)
        logo.update_property([Gtk.AccessibleProperty.LABEL],['tensakiOS'])
        box=Gtk.Box(hexpand=True);box.append(logo);header.append(box)
        menu=Gtk.MenuButton(icon_name='open-menu-symbolic',tooltip_text='tensakiOS')
        popup=Gtk.Popover();items=vertical(4)
        for idx,page in enumerate(PAGES):
            if page==self.page:continue
            items.append(self.button('tensaki '+TITLES[idx],lambda p=page:sp.Popen(['tensaki-'+p])))
        popup.set_child(items);menu.set_popover(popup);header.append(menu)
        self.bar.set_title_widget(header)
        title=Gtk.Box(spacing=16,margin_top=20,margin_bottom=18)
        self.tick_id=None
        self.position=self.activity=0.
        self.intro=TOKENS['duration']/1000
        self.badge=Gtk.DrawingArea(content_width=62,content_height=62,valign=Gtk.Align.CENTER)
        self.badge.set_draw_func(self.draw);title.append(self.badge)
        name=self.say('Personalization','Персонализация','Даралау') if self.page=='personalize' else 'tensaki '+self.page.title()
        title.append(self.text(name,'title'));root.append(title)
        self.rows=[]
        self.form=vertical(TOKENS['space']);root.append(self.form)
        self.progress=Gtk.ProgressBar(margin_top=14,visible=False)
        root.append(self.progress)
        self.output=Gtk.TextView(editable=False,cursor_visible=False,monospace=True,wrap_mode=Gtk.WrapMode.WORD_CHAR,top_margin=12,left_margin=12,bottom_margin=12,right_margin=12)
        self.results=Gtk.ScrolledWindow(min_content_height=168,vexpand=True,visible=False,margin_top=14)
        self.results.set_child(self.output);root.append(self.results)
        self.animate()
        getattr(self,self.page)()
    def message(self,text):
        self.results.set_visible(True);self.output.get_buffer().set_text(text or '✓')
    def ask(self,text,action):
        dialog=Gtk.MessageDialog(transient_for=self,modal=True,buttons=Gtk.ButtonsType.OK_CANCEL,text=text)
        def reply(d,r):
            d.destroy()
            if r==Gtk.ResponseType.OK:self.attempt(action)
        dialog.connect('response',reply); dialog.present()
    def job(self,task,on_success=None):
        if self.busy:return
        self.measured=False
        self.busy=True
        self.form.set_sensitive(False)
        self.progress.set_visible(True)
        self.progress.set_fraction(0)
        self.message('…');self.animate()
        def finish(result,success):
            self.busy=False; self.form.set_sensitive(True);self.progress.set_visible(False)
            if success and on_success:on_success()
            else:self.message(result)
        def report(line):
            if not self.busy:return
            match=re.search(r'(?<![0-9])(100|[0-9]{1,2})%',line)
            self.measured=bool(match)
            if match:self.progress.set_fraction(int(match[1])/100)
            self.progress.set_show_text(True)
            self.progress.set_text(line.strip()[:76])
        self.progress.set_show_text(False)
        def work():
            success=False
            try:
                if callable(task): result=task()
                else:
                    process=sp.Popen(task,stdout=sp.PIPE,stderr=sp.STDOUT,stdin=sp.DEVNULL,text=True,errors='replace')
                    result='';last=0
                    for line in process.stdout:
                        result=(result+line)[-40000:]
                        if time.monotonic()-last>.3:
                            last=time.monotonic();later(report,line);later(self.message,result[-4500:])
                    rc=process.wait()
                    if rc==2 and task[0]=='checkupdates':result=tr('Up to date','Обновлений нет','Жаңарту жоқ')
                    elif rc!=0:
                        later(finish,f'⚠ {rc}\n'+result,False)
                        return
                    else:result='✓\n'+result
            except Exception as exc:result=str(exc)
            else:success=True
            later(finish,result,success)
        threading.Thread(target=work,daemon=True).start()
    def choice(self,key,title):
        values=OPTIONS[key]
        combo=Gtk.DropDown.new_from_strings([v.capitalize() if key not in ('keymap','wallpaper') else v for v in values])
        combo.set_selected(values.index(self.cfg[key]))
        combo.connect('notify::selected',lambda w,_:self.cfg.update({key:values[w.get_selected()]}))
        self.row(combo,title)
    def toggle(self,key,title):
        item=Gtk.Switch(active=self.cfg[key],valign=Gtk.Align.CENTER,tooltip_text=title)
        item.connect('notify::active',lambda w,_:self.cfg.update({key:w.get_active()}))
        self.row(item,title)
    def apply(self):
        update_wallpaper=settings()['wallpaper']!=self.cfg['wallpaper'] or edition_for(self.cfg) not in ('gnome','m3e')
        store(self.cfg)
        if self.page=='welcome':save(STATE/'welcomed','1')
        self.show_page()
        self.job(lambda:adapters(self.cfg,wallpaper=update_wallpaper))
    def welcome(self):
        self.form.append(self.text(self.say('Choose a theme. Open the menu to find updates, software and recovery tools.','Выбери тему. В меню доступны обновления, приложения и восстановление.','Тақырыпты таңдаңыз. Мәзірде жаңартулар, қолданбалар және қалпына келтіру құралдары бар.')))
        self.choice('theme',self.say('Theme','Тема','Тақырып'))
        self.toggle('lowercase',self.say('Lowercase labels','Подписи строчными буквами','Кіші әріптер'))
        self.form.append(self.button(self.say('Save and finish','Сохранить и завершить','Сақтау және аяқтау'),self.apply,True))
        self.form.append(self.text(self.say('Recommended apps','Рекомендуемые приложения','Ұсынылатын қолданбалар')))
        row=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True)
        for title,key in [('Firefox','firefox'),('LibreOffice','libreoffice-fresh'),('VLC','vlc')]:
            def install(k=key):
                self.ask('pacman -Syu · '+k,lambda:self.job(packages('pacman','install',k)))
            row.insert(self.button(title,install),-1)
        self.form.append(row)
        if 'hypr' in os.environ.get('XDG_CURRENT_DESKTOP','').lower():
            self.form.append(self.text('Super + Enter   ·   foot\nSuper + Space   ·   '+self.say('Applications','Приложения','Қолданбалар')+'\nSuper + L   ·   '+self.say('Lock','Блокировка','Құлыптау')))
            if self.cfg['profiles']=='caelestia':
                self.form.append(self.text('Super + A   ·   Launchpad\nSuper + W   ·   '+self.say('Window controls','Управление окнами','Терезелерді басқару')))
            self.form.append(self.text(self.say('Super + E opens files. Super + B opens Bluetooth.','Super + E открывает файлы, Super + B — Bluetooth.','Super + E файлдарды, Super + B Bluetooth ашу.')))
    def quick_access(self):
        if self.cfg['profiles'] not in ('hyprland','caelestia'):return
        tools=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=False)
        for name,cmd in [('Wi-Fi','nm-connection-editor'),('Bluetooth','blueman-manager'),(self.say('Audio','Звук','Дыбыс'),'pavucontrol'),(self.say('Files','Файлы','Файлдар'),'thunar')]:
            tools.insert(self.button(name,lambda c=cmd:sp.Popen([c])),-1)
        for amount in ('5%-','5%+'):
            tools.insert(self.button(('−' if amount.endswith('-') else '+')+'  '+self.say('Brightness','Яркость','Жарықтық'),lambda d=amount:sp.Popen(['brightnessctl','set',d])),-1)
        self.form.append(tools)
    def material(self):
        self.form.append(self.text('tensaki M3E Shell','brand'))
        auto=Gtk.Switch(active=self.cfg['dynamic'],valign=Gtk.Align.CENTER)
        self.row(auto,self.say('Colors from wallpaper','Цвета из обоев','Тұсқағаз түстері'))
        auto.connect('notify::active',lambda w,_:self.cfg.update(dynamic=w.get_active()))
        for name,title in [('primary',self.say('Primary','Основной цвет','Негізгі түс')),
                           ('secondary',self.say('Secondary','Дополнительный цвет','Қосымша түс')),
                           ('accent',self.say('Accent','Акцент','Акцент'))]:
            key='m3e_'+name
            picker=Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False,title=title))
            rgba=Gdk.RGBA()
            rgba.parse(self.cfg[key])
            picker.set_rgba(rgba)
            def select(w,_,role=key):
                c=w.get_rgba()
                self.cfg[role]=profiles.hexrgb((c.red,c.green,c.blue))
            picker.connect('notify::rgba',select)
            auto.bind_property('active',picker,'sensitive',GObject.BindingFlags.INVERT_BOOLEAN|GObject.BindingFlags.SYNC_CREATE)
            self.row(picker,title)
        self.toggle('intellihide',self.say('Hide dock on overlap','Скрывать док при перекрытии','Терезе жапқанда докты жасыру'))
    def appearance(self):
        self.quick_access()
        if self.page=='settings':
            self.choice('management',self.say('Window management','Управление окнами','Терезелерді басқару'))
            if edition_for(self.cfg) in ('caelestia','m3e'):self.choice('dock',self.say('Dock size · px','Размер дока · px','Док өлшемі · px'))
        if edition_for(self.cfg)=='m3e':self.material()
        for key,labels in [('theme',('Theme','Тема','Тақырып')),('wallpaper',('Wallpaper','Обои','Тұсқағаз')),('accent',('Accent','Акцент','Негізгі түс')),('secondary',('Secondary','Дополнительный цвет','Қосымша түс')),('performance',('Performance','Производительность','Өнімділік'))]:
            if key in ('accent','secondary') and edition_for(self.cfg)=='m3e':continue
            self.choice(key,self.say(*labels))
        self.toggle('motion',self.say('Animations','Анимации','Анимациялар'))
        self.toggle('lowercase',self.say('Lowercase labels','Подписи строчными буквами','Кіші әріптер'))
    def personalize(self):
        import gallery
        gallery.build(self)
    def settings(self):
        search=Gtk.SearchEntry(placeholder_text=self.say('Search settings','Поиск настроек','Параметрлерді іздеу'))
        self.form.append(search)
        label=self.say('Personalization','Персонализация','Даралау')
        entry=self.button(label,lambda:sp.Popen(['tensaki-personalize']))
        self.form.append(entry)
        self.rows.append(((label+' themes icons wallpaper темы значки обои').casefold(),entry,self.form))
        empty=self.text(self.say('No matches','Ничего не найдено','Сәйкестік жоқ'))
        empty.set_visible(False)
        self.form.append(empty)
        def filter_rows(field):
            query=field.get_text().strip().casefold()
            pages=[]
            for label,row,page in self.rows:
                show=query in label
                row.set_visible(show)
                if show and page not in pages:pages.append(page)
            empty.set_visible(bool(query) and not pages)
            if query and pages and isinstance(pages[0].get_parent(),Gtk.Stack):
                pages[0].get_parent().set_visible_child(pages[0])
        search.connect('search-changed',filter_rows)
        if edition_for(self.cfg) in ('hyprland','caelestia'):
            import desktop_ui
            desktop_ui.build(self)
            return
        self.appearance()
        self.form.append(self.button(self.say('Apply','Применить','Қолдану'),self.apply,True))
    def software(self):
        source=Gtk.DropDown.new_from_strings(['pacman','Flatpak','AUR'])
        self.row(source,self.say('Source','Источник','Дереккөз'))
        entry=Gtk.Entry(placeholder_text='firefox  ·  org.mozilla.firefox')
        self.form.append(entry)
        groups={'Internet':['firefox','chromium','thunderbird'],
                self.say('Media','Медиа','Медиа'):['vlc','mpv','gimp','inkscape'],
                self.say('Utilities','Утилиты','Құралдар'):['file-roller','keepassxc','btop'],
                self.say('Development','Разработка','Әзірлеу'):['git','code','geany']}
        category=Gtk.DropDown.new_from_strings(list(groups))
        catalog=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,column_spacing=6,row_spacing=6)
        def inspect(name):
            source.set_selected(0)
            entry.set_text(name)
            act('info')
        def browse(*_):
            while catalog.get_first_child():catalog.remove(catalog.get_first_child())
            for name in list(groups.values())[category.get_selected()]:
                catalog.insert(self.button(name,lambda n=name:inspect(n)),-1)
        category.connect('notify::selected',browse)
        self.row(category,self.say('Browse pacman','Каталог pacman','pacman каталогы'))
        self.form.append(catalog)
        browse()
        self.form.append(self.button(self.say('Updates','Обновления','Жаңартулар'),lambda:sp.Popen(['tensaki-update'])))
        warning=self.text(self.say('AUR contains unreviewed community recipes. Search and inspect the source only.','AUR содержит непроверенные рецепты сообщества. Доступен только просмотр исходников.','AUR ішінде тексерілмеген рецепттер бар. Тек қарауға болады.'))
        warning.set_visible(False);self.form.append(warning)
        source.connect('notify::selected',lambda s,_:warning.set_visible(s.get_selected()==2))
        def act(op):
            name=entry.get_text().strip()
            src=source.get_selected_item().get_string()
            if src=='AUR':
                if op not in ('info','search') or not re.fullmatch('[a-z0-9][a-z0-9+._-]*',name):raise ValueError(warning.get_text())
                return self.job(['xdg-open','https://aur.archlinux.org/packages/'+name])
            cmd=packages(src,op,name)
            if op in ('install','remove'):
                self.ask(src+' · '+op+' · '+name+('\nFull system upgrade (pacman -Syu)' if src=='pacman' and op=='install' else ''),lambda:self.job(cmd))
            else:self.job(cmd)
        for op,t in [('search',('Search','Поиск','Іздеу')),('info',('Package information','О пакете','Пакет туралы')),('list',('Installed','Установленные','Орнатылған')),('install',('Install','Установить','Орнату')),('remove',('Remove','Удалить','Жою'))]:
            self.form.append(self.button(self.say(*t),lambda k=op:act(k),op=='search'))
        self.form.append(self.button('Flatpak · Flathub',lambda:self.ask('Add Flathub for this user?',lambda:self.job(['flatpak','--user','remote-add','--if-not-exists','flathub','https://flathub.org/repo/flathub.flatpakrepo']))))
        entry.connect('activate',lambda *_:self.attempt(lambda:act('search')))
    def update(self):
        import releases
        live=Path('/run/archiso').exists()
        try:feed=releases.source()
        except (OSError,ValueError,TypeError,KeyError) as error:
            self.form.append(self.text('GitHub · '+str(error)))
            feed=None
        if live:
            self.form.append(self.text(tr('Install tensakiOS to keep system updates.','Для постоянных обновлений установите tensakiOS.','Жаңартуларды сақтау үшін tensakiOS жүйесін орнатыңыз.')))
        elif not feed or not feed.managed:
            self.form.append(self.text(tr('tensakiOS uses a local package snapshot. GitHub can only show new images.','Пакеты tensakiOS берутся из локального снимка. На GitHub можно только проверять образы.','tensakiOS пакеттері жергілікті көшірмеден алынады. GitHub тек жаңа бейнелерді көрсетеді.')))
        self.form.append(self.button(self.say('Check updates','Проверить обновления','Жаңартуларды тексеру'),lambda:self.job(['checkupdates'])))
        if not live:
            self.form.append(self.button(self.say('Full system upgrade','Обновить всю систему','Жүйені толық жаңарту'),lambda:self.ask('Arch Linux + tensakiOS · pacman -Syu',lambda:self.job(['pkexec',MANAGER,'upgrade'])),True))
        self.form.append(self.button(self.say('Update history','История обновлений','Жаңарту тарихы'),lambda:self.job(history)))
        self.form.append(self.button('Flatpak · '+self.say('Update','Обновить','Жаңарту'),lambda:self.ask('flatpak --user update',lambda:self.job(['flatpak','--user','update','-y']))))
        self.form.append(self.text('GitHub Releases · ISO','brand'))
        if feed is None:
            repo=Gtk.Entry(placeholder_text='OWNER/REPO',max_length=140)
            repo.set_text(releases.PROJECT)
            version=Gtk.Entry(placeholder_text='0.1-alpha2',max_length=40)
            origin=releases.TRUST/'image'
            if origin.is_file():version.set_text(origin.read_text().strip())
            channel=Gtk.DropDown.new_from_strings(['testing','stable'])
            self.row(repo,self.say('Public repository','Публичный репозиторий','Ашық репозиторий'))
            self.row(version,self.say('Original ISO','Исходный ISO','Бастапқы ISO'))
            self.row(channel,self.say('Channel','Канал','Арна'))
            def connect():
                args=(repo.get_text().strip(),version.get_text().strip(),channel.get_selected_item().get_string())
                def save_feed():
                    releases.connect(*args)
                    later(self.show_page)
                self.job(save_feed)
            self.form.append(self.button(self.say('Follow ISO releases','Следить за новыми ISO','Жаңа ISO нұсқаларын бақылау'),connect))
            return
        self.form.append(self.text(f'{feed.repo}  ·  {feed.channel}  ·  ISO {feed.image}',user=True))
        status=self.text('…')
        link=Gtk.LinkButton.new_with_label('https://github.com/'+feed.repo+'/releases',
                                         tr('Open release on GitHub','Открыть выпуск на GitHub','GitHub шығарылымын ашу'))
        link.set_visible(False)
        self.form.append(status)
        self.form.append(link)
        def show(result,error):
            link.set_visible(False)
            if error:
                status.set_text(tr('Could not check GitHub','Не удалось проверить GitHub','GitHub тексерілмеді')+' · '+error)
            elif not result:
                status.set_text(tr('No matching ISO in the last 50 releases','Среди последних 50 выпусков нет подходящего ISO','Соңғы 50 шығарылымда сәйкес ISO жоқ'))
            else:
                title=tr('New ISO','Новый ISO','Жаңа ISO') if releases.newer(feed,result) else tr('Latest ISO','Последний ISO','Соңғы ISO')
                detail=tr('Use full system upgrade for installed packages.','Для установленных пакетов выберите «Обновить всю систему».','Орнатылған пакеттер үшін жүйені толық жаңартыңыз.') if feed.managed and not live else ''
                if not result.checksum:
                    detail=tr('SHA256 missing. Do not use this image.','Нет SHA256. Не используйте этот образ.','SHA256 жоқ. Бейнені қолданбаңыз.')
                status.set_text((title+' · '+result.version+'\n'+detail).strip())
                link.set_uri(result.url)
                link.set_visible(True)
            refresh.set_sensitive(True)
        def refresh_feed():
            refresh.set_sensitive(False)
            link.set_visible(False)
            status.set_text('…')
            def work():
                try:later(show,releases.latest(feed),None)
                except Exception as error:later(show,None,str(error))
            threading.Thread(target=work,daemon=True).start()
        refresh=self.button(self.say('Check ISO','Проверить ISO','ISO тексеру'),refresh_feed)
        self.form.append(refresh)
        if not live:
            toggle=Gtk.Switch(active=releases.notifications(),valign=Gtk.Align.CENTER)
            toggle.connect('notify::active',lambda w,_:self.attempt(lambda:releases.set_notifications(w.get_active())))
            self.row(toggle,self.say('Notify at login, at most once a day','Проверять при входе не чаще раза в день','Кіру кезінде күніне бір рет тексеру'))
        if not feed.managed:
            def disconnect():
                releases.disconnect()
                self.show_page()
            self.form.append(self.button(self.say('Stop following','Отписаться от ISO','Бақылауды тоқтату'),disconnect))
        refresh_feed()
    def about(self):
        for key,value in about():
            label=self.text(value,'brand',True);label.set_xalign(1)
            self.row(label,key)
        self.form.append(self.button(self.say('Licences','Лицензии','Лицензиялар'),lambda:self.job(['ls','/usr/share/licenses'])))
    def recovery(self):
        for label,fn in [(('Diagnostics','Диагностика','Диагностика'),check),(('Logs','Журналы','Журналдар'),['journalctl','--no-pager','-b','-p','warning','-n','120']),(('Back up settings','Сохранить настройки','Параметрлерді сақтау'),backup)]:
            self.form.append(self.button(self.say(*label),lambda f=fn:self.job(f)))
        def reset():
            self.ask(self.say('Restore the last tensakiOS settings backup?','Восстановить последнюю копию настроек tensakiOS?','tensakiOS параметрлерінің соңғы көшірмесін қалпына келтіру керек пе?'),lambda:self.job(lambda:(restore(),adapters(settings()))[0]))
        self.form.append(self.button(self.say('Restore settings','Восстановить настройки','Параметрлерді қалпына келтіру'),reset))
if __name__=='__main__':
    if os.geteuid()==0 or len(sys.argv)!=2 or sys.argv[1] not in [*PAGES,'personalize']:sys.exit(2)
    page=sys.argv[1]
    GLib.set_prgname('tensaki-'+page)
    app=Gtk.Application(application_id='org.tensakios.'+page)
    def activate(a):
        w=a.get_active_window() or Window(a,page)
        w.present()
    app.connect('activate',activate)
    sys.exit(app.run([sys.argv[0]]))
