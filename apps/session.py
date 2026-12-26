# SPDX-License-Identifier: GPL-3.0-or-later
import os,sys,subprocess as sp,shutil,json,locale,tempfile,re
from pathlib import Path
import tensaki_icons
import desktop
APPLICATIONS=Path('/usr/share/applications')
HOME=Path.home()
CONFIG=Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config'))
STATE=CONFIG/'tensakios'
SESSIONS=Path('/etc/tensakios/sessions.json')
DATA=Path(os.environ.get('XDG_DATA_HOME',HOME/'.local/share'))
SHARE=Path('/usr/share/tensakios')
WALL=Path('/usr/share/backgrounds/tensakios')
DEFAULTS={'management':'floating','secondary':'mono','dock':'52','theme':'dark','profiles':'hyprland','performance':'balanced','motion':True,'lowercase':False,'keymap':'us','accent':'mono','wallpaper':'main-fhd'}
OPTIONS={'management':['floating','tiling'],'secondary':['mono','blue','sage','lilac'],'dock':['40','46','52','58','64'],'theme':['dark','light'],'profiles':['gnome','plasma','hyprland','caelestia'],'performance':['lightweight','balanced','expressive'],'accent':['mono','blue','sage','lilac'],'keymap':['us','ru','kz','de','gb','fr','es','tr','ua'],'wallpaper':[v+'-'+r for v in ('main','light','symbol','black') for r in ('hd','fhd','qhd','4k','ultrawide')]}
def validate(data):
    if not isinstance(data,dict): raise ValueError('Invalid settings')
    for k,v in data.items():
        if k not in DEFAULTS or (k in OPTIONS and v not in OPTIONS[k]) or (k not in OPTIONS and type(v)!=bool):raise ValueError('Invalid setting '+k)
    return data
def settings():
    out=dict(DEFAULTS)
    for f in [Path('/etc/tensakios/defaults.json'),STATE/'settings.json']:
        if f.is_file():out.update(validate(json.loads(f.read_text())))
    # An earlier desktop may have saved its name with the user's preferences.
    # The running session always wins, without changing the login manager's default.
    if SESSIONS.is_file() or os.environ.get('TENSAKIOS_HYPR_PROFILE'):
        current=edition_for(out)
        if current in OPTIONS['profiles']:out['profiles']=current
    return out
def initialized(edition):
    return STATE/('initialized-'+edition if SESSIONS.is_file() else 'initialized')
def save(path,text):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as file:
        file.write(text)
    os.replace(file.name,path)
def store(data):
    save(STATE/'settings.json',json.dumps(validate(data),indent=2)+'\n')
def run(*args):
    if shutil.which(args[0]):
        try:return sp.run(args,capture_output=True,timeout=12,check=False).returncode==0
        except sp.TimeoutExpired:return False
    return False
def caption(text,data):
    # Only use this for strings from the internal label catalogue.
    if not data['lowercase']:return text
    return re.sub(r'\b[A-Z][a-z]+\b|\b[А-ЯЁӘҚҢҮҰІӨҒҺ][а-яёәқңүұіөғһ]+\b',lambda m:m[0].lower(),text)
def hypr_prepare(data,edits=None,write=None):
    write=write or save
    validate(data)
    edition=data['profiles']
    keymap=data['keymap']
    text='return {management="%s",profile="%s", motion=%s, edition="%s", keymap="%s",%s}'%(data.get('management','floating'),data['performance'],str(data['motion']).lower(),edition,keymap,desktop.lua(STATE))
    write(STATE/'hypr.lua',text)
    if edition=='caelestia':
        shell=CONFIG/'caelestia/shell.json'
        # Keep pins and application-specific customizations across reboots.
        seed=json.loads((SHARE/'caelestia.json').read_text())
        try:opts=desktop.read_object(shell) if shell.exists() or shell.is_symlink() else seed
        except (ValueError,OSError):
            if edits is not None:raise
            return
        if any(not isinstance(opts.get(k,{}),dict) for k in ('services','dashboard','appearance','sidebar')):
            if edits is not None:raise ValueError('shell.json')
            return
        before=json.dumps(opts,sort_keys=True)
        for key in ('clockFormat','weatherUnits','sensorUnits'):
            opts.setdefault('services',{}).setdefault(key,seed['services'][key])
        for key,value in (edits or {}).items():
            if key in desktop.SHELL:
                section,field,_=desktop.SHELL[key]
                opts.setdefault(section,{})[field]=desktop.validate(key,value)
        profile=data['performance']
        scale,bars,media,resource={'lightweight':(.32,18,1250,3500),'balanced':(.84,36,750,2000),'expressive':(1.,60,500,1000)}[profile]
        opts['services']['visualiserBars']=bars
        opts.setdefault('dashboard',{}).update(mediaUpdateInterval=media,resourceUpdateInterval=resource)
        opts.setdefault('appearance',{}).setdefault('anim',{}).setdefault('durations',{})['scale']=scale if data['motion'] else 0.
        if not shell.exists() or before!=json.dumps(opts,sort_keys=True):
            write(shell,json.dumps(opts,indent=2,ensure_ascii=False)+'\n')
def gnome(data,file,motion):
    def gs(schema,key,value):run('gsettings','set','org.gnome.desktop.'+schema,key,value)
    run('gsettings','set','org.tensakios.windows','tiling',str(data.get('management')=='tiling').lower())
    gs('interface','color-scheme','prefer-'+data['theme'])
    gs('interface','enable-animations',str(motion).lower())
    gs('interface','accent-color',dict(mono='slate',blue='blue',sage='green',lilac='purple')[data['accent']])
    for k in ('picture-uri','picture-uri-dark'):gs('background',k,file.as_uri())
    if not initialized('gnome').exists():
        layouts=['us'] if data['keymap']=='us' else ['us',data['keymap']]
        gs('input-sources','sources',str([('xkb',k) for k in layouts]))
def plasma(data,file,motion):
    run('kwriteconfig6','--file','kwinrc','--group','Plugins','--key','tensakitilesEnabled',str(data.get('management')=='tiling').lower())
    run('gdbus','call','--session','--dest','org.kde.KWin','--object-path','/KWin','--method','org.kde.KWin.reconfigure')
    run('plasma-apply-colorscheme','tensakios' if data['theme']=='dark' else 'BreezeLight')
    run('plasma-apply-desktoptheme','tensakios' if data['theme']=='dark' else 'default')
    run('plasma-apply-wallpaperimage',str(file))
    run('kwriteconfig6','--file','kdeglobals','--group','KDE','--key','AnimationDurationFactor','1' if motion else '0')
    if not initialized('plasma').exists():
        run('kwriteconfig6','--file','kxkbrc','--group','Layout','--key','LayoutList',data['keymap'])
def pure(data,file,motion,prepared=False):
    run('gsettings','set','org.gnome.desktop.interface','color-scheme','prefer-'+data['theme'])
    if not prepared:
        hypr_prepare(data)
        run('hyprctl','reload')
    service='tensakios-background.service'
    run('systemctl','--user','stop',service)
    run('systemd-run','--user','--collect','--unit='+service,'--setenv=WAYLAND_DISPLAY='+os.environ.get('WAYLAND_DISPLAY','wayland-1'),'/usr/bin/swaybg','-i',str(file),'-c','#000000','-m','fit')
def caelestia(data,file,motion,prepared=False):
    if not prepared:
        hypr_prepare(data)
        run('hyprctl','reload')
    # A black wallpaper must not switch an explicitly selected light scheme to dark.
    if not run('caelestia','wallpaper','--no-smart','-f',str(file)):
        run('notify-send','tensakiOS','Caelestia · wallpaper unavailable')
    if not run('caelestia','scheme','set','-n','dynamic','-m',data['theme'],'-v','monochrome' if data['accent']=='mono' else 'tonalspot'):
        run('notify-send','tensakiOS','Caelestia · scheme unavailable')
    run('gsettings','set','org.gnome.desktop.interface','color-scheme','prefer-'+data['theme'])
def edition_for(data):
    desktop=os.environ.get('XDG_CURRENT_DESKTOP','').lower()
    if 'gnome' in desktop:return 'gnome'
    if 'kde' in desktop:return 'plasma'
    if 'labwc' in desktop:return 'labwc'
    profile=os.environ.get('TENSAKIOS_HYPR_PROFILE')
    if profile in ('hyprland','caelestia'):return profile
    return data['profiles']
def icons(data,mode):
    changed=tensaki_icons.refresh(APPLICATIONS,DATA/'applications',mode,data['lowercase'],save,lambda s:caption(s,data))
    marker=STATE/'icon-theme'
    if not marker.exists() or marker.read_text().strip()!=mode:save(marker,mode+'\n')
    if changed and edition_for(data)=='plasma':run('kbuildsycoca6')
def adapters(data,prepared=False):
    edition=edition_for(data)
    icons(data,data['theme'])
    file=WALL/(data['wallpaper']+'.png')
    motion=data['motion'] and data['performance']!='lightweight'
    if edition!='labwc':
        if edition in ('gnome','plasma'):{'gnome':gnome,'plasma':plasma}[edition](data,file,motion)
        else:{'hyprland':pure,'caelestia':caelestia}[edition](data,file,motion,prepared)
        run('powerprofilesctl','set',{'lightweight':'power-saver','balanced':'balanced','expressive':'performance'}[data['performance']])
def start():
    data=settings()
    if '--prepare' in sys.argv:
        hypr_prepare(data)
        return
    marker=initialized(edition_for(data))
    if not marker.exists() or data['profiles']=='hyprland':
        adapters(data)
        save(marker,'1')
    if edition_for(data) in ('hyprland','caelestia'):
        sp.Popen(['tensaki-session','--icons'])
    if not (STATE/'welcomed').exists() and shutil.which('tensaki-welcome'):
        sp.Popen(['tensaki-welcome'])
    if (STATE/'notify-iso').is_file() and Path('/usr/bin/tensaki-releases').is_file():
        sp.Popen(['/usr/bin/tensaki-releases','--notify'])
def power():
    data=settings()
    names=[caption(s,data) for s in ('Lock','Suspend','Restart','Power off','Log out')]
    reply=sp.run(['fuzzel','--dmenu','--prompt','tensakiOS   '],input='\n'.join(names),text=True,capture_output=True)
    if reply.returncode or reply.stdout.strip() not in names:return
    idx=names.index(reply.stdout.strip())
    if idx==0:run('hyprlock')
    elif idx==1:run('systemctl','suspend')
    else:
        answer=sp.run(['fuzzel','--dmenu','--prompt',names[idx]+'   '],input='Cancel\nConfirm',text=True,capture_output=True)
        if answer.returncode==0 and answer.stdout.strip()=='Confirm':
            if idx==4:run('hyprctl','dispatch','hl.dsp.exit()')
            else:run('systemctl','reboot' if idx==2 else 'poweroff')
if __name__=='__main__':
    if os.geteuid()==0:sys.exit('Use a desktop session.')
    if '--icons' in sys.argv:tensaki_icons.watch(sys.modules[__name__])
    elif '--power' in sys.argv:power()
    else:start()
