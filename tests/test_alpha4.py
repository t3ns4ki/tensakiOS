"""Non-destructive Alpha 4 tests. No privilege, device access or external commands."""
import unittest,tempfile
from pathlib import Path
from test_installer import request, I, blank
from test_alpha3 import acer

class ConsentTests(unittest.TestCase):
    def test_four_digits_or_more(self):
        for value in ('1234','12345678','四一三五'):
            self.assertEqual(I['confirmation'](request(confirm='/dev/vda',password=value,erase=True)),value)
        for value in ('','123','a:bcd','abc\0'):
            with self.assertRaises(ValueError):
                I['confirmation'](request(confirm='/dev/vda',password=value,erase=True))

    def test_review_bound_to_account_and_disk(self):
        disk=acer()
        req=request(storage='erase',target='/dev/sda',autologin=True)
        original=I['plan'](req,I['layouts']([disk],True,'erase'),True)
        for change in [dict(autologin=False),dict(user='testuser2'),dict(fs='btrfs')]:
            self.assertNotEqual(original,I['plan'](dict(req,**change),I['layouts']([disk],True,'erase'),True))
        disk['serial']='replacement'
        self.assertNotEqual(original,I['plan'](req,I['layouts']([disk],True,'erase'),True))
        with self.assertRaises(ValueError):I['packages'](dict(req,autologin='true'))

    def test_autologin_does_not_change_pam(self):
        for profile in ('hyprland','caelestia','gnome','plasma'):
            with tempfile.TemporaryDirectory() as td:
                base=Path(td)
                defaults=base/'usr/share/tensakios/greetd.toml'
                defaults.parent.mkdir(parents=True)
                defaults.write_text('[terminal]\nvt=1\n')
                I['configure_login'](base,request(profiles=profile,user='qauser',autologin=True))
                written=[f for f in (base/'etc').rglob('*') if f.is_file()]
                self.assertTrue(any('qauser' in f.read_text() for f in written))
                self.assertFalse((base/'etc/pam.d').exists())
                self.assertFalse((base/'etc/sudoers.d').exists())
                self.assertFalse((base/'etc/shadow').exists())

    def test_blank_disk_and_boot_devices(self):
        for efi in [True,False]:
            for mode in ['manual','blank','erase']:
                disks=[dict(blank(),live=True),dict(blank('/dev/sda'),tran='usb')]
                self.assertEqual(I['layouts'](disks,efi,mode),{})
