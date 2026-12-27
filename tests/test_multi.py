"""Calamares multi-selection. Fixture devices and command stubs only."""
import itertools, json, stat, tempfile, unittest
from pathlib import Path
import test_installer as fixture
from test_installer import I, C, blank, request


def subsets(options):
    for n in range(1,len(options)+1):
        for combo in itertools.combinations(options,n):
            yield list(combo)


def resolved(req):
    actual=set(I['packages'](req))
    for p in req['desktops']:
        actual.update([C['profiles'][p]['exclusive'],C['profiles'][p]['service']])
        if p in ('hyprland','caelestia'):actual.add('hyprland')
    if 'm3e' in req['desktops']:actual.add('gnome-shell')
    return actual


class Multi(unittest.TestCase):
    def test_all_kernel_subsets_with_headers(self):
        self.assertEqual(C['kernel'],['linux','linux-lts','linux-zen'])
        for kernels in subsets(C['kernel']):
            for nvidia in (True,False):
                req=request(kernel=kernels,nvidia=nvidia,desktops=['gnome'])
                actual=resolved(req)
                self.assertEqual(set(kernels),actual.intersection(C['kernel']))
                self.assertEqual({k+'-headers' for k in kernels if nvidia},{k for k in actual if k.endswith('-headers')})
                I['validate_packages'](actual,req)
                with self.assertRaises(ValueError):
                    I['validate_packages'](actual-{kernels[0]},req)
        self.assertEqual(I['kernels_for'](request(kernel='both')),['linux','linux-lts'])

    def test_all_desktop_subsets_and_defaults(self):
        for desktops in subsets(C['profiles']):
            for primary in desktops:
                req=request(desktops=desktops,profiles=primary)
                expected=set(desktops)
                if 'm3e' in expected:expected.add('gnome')
                actual=resolved(req)
                self.assertEqual({'tensakios-'+k for k in desktops}|({'tensakios-gnome'} if 'm3e' in desktops else set()),actual&{'tensakios-'+k for k in C['profiles']})
                I['validate_packages'](actual,req)
                login=I['login_for'](req)
                if len(desktops)==1:self.assertEqual(login,C['profiles'][primary]['service'])
                elif 'gnome' not in expected:self.assertEqual(login,'sddm')
                elif 'plasma' not in expected:self.assertEqual(login,'gdm')
                else:self.assertEqual(login,'sddm' if primary=='plasma' else 'gdm')
                with self.assertRaises(ValueError):
                    I['validate_packages'](actual-{'tensakios-'+primary},req)

    def test_invalid_values(self):
        for changes in (dict(kernel=[]),dict(kernel=['both']),dict(kernel=['linux','linux']),
                    dict(kernel=['linux',{}]),dict(kernel=['--ignore']),dict(desktops=[]),
                    dict(desktops='gnome'),dict(desktops=['gnome','x']),dict(desktops=['plasma']),
                    dict(desktops=['gnome','gnome']),dict(desktops=['gnome'],login='sddm'),
                    dict(profiles='hyprland',desktops=['hyprland','caelestia'],login='gdm'),
                    dict(desktops=['plasma','gnome'],login='greetd'),dict(login=['gdm'])):
            with self.subTest(changes), self.assertRaises(ValueError):I['packages'](request(**changes))

    def test_consent_covers_session_login_and_all_kernels(self):
        choices=I['layouts']([blank()],True)
        req=request(desktops=['plasma','gnome'],login='gdm',kernel=['linux','linux-zen'])
        plan=I['plan'](req,choices,True)
        for item in ['GNOME (Pure) + KDE Plasma','GDM → GNOME','linux + linux-zen']:self.assertIn(item,plan)
        for change in [dict(profiles='plasma'),dict(desktops=['gnome']),dict(login='sddm'),dict(kernel=['linux'])]:
            self.assertNotEqual(plan,I['plan'](dict(req,**change),choices,True))

    def test_cross_login_defaults_and_autologin(self):
        with tempfile.TemporaryDirectory() as tmp:
            for primary,manager,auto in itertools.product(C['profiles'],['gdm','sddm'],[True,False]):
                target=Path(tmp)/(primary+'-'+manager+'-'+str(auto))
                req=request(desktops=list(C['profiles']),profiles=primary,login=manager,autologin=auto)
                I['configure_login'](target,req)
                session=I['session_id'](primary)
                if manager=='gdm':
                    state=target/'var/lib/AccountsService/users/tester'
                    self.assertIn('Session='+session+'\nSessionType=wayland',state.read_text())
                    conf=target/'etc/gdm/custom.conf'
                    self.assertFalse((target/'etc/sddm.conf.d').exists())
                else:
                    state=target/'var/lib/sddm/state.conf'
                    self.assertIn('Session=/usr/share/wayland-sessions/'+session+'.desktop',state.read_text())
                    conf=target/'etc/sddm.conf.d/50-tensakios.conf'
                    if auto:self.assertIn('Session='+session+'.desktop',conf.read_text())
                    self.assertFalse((target/'etc/gdm').exists())
                self.assertEqual(stat.S_IMODE(state.stat().st_mode),0o600)
                self.assertEqual(conf.is_file(),auto)
                self.assertFalse((target/'etc/pam.d').exists())

    def test_complete_install_trace(self):
        for login in ['gdm','sddm']:
            case=fixture.Simulation()
            self.addCleanup(case.doCleanups)
            case.setUp()
            req=request(desktops=list(C['profiles']),profiles='caelestia',login=login,
                        kernel=C['kernel'],confirm='/dev/vda',erase=True,password='fixture-only')
            req['plan']=I['plan'](req,I['layouts']([case.disk],True),True)
            case.resolved='\n'.join(resolved(req))
            I['install'](req)
            self.assertEqual(case.steps[-1],1)
            enabled=[v for a in case.calls if 'enable' in a for v in a if v in ('sddm','gdm','greetd')]
            self.assertEqual(enabled,[login])
            self.assertEqual(json.loads((case.dest/'etc/tensakios/sessions.json').read_text())['primary'],'caelestia')
            checked={a[-1] for a in case.calls if 'test' in a}
            for name in ('tensakios-hyprland','tensakios-caelestia','gnome','plasma'):
                self.assertIn('/usr/share/wayland-sessions/'+name+'.desktop',checked)
            for kernel in C['kernel']:
                self.assertIn('/boot/initramfs-'+kernel+'.img',checked)
                self.assertIn('/boot/vmlinuz-'+kernel,checked)
            case.doCleanups()
