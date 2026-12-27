"""Offline projection tests. Do not access the host desktop or run a compositor."""
import json, os, sys, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'apps'))
import profiles, session

class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = base = Path(tmp.name)
        (base/'caelestia.json').write_bytes((root/'desktop-profiles/caelestia/shell.json').read_bytes())
        (base/'sessions.json').write_text('{}')
        self.calls=[]
        changes = patch.multiple(session, CONFIG=base, STATE=base/'prefs', SESSIONS=base/'sessions.json',
            DATA=base/'data', SHARE=base, WALL=base, APPLICATIONS=base/'empty',
            run=lambda *args: self.calls.append(args) or True, m3e_assets=lambda *a: None,
            m3e_palette=lambda data,path:self.calls.append(('shell',profiles.effects(data,'m3e'))))
        changes.start()
        self.addCleanup(changes.stop)
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def exercise(self, edition, index):
        data=dict(session.DEFAULTS,profiles=edition,performance=profiles.MODES[index])
        name={'gnome':'GNOME','m3e':'tensakim3e:GNOME','plasma':'KDE'}.get(edition,'Hyprland')
        os.environ.update(XDG_CURRENT_DESKTOP=name,TENSAKIOS_HYPR_PROFILE=edition)
        session.store(data)
        data=session.settings()
        self.assertEqual(data['profiles'],edition)
        self.assertEqual(data['performance'],profiles.MODES[index])
        session.adapters(data)
        self.assertIn(('powerprofilesctl','set',('power-saver','balanced','performance')[index]),self.calls)
        if edition in ('gnome','m3e'):
            self.assertIn(('gsettings','set','org.gnome.desktop.interface','enable-animations',
                           'true' if index else 'false'),self.calls)
            self.assertIn(('gsettings','set','org.tensakios.windows','animation-factor',('1.0','0.85','1.0')[index]),self.calls)
            actual=[item[1] for item in self.calls if item[0]=='shell']
            self.assertEqual(bool(actual),edition=='m3e')
            if actual:
                self.assertEqual(actual[0]['blur'],index==2)
                self.assertEqual(actual[0]['spring'],(0,180,355)[index])
        elif edition=='plasma':
            self.assertIn(('kwriteconfig6','--file','kwinrc','--group','Plugins','--key','blurEnabled',
                           'true' if index else 'false'),self.calls)
            self.assertIn(('kwriteconfig6','--file','kdeglobals','--group','KDE','--key','AnimationDurationFactor',
                           ('0','0.75','1.1')[index]),self.calls)
        else:
            text=(session.STATE/'hypr.lua').read_text()
            self.assertIn('shadow='+('true' if index==2 else 'false'),text)
            self.assertIn('passes='+('2' if index==2 else '1'),text)
            config=self.base/'caelestia/shell.json'
            self.assertEqual(config.exists(),edition=='caelestia')
            if config.exists():
                shell=json.loads(config.read_text())
                self.assertEqual(shell['appearance']['anim']['durations']['scale'],(0,.84,1)[index])
                self.assertEqual(shell['dashboard']['resourceUpdateInterval'],(3500,2000,1000)[index])

    def test_switching_keeps_global_mode(self):
        session.store(dict(session.DEFAULTS,profiles='m3e',performance='expressive'))
        for desktop,expected in [('GNOME','gnome'),('tensakim3e:GNOME','m3e'),('KDE','plasma')]:
            os.environ['XDG_CURRENT_DESKTOP']=desktop
            self.assertEqual((session.settings()['profiles'],session.settings()['performance']),(expected,'expressive'))

    def test_mode_isolation(self):
        base=root/'desktop-profiles/m3e'
        mode=json.loads((base/'session/tensakim3e.json').read_text())
        self.assertEqual(mode['parentMode'],'user')
        self.assertEqual(mode['enabledExtensions'],['m3e@tensakios'])
        self.assertEqual(json.loads((base/'m3e@tensakios/metadata.json').read_text())['session-modes'],['tensakim3e'])
        self.assertNotIn('m3e@tensakios',(root/'desktop-profiles/gnome/90_tensakios.gschema.override').read_text())
        self.assertIn('org.gnome.Shell@tensakim3e.service',(base/'session/tensakim3e.conf').read_text())
        self.assertTrue(ElementTree.parse(base/'org.tensakios.m3e.gschema.xml').find('schema').attrib['id']=='org.tensakios.m3e')

    def test_dynamic_and_manual_roles(self):
        self.assertNotEqual(profiles.from_pixels([(164,30,70)]),profiles.from_pixels([(30,70,164)]))
        self.assertEqual(profiles.from_pixels([(22,22,22)]),profiles.SEEDS)
        data=dict(session.DEFAULTS,dynamic=False,m3e_primary='#987654',m3e_secondary='#123456',m3e_accent='#ffff00')
        self.assertEqual(profiles.palette(session.validate(data),None),('#987654','#123456','#ffff00'))
        for value in ('red','#000; color:red','#abcdefab',None):
            with self.assertRaises(ValueError):session.validate(dict(data,m3e_accent=value))

for edition in profiles.EDITIONS:
    for index,mode in enumerate(profiles.MODES):
        setattr(Profiles,f'test_{edition}_{mode}',lambda self,e=edition,i=index:self.exercise(e,i))
