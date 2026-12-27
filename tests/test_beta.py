"""Beta checks use synthetic package events and an isolated image directory."""
import io, subprocess, tempfile, unittest, sys
from unittest.mock import patch
from pathlib import Path
from test_installer import I
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'apps'))
try:import sticker
except ModuleNotFoundError as exc:
    if exc.name!='PIL':raise
    sticker=None

class Beta(unittest.TestCase):
    def test_counts_real_events(self):
        stream='one downloading...\none downloading...\ntwo downloading...\ninstalling one...\ninstalling two...\n'
        seen=[]
        with patch.dict(I['transaction'].__globals__,step=seen.append):
            res=I['transaction'](['/usr/bin/printf','%s',stream],{},2)
        self.assertEqual(res.returncode,0)
        self.assertEqual(seen,[.29,.41,.52,.63])
    def test_retry(self):
        with patch.dict(I["refresh"].__globals__) as env, patch('time.sleep'):
            for reason,expected in [('failed retrieving file',3),('signature invalid',1)]:
                attempts=[]
                def fail(*cmd):
                    attempts.append(cmd)
                    raise RuntimeError(reason)
                env['command']=fail
                with self.assertRaises(RuntimeError):I['refresh']('/test')
                self.assertEqual(len(attempts),expected)
                self.assertTrue(all(cmd[0]=='pacman' and '-Sy' in cmd for cmd in attempts))
    @unittest.skipUnless(sticker,'Requires python-pillow')
    def test_gif(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'animation.gif'
            dest=Path(temp)/'media.image'
            frames=[sticker.Image.new('RGB',(800,300),color) for color in ('red','blue')]
            frames[0].save(path,save_all=True,append_images=frames[1:],loop=0,duration=[110,160])
            sticker.export(path,dest,1.25,.85,.5)
            with sticker.open_image(dest) as im:
                self.assertEqual((im.size,im.n_frames,im.info['loop']),((224,224),2,0))
                self.assertEqual([f.info['duration'] for f in sticker.ImageSequence.Iterator(im)],[110,160])
    @unittest.skipUnless(sticker,'Requires python-pillow')
    def test_pan(self):
        im=sticker.Image.new('RGB',(512,128),'red')
        im.paste('blue',(256,0,512,128))
        for x,color in [(0,(255,0,0)),(1,(0,0,255))]:
            self.assertEqual(sticker.picture(im,1,x,.5).getpixel((110,110))[:3],color)

class TransferErrors(unittest.TestCase):
    def test_bounded_network_failure(self):
        import runpy
        from unittest.mock import MagicMock
        m=runpy.run_path('apps/manage')
        tail='failed retrieving file: Operation too slow\nfailed to commit transaction (download library error)'
        for action,reason,calls in [(['-Syu'],tail,3),(['-R'],tail,1),
                (['-Syu'],'invalid signature',1),(['-Syu'],'filesystem full',1)]:
            proc=MagicMock(stderr=[reason])
            proc.wait.return_value=1
            with patch('subprocess.Popen') as launch,patch('time.sleep'),patch('builtins.print'):
                launch.return_value.__enter__.return_value=proc
                self.assertEqual(m['apply'](action),1)
                self.assertEqual(launch.call_count,calls)
