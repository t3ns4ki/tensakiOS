#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Short first-run guide. Also available on demand from the application menu."""
import os,sys
import gi
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,Gdk,GLib
from session import settings,edition_for,SHARE,STATE,save,WALL
from ui import tr,vertical
from gallery import picture

def pages(edition):
    intro=tr('Welcome to tensakiOS','Добро пожаловать в tensakiOS','tensakiOS жүйесіне қош келдіңіз')
    text=tr('A quick guide to your desktop. You can reopen this tour from the applications menu.',
            'Короткое знакомство с рабочим столом. Тур можно снова открыть из меню приложений.',
            'Жұмыс үстелімен танысыңыз. Турды қолданбалар мәзірінен қайта аша аласыз.')
    keyboard='Super + Shift + Space'
    if edition=='gnome':
        launch=tr('Open Activities and search for tensaki Start.', 'Откройте «Обзор» и найдите «Пуск».','Шолудан tensaki Start қолданбасын табыңыз.')
    else:
        launch=tr('Press the tensaki logo or use ','Нажмите на знак tensaki или сочетание ','tensaki белгісін немесе мына пернелерді басыңыз — ')+keyboard+'.'
    return [
        ('grove',intro,text,'gnome-tour' if edition in ('gnome','m3e') else None),
        ('night',tr('Find your apps','Приложения под рукой','Қолданбаларыңызды табыңыз'),
         launch+' '+tr('Type a name or pick a recent app.','Введите название или выберите недавнее приложение.','Атауын енгізіңіз немесе соңғыларын таңдаңыз.'),'start'),
        ('mocha',tr('Make it yours','Свой стиль','Өз стиліңіз'),
         tr('Try a theme, then choose icons and wallpaper separately. Use Apply to save it.',
            'Примерьте тему, подберите значки и обои по отдельности. Нажмите «Применить», чтобы сохранить выбор.',
            'Тақырыпты, белгішелерді және тұсқағазды таңдаңыз. Сақтау үшін «Қолдану» батырмасын басыңыз.'),'personalize'),
        ('coast',tr('Choose the pace','Выберите ритм','Жылдамдықты таңдаңыз'),
         tr('Lightweight reduces effects. Balanced keeps transitions short. Expressive adds more motion where supported.',
            'Lightweight экономит ресурсы. Balanced оставляет короткие переходы. Expressive добавляет эффекты, доступные в вашем окружении.',
            'Lightweight ресурстарды үнемдейді. Balanced ауысуларды қысқартады. Expressive қосымша әсерлерді қосады.'),'settings'),
        ('grove',tr('Ready to go','Можно начинать','Барлығы дайын'),
         tr('Install apps with tensaki Software. Use tensaki Update for system updates. Lock your screen with Super + L.',
            'Устанавливайте приложения через tensaki Software, а обновления системы — через tensaki Update. Super + L блокирует экран.',
            'Қолданбаларды tensaki Software арқылы орнатыңыз. Жүйені tensaki Update арқылы жаңартыңыз. Super + L экранды құлыптайды.'),'update')]

class Tour(Gtk.ApplicationWindow):
    def __init__(self,app):
        super().__init__(application=app,title='tensakiOS',default_width=684,default_height=514)
        data=settings()
        self.pages=pages(edition_for(data))
        self.index=0
        self.set_icon_name('tensakios-'+data['theme'])
        header=Gtk.HeaderBar()
        brand=picture(SHARE/('logo-white-512.png' if data['theme']=='dark' else 'logo-black-512.png'),116,27)
        brand.set_content_fit(Gtk.ContentFit.CONTAIN)
        brand.set_valign(Gtk.Align.CENTER)
        header.set_title_widget(brand)
        self.set_titlebar(header)
        css=Gtk.CssProvider()
        dark=data['theme']=='dark'
        colors=('#191927','#f3edff','#d1baff','#313249') if dark else ('#e7e6f2','#24213a','#5d439a','#d5cee9')
        css.load_from_string('''
        .tour, .tour headerbar {background:%s;color:%s;}
        .tour label {font-size:16px;}
        .tour .headline {font-size:27px;font-weight:800;letter-spacing:-0.5px;}
        .tour .step {color:%s;font-size:13px;font-weight:bold;}
        .tour button:not(.titlebutton) {border-radius:24px;padding:9px 16px;background:%s;color:inherit;}
        .tour button.primary {background:%s;color:%s;}
        .tour button:hover {outline:2px solid %s;}
        .tour picture.wall {border-radius:24px;}
        '''%(*colors,colors[2],colors[0],colors[2]))
        self.add_css_class('tour')
        Gtk.StyleContext.add_provider_for_display(self.get_display(),css,600)
        body=vertical(12)
        for side in ('top','bottom','start','end'):getattr(body,'set_margin_'+side)(20)
        self.set_child(body)
        self.stack=Gtk.Stack(vexpand=True,transition_duration=0 if data['performance']=='lightweight' or not data['motion'] else 260)
        scroll=Gtk.ScrolledWindow(vexpand=True,hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(self.stack)
        body.append(scroll)
        for i,(key,title,description,cmd) in enumerate(self.pages):
            column=vertical(10)
            art=picture(WALL/(key+'-fhd.png'),270,180)
            art.set_hexpand(True)
            column.append(art)
            column.append(Gtk.Label(label=title,xalign=0,wrap=True,css_classes=['headline']))
            column.append(Gtk.Label(label=description,xalign=0,wrap=True,max_width_chars=64))
            if cmd:
                label={'gnome-tour':tr('GNOME Tour','Тур GNOME','GNOME туры'),'start':tr('Open Start','Открыть «Пуск»','Іске қосу'),
                       'personalize':tr('Personalization','Персонализация','Даралау'),
                       'settings':'tensaki Settings','update':'tensaki Update'}[cmd]
                link=Gtk.Button(label=label,halign=Gtk.Align.START)
                link.connect('clicked',lambda btn,c=cmd:self.launch(c,btn))
                column.append(link)
            self.stack.add_named(column,str(i))
        bar=Gtk.Box(spacing=8)
        self.step=Gtk.Label(xalign=0,hexpand=True,css_classes=['step'])
        bar.append(self.step)
        self.back=Gtk.Button(label=tr('Back','Назад','Артқа'))
        self.back.connect('clicked',lambda *_:self.show_step(self.index-1))
        bar.append(self.back)
        self.forward=Gtk.Button(css_classes=['primary'])
        self.forward.connect('clicked',lambda *_:self.show_step(self.index+1))
        bar.append(self.forward)
        body.append(bar)
        self.show_step(0)
        keys=Gtk.EventControllerKey()
        keys.connect('key-pressed',self.key)
        self.add_controller(keys)
        self.connect('close-request',self.finish)
    def key(self,_,key,*args):
        if key==Gdk.KEY_Escape:self.close()
        elif key in (Gdk.KEY_Left,Gdk.KEY_Right):self.show_step(self.index+(1 if key==Gdk.KEY_Right else -1))
        else:return False
        return True
    def launch(self,cmd,button):
        try:GLib.spawn_command_line_async(cmd if cmd=='gnome-tour' else 'tensaki-'+cmd)
        except GLib.Error as error:button.set_label(str(error))
    def show_step(self,idx):
        if idx<0:return
        if idx>=len(self.pages):
            self.close()
            return
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT if idx>self.index else Gtk.StackTransitionType.SLIDE_RIGHT)
        self.index=idx
        self.stack.set_visible_child_name(str(idx))
        self.step.set_text(f'0.6 Beta   ·   {idx+1}  /  {len(self.pages)}')
        self.back.set_sensitive(idx>0)
        self.forward.set_label(tr('Finish','Готово','Дайын') if idx+1==len(self.pages) else tr('Next','Дальше','Келесі'))
    def finish(self,*_):
        save(STATE/'welcomed','1')
        return False

if __name__=='__main__':
    if os.geteuid()==0:sys.exit(2)
    GLib.set_prgname('tensaki-tour')
    app=Gtk.Application(application_id='org.tensakios.tour')
    def activate(a):
        window=a.get_active_window() or Tour(a)
        window.present()
    app.connect('activate',activate)
    sys.exit(app.run([sys.argv[0]]))
