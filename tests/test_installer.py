"""Installer unit tests. The virtual commands below never spawn any processes."""
import copy
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parents[1]/'installer'
I=runpy.run_path(str(BASE/'installer'))['install'].__globals__
C=I['C']
GiB=2**30


def blank(path='/dev/vda',size=32*GiB):
    return dict(path=path, type='disk', ro=False, mountpoints=[None], size=size,
                fstype=None, pttype=None, model='Test', serial='A', **{'maj:min':'252:0'})


def shared_disk():
    disk=blank('/dev/nvme0n1',64*GiB)
    disk.update(pttype='gpt')
    def part(number,kind,fs,size):
        return dict(path=disk['path']+'p'+str(number),type='part',ro=False,mountpoints=[None],
                    size=size,parttype=kind,fstype=fs,partuuid='PART-'+str(number),uuid='FS-'+str(number))
    disk['children']=[
        part(1,'c12a7328-f81f-11d2-ba4b-00a0c93ec93b','vfat',GiB),
        part(2,'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7','ntfs',30*GiB),
        part(3,'0fc63daf-8483-4772-8e79-3d69d8477de4','ext4',32*GiB)]
    return disk


def request(**overrides):
    req=dict(profiles='gnome',locale='kk_KZ.UTF-8',keymap='kz',zone='Asia/Almaty',fs='ext4',
             theme='dark',performance='balanced',kernel='linux',lowercase=True,nvidia=False,
             apps=[],user='tester',target='/dev/vda')
    return dict(req,**overrides)


class Planning(unittest.TestCase):
    def test_job_registered_for_execution(self):
        sequence=(BASE/'settings.conf').read_text()
        self.assertLess(sequence.index('show: [ welcome, tensaki, summary ]'),sequence.index('exec: [ tensaki ]'))
        self.assertLess(sequence.index('exec: [ tensaki ]'),sequence.index('show: [ finished ]'))

    def test_empty_extras_survive_qprocess_trim(self):
        choices=I['layouts']([blank()],False)
        plan=I['plan'](request(),choices,False)
        self.assertEqual(plan,plan.strip())
        self.assertIn('BIOS MBR /dev/vda',plan)
        self.assertIn('FORMAT /dev/vda2',plan)

    def test_manual_requires_uefi_and_unused_partitions(self):
        disk=shared_disk()
        self.assertFalse(I['layouts']([disk],False))
        choices=I['layouts']([disk],True)
        self.assertEqual(list(choices),['/dev/nvme0n1p3 + /dev/nvme0n1p1'])
        plan=I['plan'](request(target=next(iter(choices))),choices,True)
        self.assertIn('KEEP /dev/nvme0n1p1',plan)
        self.assertIn('FORMAT /dev/nvme0n1p3',plan)
        self.assertNotIn('p2',plan)
        disk['children'][1]['mountpoints']=['/media/other']
        self.assertFalse(I['layouts']([disk],True))

    def test_unknown_and_occupied_disks_excluded(self):
        for changes in [dict(fstype='ntfs'),dict(ro=True),dict(pttype='gpt'),dict(size=23*GiB),
                        dict(mountpoints=['/']),dict(path='/dev/loop0'),dict(path='/dev/vda1'),
                        dict(path='/dev/sda\n'),dict(type='rom')]:
            with self.subTest(changes=changes):
                self.assertFalse(I['layouts']([dict(blank(),**changes)],True))

    def test_device_names(self):
        for name,separator in [('vda',''),('sdc',''),('nvme0n1','p'),('mmcblk1','p')]:
            path='/dev/'+name
            self.assertEqual(I['partitions'](path),(path+separator+'1',path+separator+'2'))

    def test_invalid_choices(self):
        for changes in [dict(user='live'),dict(user='root'),dict(user='gdm'),dict(user='-u'),
                        dict(lowercase=1),dict(nvidia='yes'),dict(zone='../UTC'),dict(fs='ntfs'),
                        dict(apps=['--ignore']),dict(apps=['firefox','firefox']),dict(kernel='custom')]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                I['packages'](request(**changes))

    def test_requires_explicit_confirmation(self):
        good=request(confirm='/dev/vda',password='unit-test-only',erase=True)
        for changes in [dict(password='too'),dict(password='wrong\nvalue'),dict(password='wrong:value'),
                        dict(confirm='/dev/vdb'),dict(erase=1),dict(erase=False)]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                I['confirmation'](dict(good,**changes))
        self.assertEqual(I['confirmation'](good),'unit-test-only')
        self.assertNotIn('password',good)

    def test_profiles_are_exclusive(self):
        for profile,details in C['profiles'].items():
            selected=set(I['packages'](request(profiles=profile,kernel='both',nvidia=True)))
            self.assertTrue({'linux','linux-lts','linux-headers','linux-lts-headers','nvidia-open-dkms'}<=selected)
            self.assertEqual(selected & {'tensakios-'+key for key in C['profiles']},{'tensakios-'+profile}|({'tensakios-gnome'} if profile=='m3e' else set()))
            if profile=='m3e':selected.add('gnome-shell')
            selected.add(details['exclusive'])
            if profile in ('hyprland','caelestia'):selected.add('hyprland')
            I['validate_selection'](selected,profile)
            with self.assertRaises(ValueError):
                I['validate_selection'](selected|{'plasma-desktop','gnome-shell'},profile)


class Simulation(unittest.TestCase):
    """Exercise ordering and failure paths in memory with disposable target files."""
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base=Path(work.name)
        self.efi=True
        self.disk=blank()
        self.calls=[]
        self.steps=[]
        self.signatures=''
        self.next_disk=None
        self.should_fail=False
        self.collision=False
        self.repo=self.base/'repo'
        self.trust=self.base/'trust'
        self.conf=self.base/'pacman.conf'
        self.repo.mkdir()
        self.trust.mkdir()
        (self.trust/'signer').write_text('A'*40)
        self.conf.write_text('test')
        (self.base/'version').touch()
        (self.base/'zone.tab').write_text('# fixture\nKZ\t+4315+07657\tAsia/Almaty\nRU\t+5545+03737\tEurope/Moscow\n')
        self.temp=SimpleNamespace(
            mkdtemp=self.mktempdir,
            TemporaryDirectory=lambda dir:tempfile.TemporaryDirectory(dir=self.base))
        fakeos=SimpleNamespace(getuid=lambda:0,geteuid=lambda:0,
                               path=SimpleNamespace(ismount=lambda x:True))
        # Even if a future code path bypasses command(), never run a subprocess.
        self.start_patch=patch.dict(I,command=self.command,inventory=lambda:[self.disk],
                                    ensure_layout=lambda *a,**k:None,sp=SimpleNamespace(),P=self.path,os=fakeos,tempfile=self.temp,
                                    TRUST=self.trust,REPO=self.repo,CONF=str(self.conf),step=self.steps.append)
        self.start_patch.start()
        self.addCleanup(self.start_patch.stop)

    def mktempdir(self,dir,prefix):
        path=Path(tempfile.mkdtemp(dir=self.base,prefix=prefix))
        if prefix=='tensaki-esp-' and self.collision:(path/'EFI/tensakios').mkdir(parents=True)
        if prefix=='tensaki-':self.dest=path
        return str(path)

    def path(self,path):
        if path=='/usr/share/zoneinfo/zone.tab':return self.base/'zone.tab'
        if path=='/run/archiso/bootmnt/tensakios/version':return self.base/'version'
        if path=='/sys/firmware/efi':return self.base if self.efi else self.base/'missing'
        self.assertTrue(Path(path).is_relative_to(self.base))
        return Path(path)

    def command(self,*args,data=None,total=None):
        self.calls.append(args)
        if args[0]=='findmnt':return 'overlay'
        if args[0]=='wipefs':return self.signatures
        if args[0]=='pacman':
            self.assertIn('--dbpath',args)
            if self.should_fail:raise RuntimeError('offline')
            if '-Sp' in args:
                if self.next_disk:self.disk=self.next_disk
                return self.resolved
        if args[0]=='pacstrap':
            self.assertEqual(total,len(set(self.resolved.splitlines())))
            self.assertEqual(args[1],'-K')
            (self.dest/'etc').mkdir()
            (self.dest/'etc/passwd').write_text('root:x:0:0::/root:/bin/bash\n')
        if args[0]=='arch-chroot' and args[2:]==('pacman','-Qq'):return self.resolved
        return ''

    def apply(self,profile='gnome'):
        choices=I['layouts']([self.disk],self.efi)
        target=next(iter(choices))
        req=request(profiles=profile,fs='btrfs',target=target,confirm=target,
                    password='discard-after-unit-test',erase=True)
        req['plan']=I['plan'](req,choices,self.efi).strip()
        names=I['packages'](req)+[C['profiles'][profile]['exclusive']]
        if profile in ('hyprland','caelestia'):names.append('hyprland')
        self.resolved='\n'.join(names)
        I['install'](req)

    def destructive(self):
        return [c for c in self.calls if c[0]=='sfdisk' or c[0].startswith('mkfs')]

    def test_offline_stops_before_partitioning(self):
        self.should_fail=True
        with self.assertRaises(RuntimeError):self.apply()
        self.assertFalse(self.destructive())

    def test_pacstrap_uses_media_and_target_uses_verified_channel(self):
        (self.trust/'github').write_text('owner/repository')
        (self.trust/'channel').write_text('testing')
        settings='[tensakios]\nSigLevel = Required DatabaseRequired TrustedOnly\nServer = '
        self.conf.write_text(settings+'file:///var/lib/tensakios/repo/testing/$arch\n')
        online=settings+'https://raw.githubusercontent.com/owner/repository/pacman-testing/$arch\n'
        (self.trust/'installed.conf').write_text(online)
        self.apply()
        self.assertEqual((self.dest/'etc/pacman.conf').read_text(),online)
        self.assertTrue(any(c[:4]==('pacstrap','-K','-C',str(self.conf)) for c in self.calls))

    def test_local_key_cannot_enable_remote_channel(self):
        (self.trust/'github').write_text('owner/repository')
        (self.trust/'installed.conf').write_text('unexpected')
        (self.trust/'local-only').touch()
        with self.assertRaisesRegex(ValueError,'production update source'):self.apply()
        self.assertFalse(self.destructive())

    def test_disk_replaced_during_resolution(self):
        self.next_disk=dict(copy.deepcopy(self.disk),serial='B')
        with self.assertRaisesRegex(ValueError,'changed'):self.apply()
        self.assertFalse(self.destructive())

    def test_signatures_are_preserved(self):
        self.signatures='existing-data'
        with self.assertRaisesRegex(ValueError,'signatures'):self.apply()
        self.assertFalse(self.destructive())

    def test_collision_stops_before_root_format(self):
        self.disk=shared_disk()
        self.collision=True
        with self.assertRaisesRegex(ValueError,'already exists'):self.apply()
        self.assertFalse(self.destructive())
        self.assertEqual([c[0] for c in self.calls],['findmnt','mount','umount'])

    def test_manual_does_not_format_esp(self):
        self.disk=shared_disk()
        self.apply('plasma')
        self.assertEqual(self.destructive(),[('mkfs.btrfs','-f','/dev/nvme0n1p3')])
        self.assertTrue(any('--target=x86_64-efi' in c for c in self.calls))
        self.assertTrue(any('sddm' in c for c in self.calls))

    def test_auto_legacy(self):
        self.efi=False
        self.apply('hyprland')
        self.assertEqual([c[0] for c in self.destructive()],['sfdisk','mkfs.btrfs'])
        self.assertTrue(any('--target=i386-pc' in c for c in self.calls))
        self.assertTrue((self.dest/'etc/systemd/system/greetd.service.d/tensakios.conf').exists())

    def test_auto_uefi(self):
        self.apply('caelestia')
        self.assertEqual([c[0] for c in self.destructive()],['sfdisk','mkfs.fat','mkfs.btrfs'])
        self.assertEqual(self.steps,sorted(self.steps))
        self.assertEqual(self.steps[-1],1)
        self.assertNotIn('discard-after-unit-test',str(self.calls))
        prefs=json.loads((self.dest/'etc/tensakios/defaults.json').read_text())
        self.assertEqual(prefs['profiles'],'caelestia')
        self.assertNotIn('password',prefs)


if __name__=='__main__':unittest.main()
