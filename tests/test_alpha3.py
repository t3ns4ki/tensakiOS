"""All fixture names refer to Python objects. No disks or devices are accessed."""
import unittest
from unittest.mock import patch
from test_installer import blank, shared_disk, request, I, GiB, Simulation as _Simulation


def acer():
    d=blank('/dev/sda',int(931.5*GiB))
    d.update(pttype='gpt',tran='sata')
    esp,_,luks=shared_disk()['children']
    esp.update(path='/dev/sda1',size=2*GiB)
    luks.update(path='/dev/sda2',size=int(929.5*GiB),fstype='crypto_LUKS',
                parttype='ca7d7ccb-63ed-4c53-861c-1742536059cc')
    d['children']=[esp,luks]
    return d


class Alpha3(unittest.TestCase):
    def test_live_usb_and_acer(self):
        usb=dict(blank('/dev/sdb',int(14.4*GiB)),live=True,tran='usb')
        disks=[acer(),usb]
        self.assertFalse(I['layouts'](disks,True,'blank'))
        self.assertEqual(list(I['layouts'](disks,True,'erase')),['/dev/sda'])
        options=I['layouts'](disks,True,'manual')
        self.assertEqual(list(options),['/dev/sda2 + /dev/sda1'])
        plan=I['plan'](request(storage='manual',target=next(iter(options))),options,True)
        self.assertIn('DESTROY LUKS',plan)
        self.assertIn('KEEP /dev/sda1',plan)
        self.assertNotIn('FORMAT /dev/sda1',plan)
        self.assertFalse(I['layouts'](disks,False,'manual'))

    def test_erase_requires_second_confirmation(self):
        opts=I['layouts']([acer()],False,'erase')
        req=request(target='/dev/sda',confirm='/dev/sda',erase=True,password='sample-test',storage='erase')
        plan=I['plan'](req,opts,False)
        for path in ['sda1','sda2']:
            self.assertIn('DELETE /dev/'+path,plan)
        for token in (False,None,1,'yes'):
            with self.assertRaises(ValueError):I['confirmation'](dict(req,loss=token))
        self.assertEqual(I['confirmation'](dict(req,loss=True)),'sample-test')

    def test_usb_large_live_internal_busy_locked_and_decrypted(self):
        for flags in [dict(live=True),dict(tran='usb'),dict(rm=True),dict(ro=True),
                      dict(mountpoints=['/run/archiso/bootmnt'])]:
            for mode in ('manual','erase','blank'):
                self.assertFalse(I['layouts']([dict(acer(),**flags),dict(blank(),**flags)],True,mode))
        disk=acer()
        disk['children'][1]['children']=[dict(blank('/dev/mapper/crypt'),type='crypt')]
        self.assertFalse(I['layouts']([disk],True,'erase'))
        self.assertFalse(I['layouts']([disk],True,'manual'))

    def test_mbr(self):
        disk=acer()
        disk['pttype']='dos'
        esp,root=disk['children']
        esp['parttype']='0xef'
        root.update(fstype='ext4',parttype='0x83')
        self.assertEqual(list(I['layouts']([disk],False,'manual')),['/dev/sda2'])
        self.assertEqual(list(I['layouts']([disk],True,'manual')),['/dev/sda2 + /dev/sda1'])

    def test_real_boot_parent_filter_with_fixture(self):
        import json
        d=acer()
        d['children'][0]['maj:min']='8:1'
        d['children'][1]['maj:min']='8:2'
        with patch.dict(I,command=lambda *a:'8:1' if a[0]=='findmnt' else json.dumps(dict(blockdevices=[d]))):
            self.assertFalse(I['layouts'](I['inventory'](),True,'erase'))
        with patch.dict(I,command=lambda *a:'9:4' if a[0]=='findmnt' else json.dumps(dict(blockdevices=[d]))):
            with self.assertRaises(ValueError):I['inventory']()

    def test_zen_and_fastfetch(self):
        for profile in I['C']['profiles']:
            pkgs=I['packages'](request(profiles=profile,kernel='linux-zen',nvidia=True))
            for pkg in ('linux-zen','linux-zen-headers','tensakios-fastfetch','tensakios-'+profile):
                self.assertIn(pkg,pkgs)
            self.assertNotIn('linux-lts',pkgs)

    def test_luks_refusal_before_access(self):
        fixtures=_Simulation()
        fixtures.setUp()
        try:
            disk=fixtures.disk=acer()
            opts=I['layouts']([disk],True,'manual')
            target=next(iter(opts))
            req=request(target=target,confirm=target,erase=True,password='sample-test',storage='manual')
            req['plan']=I['plan'](req,opts,True)
            with self.assertRaisesRegex(ValueError,'LUKS'):I['install'](req)
            self.assertEqual([c[0] for c in fixtures.calls],['findmnt'])
        finally:fixtures.doCleanups()


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Alpha3)
