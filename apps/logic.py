# SPDX-License-Identifier: GPL-3.0-or-later
import json,platform,re,subprocess as sp,os,shutil,time,datetime
from pathlib import Path
from session import STATE,settings,save,validate,store
MANAGER='/usr/lib/tensakios/manage'
def packages(backend,op,term=''):
    if backend=='pacman':
        if op=='list':return ['pacman','-Q']
        if op=='search':return ['pacman','-Ss','--',re.escape(term)]
        if op=='info':return ['pacman','-Si','--',term]
        if op in ('install','remove') and re.fullmatch('[a-z0-9_@][a-z0-9+_.@-]{0,127}',term):
            return ['pkexec',MANAGER,op,term]
    elif backend=='Flatpak':
        if op=='list':return ['flatpak','--user','list','--app']
        if op=='search':return ['flatpak','--user','search','--',term]
        if re.fullmatch(r'[A-Za-z0-9_]+(?:\.[A-Za-z0-9_-]+){2,}',term):
            if op=='info':return ['flatpak','--user','remote-info','flathub',term]
            if op=='install':return ['flatpak','--user','install','-y','flathub',term]
            if op=='remove':return ['flatpak','--user','uninstall','-y',term]
    raise ValueError('Enter an exact package name or Flatpak ID.')
def capture(*args):
    try:return sp.run(args,capture_output=True,text=True,timeout=6).stdout.strip()
    except (OSError,sp.TimeoutExpired):return ''
def about():
    distro=platform.freedesktop_os_release()
    channel=Path('/usr/share/tensakios/trust/channel')
    cpu=next((l.split(':',1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'—')
    gpu=[l.split(': ',1)[-1] for l in capture('lspci').splitlines() if any(g in l for g in (' VGA ',' 3D ',' Display controller'))]
    ram=int(Path('/proc/meminfo').read_text().split()[1])/1024**2
    return [('OS',distro.get('PRETTY_NAME','—')),('Channel',channel.read_text().strip() if channel.exists() else '—'),
            ('CPU',cpu),('GPU','\n'.join(gpu) or '—'),('RAM',f'{ram:.2f} GiB'),('Kernel',platform.release()),
            ('Desktop',os.environ.get('XDG_CURRENT_DESKTOP','—')),('Uptime',str(datetime.timedelta(seconds=int(float(Path('/proc/uptime').read_text().split()[0])))))]
def history():
    log=Path('/var/log/pacman.log')
    if not log.exists():return '—'
    with log.open('rb') as fp:
        fp.seek(max(0,log.stat().st_size-262144))
        return '\n'.join(s for s in fp.read().decode(errors='replace').splitlines() if '[ALPM] upgraded ' in s)[-18000:] or '—'
def backup():
    path=STATE/'backups'/('settings-'+str(time.time_ns())+'.json')
    save(path,json.dumps(settings(),indent=2))
    return str(path)
def restore():
    path=next(iter(sorted((STATE/'backups').glob('settings-*.json'),reverse=True)),None)
    if not path or path.is_symlink() or path.stat().st_size>8192:raise ValueError('No usable backup')
    data=validate(json.loads(path.read_text()))
    backup()
    store(data)
    return str(path)
def check():
    usage=shutil.disk_usage('/')
    return '\n'.join([f'/   {usage.free/2**30:.1f} GiB free',capture('systemctl','--failed','--no-pager'),capture('nmcli','general','status'),capture('wpctl','status')])
