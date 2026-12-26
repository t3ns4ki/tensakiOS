"""Exercise session adapters in a scratch home without calling a real desktop."""
import json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'apps'))
import session
import tensaki_icons as icons

class Preferences(unittest.TestCase):
    def test_session_overrides_saved_profile(self):
        installed=self.root/'sessions.json'
        installed.write_text('{"primary":"gnome","desktops":["gnome","plasma","hyprland","caelestia"]}')
        session.store(dict(self.data,profiles='plasma'))
        with patch.object(session,'SESSIONS',installed):
            for desktop,explicit,expected in [('GNOME','caelestia','gnome'),('KDE','hyprland','plasma'),
                    ('Hyprland','hyprland','hyprland'),('Hyprland','caelestia','caelestia'),('Hyprland','hyprland','hyprland')]:
                with patch.dict(os.environ,XDG_CURRENT_DESKTOP=desktop,TENSAKIOS_HYPR_PROFILE=explicit):
                    current=session.settings()
                    self.assertEqual(current['profiles'],expected)
                    session.store(current)
                    if desktop=='Hyprland':
                        session.hypr_prepare(current)
                        self.assertIn('edition="'+expected+'"',(session.STATE/'hypr.lua').read_text())
            self.assertNotEqual(session.initialized('gnome'),session.initialized('plasma'))
            self.assertEqual(json.loads(installed.read_text())['primary'],'gnome')
    def setUp(self):
        scratch=tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root=Path(scratch.name)
        (self.root/'caelestia.json').write_bytes((base/'desktop-profiles/caelestia/shell.json').read_bytes())
        self.calls=[]
        fake=patch.multiple(session,CONFIG=self.root,STATE=self.root/'prefs',DATA=self.root/'data',SHARE=self.root,APPLICATIONS=self.root,
                            WALL=self.root,run=lambda *args:self.calls.append(args) or True)
        fake.start()
        self.addCleanup(fake.stop)
        self.shell=self.root/'caelestia/shell.json'
        self.data=dict(session.DEFAULTS,profiles='caelestia',theme='light',performance='lightweight')
    def test_pins_and_intervals(self):
        session.hypr_prepare(self.data)
        saved=json.loads(self.shell.read_text())
        self.assertEqual(saved['services']['clockFormat'],'TwentyFourHour')
        self.assertEqual(saved['services']['weatherUnits'],'Celsius')
        self.assertEqual(saved['services']['sensorUnits'],'Celsius')
        saved['launcher']['favouriteApps']=['foot','my-favourite-app']
        saved['services']['weatherUnits']='Fahrenheit'
        self.shell.write_text(json.dumps(saved))
        session.hypr_prepare(dict(self.data,performance='expressive',motion=False))
        next_boot=json.loads(self.shell.read_text())
        self.assertEqual(next_boot['launcher'],saved['launcher'])
        self.assertEqual(next_boot['services']['weatherUnits'],'Fahrenheit')
        self.assertLess(next_boot['dashboard']['resourceUpdateInterval'],saved['dashboard']['resourceUpdateInterval'])
        self.assertEqual(next_boot['appearance']['anim']['durations']['scale'],0)
    def test_pure_no_shell(self):
        session.pure(dict(self.data,profiles='hyprland'),self.root/'black.png',False)
        self.assertFalse(self.shell.exists())
        self.assertFalse({'qs','caelestia','quickshell'} & {c[0] for c in self.calls})
        self.assertIn('edition="hyprland"',(self.root/'prefs/hypr.lua').read_text())
    def test_light_and_dark(self):
        for theme in ('light','dark'):
            self.calls.clear()
            session.caelestia(dict(self.data,theme=theme),self.root/'black.png',False)
            self.assertIn(('caelestia','scheme','set','-n','dynamic','-m',theme,'-v','monochrome'),self.calls)
            self.assertIn(('gsettings','set','org.gnome.desktop.interface','color-scheme','prefer-'+theme),self.calls)
            self.assertTrue(any('--no-smart' in c for c in self.calls))
    def test_gnome_and_plasma(self):
        session.gnome(self.data,self.root/'wall.png',False)
        self.assertIn(('gsettings','set','org.gnome.desktop.interface','enable-animations','false'),self.calls)
        session.plasma(self.data,self.root/'wall.png',False)
        self.assertIn(('plasma-apply-colorscheme','BreezeLight'),self.calls)
    def test_reversible_labels(self):
        app=self.root/'tensaki-settings.desktop'
        original='[Desktop Entry]\nName=tensakiOS\nGenericName=System Settings\nGenericName[ru]=Мои Настройки\nExec=/opt/MyName/CPU\nIcon=tensakios\n'
        app.write_text(original)
        dst=self.root/'data/applications'/app.name
        with patch.dict(os.environ,XDG_CURRENT_DESKTOP='GNOME'):
            session.adapters(dict(self.data,lowercase=True))
            base=original.replace('Icon=tensakios','Icon=tensakios-light')+'StartupWMClass=org.tensakios.settings\nX-tensakios-managed=true\n'
            self.assertEqual(dst.read_text(),base.replace('System Settings','system settings').replace('Мои Настройки','мои настройки'))
            session.adapters(dict(self.data,lowercase=False))
            self.assertEqual(dst.read_text(),base)
            dst.write_text('custom user text')
            session.adapters(dict(self.data,lowercase=True))
            self.assertEqual(dst.read_text(),'custom user text')
            self.assertEqual(app.read_text(),original)
    def test_icons_all_menus_with_and_without_lowercase(self):
        for name in icons.ENTRIES|{'tensaki-user-file.desktop'}:
            (self.root/name).write_text('[Desktop Entry]\nName=tensakiOS\nIcon=tensakios\nGenericName=System Settings\n')
        target=self.root/'data/applications'
        for mode,lower in [('light',False),('dark',True),('light',True)]:
            session.icons(dict(self.data,lowercase=lower),mode)
            self.assertEqual(set(p.name for p in target.iterdir()),icons.ENTRIES)
            for app in target.iterdir():
                text=app.read_text()
                self.assertIn('Icon=tensakios-'+mode+'\n',text)
                self.assertIn('Name=tensakiOS\n',text)
                self.assertIn('GenericName='+('system settings' if lower else 'System Settings')+'\n',text)
            with patch.object(session,'save',side_effect=AssertionError('unnecessary rewrite')):
                session.icons(dict(self.data,lowercase=lower),mode)
        (self.root/'tensaki-settings.desktop').unlink()
        session.icons(self.data,'dark')
        self.assertFalse((target/'tensaki-settings.desktop').exists())
    def test_no_custom_shortcut_modification(self):
        name='tensaki-welcome.desktop'
        (self.root/name).write_text('[Desktop Entry]\nIcon=tensakios\n')
        target=self.root/'data/applications'
        target.mkdir(parents=True)
        external=self.root/'external'
        external.write_text('user secret\n')
        (target/name).symlink_to(external)
        session.icons(self.data,'dark')
        self.assertTrue((target/name).is_symlink())
        self.assertEqual(external.read_text(),'user secret\n')
    def test_native_theme_sources(self):
        kde=self.root/'kdeglobals'
        scheme=self.root/'scheme.json'
        def mode(edition,gs='prefer-dark'):
            return icons.mode_for(edition,'light',gs,kde,scheme)
        for edition in ('gnome','hyprland'):
            self.assertEqual(mode(edition),'dark')
            self.assertEqual(mode(edition,'prefer-light'),'light')
            self.assertEqual(mode(edition,'default'),'light')
        for theme,background in [('dark','28,32,36'),('light','245,246,248,255')]:
            scheme.write_text(json.dumps({'mode':theme}))
            self.assertEqual(mode('caelestia'),theme)
            kde.write_text('[Colors:Window]\nBackgroundNormal='+background+'\n')
            self.assertEqual(mode('plasma'),theme)
        kde.write_text('[General]\nColorScheme=BreezeDark\n')
        self.assertEqual(mode('plasma'),'dark')
        scheme.write_text('{')
        self.assertEqual(mode('caelestia'),'light')
    def desktop_setup(self,edition):
        data=dict(self.data,profiles=edition)
        session.store(data)
        main=self.root/'hypr/hyprland.lua'
        main.parent.mkdir()
        (self.root/'hyprland.lua').write_text('-- QA')
        main.symlink_to(self.root/'hyprland.lua')
        session.hypr_prepare(data)
        return data,session.desktop.read(session,edition)
    def test_windows_input_reboot_and_undo(self):
        data,initial=self.desktop_setup('hyprland')
        want=dict(initial,corners=24,gap=9,speed=27,natural=True,border=0,focus=False)
        reloads=[]
        reload=lambda:reloads.append(True)
        updated=dict(data,keymap='ru')
        session.desktop.apply(session,data,updated,initial,want,reload)
        self.assertEqual(reloads,[True])
        session.hypr_prepare(session.settings())
        text=(session.STATE/'hypr.lua').read_text()
        for field in ['corners=24','gap=9','speed=27','natural=true','border=0','focus=false','keymap="ru"']:
            self.assertIn(field,text)
        self.assertEqual(session.desktop.read(session,'hyprland'),want)
        self.assertFalse(self.shell.exists())
        session.desktop.apply(session,updated,data,want,initial,reload)
        self.assertEqual(session.desktop.read(session,'hyprland'),initial)
        self.assertEqual(session.settings(),data)
    def test_caelestia_merge(self):
        data,initial=self.desktop_setup('caelestia')
        other=json.loads(self.shell.read_text())
        other['launcher']['favouriteApps']=['org.example.Custom']
        other['services']['audioIncrement']=.08
        other['services']['weatherUnits']='Fahrenheit'
        self.shell.write_text(json.dumps(other))
        session.desktop.apply(session,data,data,initial,dict(initial,sidebar=True,clock='TwelveHour'),lambda:None)
        saved=json.loads(self.shell.read_text())
        self.assertEqual(saved['launcher'],other['launcher'])
        self.assertEqual(saved['services']['audioIncrement'],.08)
        self.assertEqual(saved['services']['weatherUnits'],'Fahrenheit')
        self.assertEqual(saved['services']['clockFormat'],'TwelveHour')
        self.assertTrue(saved['sidebar']['showOnHover'])
    def test_save_rollback(self):
        data,initial=self.desktop_setup('caelestia')
        paths=[self.shell,session.STATE/'settings.json',session.STATE/'hypr.lua']
        before=[p.read_bytes() for p in paths]
        calls=[]
        def fail():
            calls.append(True)
            if len(calls)==1:raise RuntimeError('rejected by Hyprland')
        with self.assertRaisesRegex(RuntimeError,'rejected'):
            session.desktop.apply(session,data,dict(data,keymap='ru'),initial,dict(initial,speed=28,sidebar=True),fail)
        self.assertEqual(len(calls),2)
        self.assertEqual(before,[p.read_bytes() for p in paths])
        self.assertFalse((session.STATE/'desktop.json').exists())
    def test_bad_data_and_symlink(self):
        data,initial=self.desktop_setup('caelestia')
        for key,value in [('speed',True),('gap',-1),('speed',101),('tap','false'),('clock','run()')]:
            with self.assertRaises(ValueError):
                session.desktop.apply(session,data,data,initial,dict(initial,**{key:value}),lambda:None)
        self.shell.write_text('broken')
        with self.assertRaises(ValueError):
            session.desktop.apply(session,data,data,initial,dict(initial,sidebar=True),lambda:None)
        self.assertEqual(self.shell.read_text(),'broken')
        self.shell.unlink()
        self.shell.symlink_to(self.root/'caelestia.json')
        with self.assertRaises(ValueError):
            session.desktop.apply(session,data,data,initial,dict(initial,sidebar=True),lambda:None)
        self.assertTrue(self.shell.is_symlink())
    def test_conflicting_and_custom_settings(self):
        data,initial=self.desktop_setup('hyprland')
        session.save(session.STATE/'desktop.json','{"speed":20}')
        with self.assertRaisesRegex(ValueError,'conflict'):
            session.desktop.apply(session,data,data,initial,dict(initial,speed=9),lambda:None)
        main=self.root/'hypr/hyprland.lua'
        main.unlink()
        main.write_text('-- my own configuration')
        with self.assertRaisesRegex(ValueError,'custom'):
            session.desktop.apply(session,data,data,initial,initial,lambda:None)
        self.assertEqual(main.read_text(),'-- my own configuration')
