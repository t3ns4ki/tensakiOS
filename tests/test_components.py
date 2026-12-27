"""Offline tests. Never change a desktop, start a privileged command or access a disk device."""
from pathlib import Path as P
import unittest, tempfile, runpy, json, sys, struct, os, re
from unittest.mock import patch
from xml.etree import ElementTree as ET
sys.path.insert(0,str(P('apps').resolve()))
import session,logic
transaction=runpy.run_path('apps/manage')['transaction']

class Desktop(unittest.TestCase):
    def test_transactions(self):
        self.assertEqual(transaction(['upgrade']),['-Syu'])
        self.assertEqual(transaction(['install','firefox']),['-Syu','--needed','--','firefox'])
        for q in ['-S','/tmp/a','x;id','foo bar','*','--root','a\nb']:
            with self.assertRaises(ValueError):transaction(['install',q])
        for q in ('pacman','base','linux','tensakios-release','polkit'):
            with self.assertRaises(ValueError):transaction(['remove',q])
        self.assertEqual(logic.packages('Flatpak','install','org.mozilla.firefox')[:3],['flatpak','--user','install'])
        with self.assertRaises(ValueError):logic.packages('AUR','install','example')
    def test_labels(self):
        for s,want in [('System Update','system update'),('tensakiOS 0.1 Alpha','tensakiOS 0.1 alpha'),
                       ('CPU GPU RAM','CPU GPU RAM'),('Перезапуск','перезапуск'),('Қолданбалар','қолданбалар')]:
            self.assertEqual(session.caption(s,{'lowercase':True}),want)
            self.assertEqual(session.caption(s,{'lowercase':False}),s)
    def test_preferences(self):
        with tempfile.TemporaryDirectory() as d, patch.object(session,'STATE',P(d)), patch.object(logic,'STATE',P(d)):
            state=dict(session.DEFAULTS,theme='light',motion=False,performance='lightweight',lowercase=True)
            session.store(state)
            saved=logic.backup()
            session.store(dict(state,theme='dark'))
            self.assertEqual(logic.restore(),saved)
            self.assertEqual(session.settings(),state)
            for bad in ({'theme':'../path'},{'motion':1},{'profiles':'foo'},{'keymap':'fr;id'},{'wallpaper':'/tmp/file'}):
                with self.assertRaises(ValueError):session.validate(bad)
    def test_policies(self):
        for path in ['installer/installer.policy','apps/manage.policy']:
            p=ET.parse(path)
            self.assertEqual(p.findtext('action/defaults/allow_any'),'no')
            self.assertEqual(p.findtext('action/defaults/allow_inactive'),'no')
            self.assertTrue(p.findtext('action/annotate').startswith('/usr/lib/tensakios/'))

class Images(unittest.TestCase):
    def test_shapes(self):
        s=json.loads(P('themes/shapes.json').read_text())
        self.assertTrue(set('Circle Cookie4Sided Cookie6Sided Cookie7Sided Cookie9Sided Cookie12Sided SoftBurst Pill Oval Clover4Leaf Clover8Leaf'.split())<=s['shapes'].keys())
        self.assertNotIn('SoftBoom',s['shapes'])
        self.assertEqual(len(s['morphs']),4)
        for first,second in s['morphs']:
            self.assertTrue(len(first)==len(second)>3)
            self.assertTrue(all(len(c)==8 for c in first+second))
        self.assertEqual(len(list(P('plymouth').glob('frame-*.png'))),24)
    def test_assets(self):
        for kind in ['logo','symbol']:
            for color in ['white','black']:
                p=ET.parse(f'branding/{kind}-{color}.svg')
                self.assertGreater(len(p.findall('.//{*}path')),0)
                self.assertFalse(p.findall('.//{*}image'))
                data=P(f'branding/{kind}-{color}-512.png').read_bytes()
                self.assertEqual(data[25],6)
        dims=set()
        for f in P('wallpapers').glob('*.png'):
            dims.add(struct.unpack('>II',f.read_bytes()[16:24]))
        self.assertEqual(len(list(P('wallpapers').glob('*.png'))),20)
        self.assertEqual(len(dims),5)
        self.assertIn((3840,2160),dims)
    def test_release(self):
        release=P('packages/tensakios-release/os-release').read_text()
        self.assertEqual(dict(line.split('=',1) for line in release.splitlines()),{
            'NAME':'"tensakiOS"','PRETTY_NAME':'"tensakiOS 0.6 Beta"','ID':'tensakios','ID_LIKE':'arch',
            'VERSION':'"0.6 Beta"','VERSION_ID':'"0.6"','BUILD_ID':'rolling','RELEASE_TYPE':'development','LOGO':'tensakios'})
        self.assertEqual(len(list(P('packages').glob('tensakios-*/PKGBUILD'))),16)
        self.assertNotRegex(P('archiso/pacman.conf').read_text(),r'Never|TrustAll')
        self.assertIn('Required DatabaseRequired TrustedOnly',P('scripts/stage-live').read_text())
        self.assertIn('exec: [ tensaki ]',P('installer/settings.conf').read_text())
        self.assertIn('tensaki-install',P('archiso/airootfs/etc/xdg/labwc/autostart').read_text())
        self.assertNotIn('tensaki-install',P('apps/autostart.desktop').read_text())
    def test_installer_respects_aspect_ratio(self):
        desc=P('installer/branding/tensakios/branding.desc').read_text()
        self.assertIn('productLogo: symbol.png',desc)
        self.assertIn('productWelcome: welcome.png',desc)
        dims=lambda path:struct.unpack('>II',P(path).read_bytes()[16:24])
        self.assertEqual(dims('branding/symbol-white-256.png'),(256,256))
        width,height=dims('branding/logo-black-1024.png')
        self.assertGreater(width,4*height)

if __name__=='__main__':unittest.main()
