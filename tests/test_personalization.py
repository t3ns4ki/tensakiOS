"""Exercise the actual preferences and generated assets without changing the session."""
import json,os,runpy,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'apps'))
import looks,profiles,session

class Personalization(unittest.TestCase):
    def test_presets_round_trip(self):
        for key,look in looks.LOOKS.items():
            with self.subTest(key=key),tempfile.TemporaryDirectory() as tmp,patch.object(session,'STATE',Path(tmp)):
                data=dict(session.DEFAULTS,performance='expressive')
                looks.apply(data,key)
                session.store(data)
                restored=session.settings()
                self.assertEqual(restored['iconset'],key)
                self.assertEqual(restored['performance'],'expressive')
                self.assertEqual(profiles.palette(restored,None),(look.primary,look.secondary,look.accent))
                restored['iconset']='system'
                self.assertEqual(session.validate(restored)['wallpaper'],key+'-fhd')

    def test_unknown_look_and_icon(self):
        for key in ('look','iconset','wallpaper'):
            with self.assertRaises(ValueError):session.validate({key:'../../icon'})

    def test_mirror_errors(self):
        retry=runpy.run_path(str(ROOT/'apps/manage'))['retry_download']
        for reason,expected in [('503',True),('429',True),('403',False),('503 invalid signature',False)]:
            text='failed retrieving file URL returned error: '+reason+'\nfailed to synchronize all databases'
            self.assertEqual(retry(['-Syu'],text),expected)
            self.assertFalse(retry(['-R'],text))

    def test_native_tour_identity(self):
        live=(ROOT/'archiso/live-release').read_text()
        release=(ROOT/'packages/tensakios-release/os-release').read_text()
        for meta in (live,release):
            self.assertIn('PRETTY_NAME="tensakiOS 0.6 Beta"',meta)
            self.assertIn('NAME="tensakiOS"',meta)
        self.assertIn("'gnome-tour'",(ROOT/'packages/tensakios-gnome/PKGBUILD').read_text())
        self.assertIn('iso_version=0.6-beta',(ROOT/'archiso/profiledef.sh').read_text())

    def test_fallback_without_touching_real_session(self):
        script=(ROOT/'desktop-profiles/m3e/session/tensaki-m3e').read_text()
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            # Intercept both programs. Never run gnome-session from a unit test.
            marker=Path(tmp)/'tensakios/m3e-starting'
            marker.parent.mkdir()
            for version,broken,expected in [('51.2',False,'tensakim3e'),('52.0',False,'gnome'),('51.2',True,'gnome')]:
                if broken:marker.write_text('51')
                content=script.replace('/usr/bin/gnome-shell --version',f'echo GNOME Shell {version}')
                content=content.replace('exec /usr/bin/gnome-session','exec echo')
                content=content.replace('/usr/share/gnome-shell/extensions','desktop-profiles/m3e')
                self.assertNotIn('/usr/bin/gnome-session',content)
                out=subprocess.check_output(['/bin/sh','-c',content],cwd=ROOT,text=True,env={'XDG_CACHE_HOME':tmp})
                self.assertEqual(out.strip(),'--session='+expected)
            self.assertTrue(marker.with_name('m3e-starting.failed').exists())
