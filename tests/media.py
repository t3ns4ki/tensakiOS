#!/usr/bin/env python3
"""Check the delivered Archiso file, without mounting or booting it."""
import argparse, hashlib, pathlib, re, subprocess as sp

P=pathlib.Path
ap=argparse.ArgumentParser()
ap.add_argument('iso',type=P)
ap.add_argument('--signer',required=True,help='independently known local public signing fingerprint')
ap.add_argument('--github',help='expected OWNER/REPO on production media only')
args=ap.parse_args()
beta=args.iso.name=='tensakiOS-0.6-beta-x86_64.iso'
alpha5=beta or args.iso.name=='tensakiOS-0.1-alpha5-x86_64.iso'
alpha4=args.iso.name=='tensakiOS-0.1-alpha4-x86_64.iso'
alpha3=args.iso.name=='tensakiOS-0.1-alpha3-x86_64.iso'
upcoming=beta or alpha5 and args.iso.resolve().parent==P('out/alpha5-next').resolve()
assets=P('out/beta06') if beta else P('out/alpha5-next') if upcoming else P('out/alpha5') if alpha5 else P('out/alpha4') if alpha4 else P('out/alpha3') if alpha3 else P('out')
trust=assets/'trust'

def check(value,why):
    if not value: raise SystemExit(why)

def read(*argv):
    return sp.check_output(argv,stderr=sp.PIPE)

check(args.iso.is_file() and args.iso.stat().st_size>0,'expected a regular ISO')
check(((trust/'signer').read_text().strip()==args.signer and
       re.fullmatch('[0-9A-F]{40}',args.signer)),'wrong signer')
channel=(trust/'channel').read_text().strip()
check(channel in ('stable','testing'),'invalid channel')
repo=assets/'repository'/channel/'x86_64'
print(read('repository/verify',repo,args.signer,trust/'repo.asc').decode().strip(),flush=True)
if beta:
    def packaged(name,path):
        files=list(repo.glob(f'tensakios-{name}-*.pkg.tar.zst'))
        check(len(files)==1,'ambiguous or missing package: '+name)
        return read('bsdtar','-xOf',files[0],path)
    release=packaged('release','etc/os-release')
    check(release==P('packages/tensakios-release/os-release').read_bytes() and
          b'PRETTY_NAME="tensakiOS 0.6 Beta"' in release.splitlines(),'unexpected installed GNOME identity')
    check(b'depend = gnome-tour' in packaged('gnome','.PKGINFO').splitlines() and
          any(line.startswith(b'depend = tensakios-gnome>=') for line in packaged('m3e','.PKGINFO').splitlines()),
          'GNOME Tour missing from one of the desktops')
    check(b'/usr/lib/tensakios/tour.py' in packaged('settings','usr/bin/tensaki-tour'),'broken tour launcher')
    for module in ['tour','start','gallery','profiles','session','ui','releases']:
        check(packaged('settings','usr/lib/tensakios/'+module+'.py')==P('apps',module+'.py').read_bytes(),
              'stale application in settings package: '+module)
    print('Installed GNOME branding, GNOME Tour dependencies and desktop applications verified',flush=True)
boot=read('xorriso','-indev',args.iso,'-report_el_torito','plain').decode()
for firmware in ['BIOS','UEFI']:
    check(re.search('El Torito boot img .*?'+firmware+r'\s+y\s+',boot),firmware+' boot entry missing')
print('Both El Torito boot entries present')
records=read('xorriso','-indev',args.iso,'-find','/tensakios','-type','f','-exec','report_lba','--').decode()
files={}
for line in records.splitlines():
    if not line.startswith('File data lba:'):continue
    index,lba,blocks,size,name=(s.strip() for s in line.split(':',1)[1].split(',',4))
    name=name.strip("'")
    check(int(index)==0 and name not in files and int(size)<=int(blocks)*2048,'unsupported extent '+name)
    files[name]=(int(lba)*2048,int(size))
sfs='/tensakios/x86_64/airootfs.sfs'
offset,length=files[sfs]
for kernel in ('vmlinuz-linux','initramfs-linux.img'):
    check(files['/tensakios/boot/x86_64/'+kernel][1]>0,'empty boot file')
with args.iso.open('rb') as iso:
    def get(name):
        start,n=files[name]
        check(n<128*1024**2,'file too large to compare directly')
        iso.seek(start)
        data=iso.read(n)
        check(len(data)==n,'truncated ISO')
        return data
    check(get('/tensakios/pkglist.x86_64.txt')==(assets/'Live-pkglist.x86_64.txt').read_bytes(),'live package list differs')
    version=get('/tensakios/version').decode().strip()
    check(args.iso.name==f'tensakiOS-{version}-x86_64.iso','unexpected snapshot version')
    prefix='/tensakios/repo/'+channel+'/x86_64/'
    expected={prefix+file.name for file in repo.iterdir() if not file.is_symlink()}
    check({n for n in files if n.startswith('/tensakios/repo/')}==expected,'different repository contents')
    for name in sorted(expected,key=lambda key:files[key][0]):
        check(get(name)==(repo/P(name).name).read_bytes(),'signed package or database mismatch '+name)
    print('ISO files equal verified local repository, manifest and version',flush=True)
    expected=get('/tensakios/x86_64/airootfs.sha512').split()[0].decode()
    h=hashlib.sha512()
    iso.seek(offset)
    remaining=length
    while remaining:
        data=iso.read(min(2**20,remaining))
        check(data,'truncated SquashFS')
        remaining-=len(data)
        h.update(data)
    check(h.hexdigest()==expected,'SquashFS digest mismatch')
    print('SquashFS SHA512',h.hexdigest(),flush=True)

def squash(mode,*paths):
    return read('unsquashfs',mode,'-processors','1','-offset',str(offset),args.iso,*paths)
def content(path):
    return squash('-cat',path)
# The shipped Alpha 2 had the original installer. Verify its recorded digest, never
# accept this exception on any other filesystem or on an online channel.
alpha2=h.hexdigest()=='2f8f77c8c8014279de262187c07265959ca708eb4ed4b20a5a235312a19585cc79d5c342d54b41ed27a08e26f0a28cf62e208d6e3ce28320f93789997f37566d'
helper=content('usr/lib/tensakios/installer')
frozen_alpha5=alpha5 and not upcoming
if alpha2:
    check(not args.github and version=='0.1-alpha2' and
          hashlib.sha256(helper).hexdigest()=='457833642db8477d9734c194fb1ca351e3a93b5d42a51b1f34560e1413828db4',
          'unexpected archived installer')
else:
    expected='507c89216987080fa12343247ec532464700c08579968feabe0499d58c59b3f4' if frozen_alpha5 else hashlib.sha256(P('installer/installer').read_bytes()).hexdigest()
    check(hashlib.sha256(helper).hexdigest()==expected,'stale installer')
    check(content('usr/share/tensakios/trust/image').decode().strip()==version,'wrong ISO baseline')
    check(content('usr/local/lib/tensakios/releases.py' if alpha3 else 'usr/lib/tensakios/releases.py')==P('apps/releases.py').read_bytes(),'stale ISO client')
for inside,source in {
    'etc/os-release':'archiso/live-release',
    'etc/calamares/settings.conf':'installer/settings.conf',
    'etc/calamares/branding/tensakios/branding.desc':'installer/branding/tensakios/branding.desc',
    'etc/calamares/branding/tensakios/symbol.png':'branding/symbol-white-256.png',
    'etc/calamares/branding/tensakios/welcome.png':'branding/logo-white-1024.png' if alpha5 else 'branding/logo-black-1024.png',
    'usr/lib/tensakios/catalog.json':'installer/catalog.json',
    'etc/xdg/fastfetch/config.jsonc':'upstream/fastfetch/config.jsonc',
    'usr/share/fastfetch/logos/tensakios':'branding/ascii/normal.txt',
    'usr/share/tensakios/trust/repo.asc':trust/'repo.asc',
    'usr/share/tensakios/trust/signer':trust/'signer',
    'usr/share/tensakios/trust/channel':trust/'channel',
    'etc/xdg/labwc/autostart':'archiso/airootfs/etc/xdg/labwc/autostart'
}.items():
    if frozen_alpha5 and source=='installer/catalog.json':
        check(hashlib.sha256(content(inside)).hexdigest()=='54d740db46a10b7baf458ed9cd6d0eb53d6cfb3079b0b80d2260c0b401407c1a','unexpected archived catalog')
    else:check(content(inside)==P(source).read_bytes(),'stale file '+inside)
if alpha5:
    for name in ['etc/pam.d/login','etc/systemd/system/tensaki-live.service','usr/local/bin/tensaki-live-init']:
        check(content(name)==(P('archiso/airootfs')/name).read_bytes(),'unexpected '+name)
    pam=content('etc/pam.d/login')
    check(b'user = live tty =~ *tty1' in pam and pam.index(b'pam_env.so')<pam.index(b'session    include'),'Live session order')
    print('Live VT1 session registration precedes pam_systemd, Arch login checks kept')
if alpha3 or alpha4 or alpha5:
    if upcoming:
        for profile in ('hyprland','caelestia','plasma','gnome'):
            check(content('usr/share/tensakios/screens/'+profile+'.png')==P('installer/screens',profile+'.png').read_bytes(),'desktop screenshot '+profile)
        for path in ('apps/session.py','apps/desktop.py','apps/desktop_ui.py','apps/ui.py'):
            check(content('usr/lib/tensakios/'+P(path).name)==P(path).read_bytes(),'stale settings '+path)
        check(content('usr/lib/tensakios/tensaki_icons.py')==P('apps/tensaki_icons.py').read_bytes(),'stale icon listener')
        check(content('usr/lib/tensakios/motion.py')==P('apps/motion.py').read_bytes(),'stale GTK indicator')
        check(content('usr/share/tensakios/loading.json')==P('themes/loading.json').read_bytes(),'stale contours')
        check(content('etc/calamares/branding/tensakios/logo-black.png')==P('branding/logo-black-512.png').read_bytes(),'light preview wordmark missing')
        for name in ('Loading.js','LoadingMark.qml'):
            check(content('etc/calamares/branding/tensakios/'+name)==P('installer/branding/tensakios',name).read_bytes(),'stale Qt indicator')
        for mode in ('light','dark'):
            check(b'<path' in content('usr/share/icons/hicolor/scalable/apps/tensakios-'+mode+'.svg'),'missing '+mode+' icon')
    manifest=dict(line.split() for line in (assets/'Live-pkglist.x86_64.txt').read_text().splitlines())
    for pkg,exe in [('gnome-shell','gnome-shell'), ('gnome-session','gnome-session'),
                    ('gnome-control-center','gnome-control-center'),('gnome-console','kgx'),
                    ('nautilus','nautilus'),('fastfetch','fastfetch'),('labwc','labwc')]:
        check(pkg in manifest and content('usr/bin/'+exe).startswith(b'\x7fELF'),'missing binary '+exe)
    for path in ('etc/xdg/autostart/tensakios.desktop','usr/local/bin/tensaki-gnome-live',
                 'usr/share/glib-2.0/schemas/99_tensakios_live.gschema.override',
                 'usr/local/bin/tensaki-live-session','usr/local/bin/tensaki-live-tools',
                 'etc/profile.d/tensaki-live.sh',
                 'usr/share/applications/tensaki-fastfetch.desktop','usr/local/bin/tensaki-install'):
        if frozen_alpha5 and path.endswith('/tensaki-live-tools'):
            check(hashlib.sha256(content(path)).hexdigest()=='a5eb03cd08ed673bb37fbedc81515c149ff2bd49267ca73a445bb3e38b0f327f','old live tools')
        else:check(content(path)==(P('archiso/airootfs')/path).read_bytes(),'unexpected '+path)
    for path in ('tensaki.qml','stylesheet.qss'):
        expected=hashlib.sha256((P('installer/branding/tensakios')/path).read_bytes()).hexdigest()
        if alpha5 and not upcoming and path=='tensaki.qml':
            expected='d13f5313717480b64865415d3c33d2ecb908fd1e5f94fc4a6528483705ac1f04'
        check(hashlib.sha256(content('etc/calamares/branding/tensakios/'+path)).hexdigest()==expected,'stale appearance '+path)
    check(content('usr/share/backgrounds/tensakios/main-fhd.png').startswith(b'\x89PNG'),'wallpaper missing')
    check(content('usr/lib/calamares/modules/tensaki/libcalamares_viewmodule_tensaki.so').startswith(b'\x7fELF'),'missing plugin')
    check(b'org.gnome.shell' in content('usr/share/glib-2.0/schemas/gschemas.compiled'),'GNOME settings missing')
    login=content('etc/profile.d/tensaki-live.sh')
    shell=content('usr/local/bin/tensaki-live-session')
    check(b'TENSAKI_LIVE_STARTED' in login and b'case $-' in login and b'gnome-session --no-reexec' in shell,
          'GNOME login loop protection missing')
    mode,owner=squash('-lln','etc/profile.d/tensaki-live.sh').splitlines()[0].split()[:2]
    check(mode==b'drwxr-xr-x' and owner==b'0/0','incorrect owner of Live root')
    if alpha4 or alpha5:
        rev='5' if alpha5 else '4'
        pkg_version='0.6-1' if beta else '0.1-'+rev
        check(version==('0.6-beta' if beta else '0.1-alpha'+rev) and manifest['tensakios-release']==pkg_version,'invalid release')
        for name in ['wireless-regdb','iw','sof-firmware','usbutils','mutter','gnome-settings-daemon','mesa','wpa_supplicant','linux-firmware-mediatek']:
            check(name in manifest,'missing '+name)
        for name in ['usr/local/bin/tensaki-prepare','etc/systemd/system/tensaki-keyring.timer','etc/systemd/system/tensaki-keyring.service']:
            if frozen_alpha5 and name.endswith('/tensaki-prepare'):
                check(hashlib.sha256(content(name)).hexdigest()=='ad497d896bb08ad2dc71302d09eb739a31b9e0c4eb4f7298ff0cb46f03d4b58e','old key preparation')
            else:check(content(name)==(P('archiso/airootfs')/name).read_bytes(),'incorrect '+name)
        for name in ['Morph.js','show.qml']:
            check(content('etc/calamares/branding/tensakios/'+name)==(P('installer/branding/tensakios')/name).read_bytes(),'incorrect '+name)
        check(content('usr/lib/calamares/modules/tensaki/libcalamares_viewmodule_tensaki.so')==P('.build/beta06' if beta else '.build/a'+rev,'libcalamares_viewmodule_tensaki.so').read_bytes(),'stale module')
        check(content('etc/polkit-1/rules.d/50-tensaki-live.rules')==P('installer/live.rules').read_bytes(),'stale polkit')
        check(content('usr/share/polkit-1/actions/org.tensakios.install.policy')==P('installer/installer.policy').read_bytes(),'stale policy')
        check(b'confirmField' not in content('etc/calamares/branding/tensakios/tensaki.qml'),'manual confirmation field')
        check(pkg_version.encode() in content('var/lib/pacman/local/tensakios-release-'+pkg_version+'/desc'),'stale release record')
        print(version+' module, account policy, clock preparation and firmware match the build inputs')
    print('GNOME login guard, non-recursive start and root ownership verified')
    print('GNOME, labwc, Fastfetch, installer module, wallpaper and Live launchers present')
check(not any(s.startswith(b'live:') for s in content('etc/passwd').splitlines()),'unexpected pre-created Live account')
conf=content('etc/tensakios/installer.conf')
if upcoming:
    for item in ['usr/local/bin/tensaki-mirrors','etc/pacman.d/mirrorlist']:
        check(content(item)==P('archiso/airootfs',item).read_bytes(),'wrong mirror data')
    check(conf.count(b'Include = /etc/pacman.d/mirrorlist')==2,'missing Arch mirror fallback')
    print('Live tools and installer use the same Arch mirror list for core and extra')
check(b'SigLevel = Required DatabaseRequired TrustedOnly' in conf and
      b'Never' not in conf and b'TrustAll' not in conf,'unexpected pacman trust configuration')
allowed={'channel','signer','repo.asc'}
if not alpha2:allowed.add('image')
if (trust/'local-only').exists():
    check(not args.github,'test key used for a public channel')
    allowed.add('local-only')
if args.github:
    allowed.update({'github','installed.conf'})
    check(content('usr/share/tensakios/trust/github').decode().strip()==args.github,'wrong repository')
    media=f'file:///var/lib/tensakios/repo/{channel}/$arch'.encode()
    web=f'https://raw.githubusercontent.com/{args.github}/pacman-{channel}/$arch'.encode()
    if beta:web+=f'\nServer = https://cdn.jsdelivr.net/gh/{args.github}@pacman-{channel}/$arch'.encode()
    check(conf.count(media)==1 and content('usr/share/tensakios/trust/installed.conf')==conf.replace(media,web),
          'wrong package source for installed system')
for line in squash('-lln','root','home','etc/pacman.d/gnupg','etc/ssh','usr/share/tensakios/trust').decode().splitlines():
    name=line.partition('squashfs-root/')[2]
    if not name or line.startswith('d'):continue
    check(not name.startswith(('root/','home/','etc/pacman.d/gnupg/')),'unexpected personal file '+name)
    check(not name.startswith('etc/ssh/ssh_host_'),'unexpected ssh host key')
    if name.startswith('usr/share/tensakios/trust/'):
        check(P(name).name in allowed,'unexpected trust material')
        allowed.remove(P(name).name)
check(not allowed,'missing trust files')
print('Release, branding, installer, Fastfetch, trust and Live startup files match')
print('No pre-created Live user, home files, host SSH keys or pacman keyring files found')
