"""Test the exact installer against temporary paths and virtual calls only."""
import os, stat, tempfile, unittest, types
from pathlib import Path
from unittest.mock import patch
from test_installer import I, request, blank

class Alpha5(unittest.TestCase):
    def test_lts_and_desktop_separation(self):
        self.assertEqual(I['C']['profiles']['plasma']['service'],'sddm')
        for lang in ['ru_RU.UTF-8','en_US.UTF-8']:
            for profile in I['C']['profiles']:
                got=I['packages'](request(kernel='linux-lts',locale=lang,profiles=profile))
                self.assertIn('linux-lts',got)
                self.assertNotIn('linux',got)
                self.assertEqual([name for name in I['C']['profiles'] if 'tensakios-'+name in got],['gnome','m3e'] if profile=='m3e' else [profile])
    def test_busy_recovery(self):
        calls=[]
        def command(*args):
            if args[0]=='umount':
                calls.append(args)
                if len(calls)<3:raise RuntimeError('target is busy')
        with patch.dict(I,command=command,time=types.SimpleNamespace(sleep=lambda d:None),trace=lambda s:None):
            I['release_mount']('/mock/target')
            self.assertEqual(calls,[('umount','-R','/mock/target')]*3)
    def test_real_failure_propagates(self):
        for message in ('target is busy','I/O error'):
            def broken(*args):
                if args[0]=='umount':raise RuntimeError(message)
            with patch.dict(I,command=broken,time=types.SimpleNamespace(sleep=lambda d:None),trace=lambda s:None):
                with self.assertRaisesRegex(RuntimeError,message):I['release_mount']('/mock/target',2)
    def test_permissions_and_symlinks(self):
        with tempfile.TemporaryDirectory() as area:
            root=Path(area)
            (root/'etc').mkdir(mode=0o700)
            secret=root/'etc/secret'
            secret.write_text('fixture')
            secret.chmod(0o600)
            def owned(fd):
                info=os.fstat(fd)
                return types.SimpleNamespace(st_uid=0,st_gid=0,st_mode=info.st_mode)
            mock=types.SimpleNamespace(open=os.open,close=os.close,fstat=owned,fchmod=os.fchmod,
                O_RDONLY=os.O_RDONLY,O_NOFOLLOW=os.O_NOFOLLOW,O_DIRECTORY=os.O_DIRECTORY)
            with patch.dict(I,os=mock,trace=lambda m:None):
                I['ensure_layout'](root,True)
                self.assertEqual(stat.S_IMODE((root/'etc').stat().st_mode),0o755)
                self.assertEqual(stat.S_IMODE(secret.stat().st_mode),0o600)
                (root/'etc').rename(root/'wrong')
                (root/'etc').symlink_to(root/'wrong')
                with self.assertRaises(OSError):I['ensure_layout'](root,True)
    def test_sddm_autologin(self):
        with tempfile.TemporaryDirectory() as area:
            target=Path(area)
            I['configure_login'](target,request(profiles='plasma',autologin=True))
            self.assertIn('Session=plasma.desktop',(target/'etc/sddm.conf.d/50-tensakios.conf').read_text())
