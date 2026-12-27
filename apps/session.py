# SPDX-License-Identifier: GPL-3.0-or-later
import os,sys,subprocess as sp,shutil,json,locale,tempfile,re
from pathlib import Path
import tensaki_icons
import desktop,profiles,looks
APPLICATIONS=Path('/usr/share/applications')
HOME=Path.home()
CONFIG=Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config'))
STATE=CONFIG/'tensakios'
SESSIONS=Path('/etc/tensakios/sessions.json')
DATA=Path(os.environ.get('XDG_DATA_HOME',HOME/'.local/share'))
SHARE=Path('/usr/share/tensakios')
WALL=Path('/usr/share/backgrounds/tensakios')
DEFAULTS={'look':'system','iconset':'system','dynamic':True,'intellihide':True,'m3e_primary':profiles.SEEDS[0],'m3e_secondary':profiles.SEEDS[1],'m3e_accent':profiles.SEEDS[2],'management':'floating','secondary':'sage','dock':'52','theme':'dark','profiles':'hyprland','performance':'balanced','motion':True,'lowercase':False,'keymap':'us','accent':'lilac','wallpaper':'main-fhd'}
OPTIONS={'look':['system',*looks.LOOKS],'iconset':['system',*looks.LOOKS],'management':['floating','tiling'],'secondary':['mono','blue','sage','lilac'],'dock':['40','46','52','58','64'],'theme':['dark','light'],'profiles':list(profiles.EDITIONS),'performance':list(profiles.MODES),'accent':['mono','blue','sage','lilac'],'keymap':['us','ru','kz','de','gb','fr','es','tr','ua'],'wallpaper':[k+'-fhd' for k in looks.LOOKS]+[v+'-'+r for v in ('main','light','symbol','black') for r in ('hd','fhd','qhd','4k','ultrawide')]}
def validate(data):
    if not isinstance(data,dict): raise ValueError('Invalid settings')
    for k,v in data.items():
        if k in ('m3e_primary','m3e_secondary','m3e_accent') and isinstance(v,str) and re.fullmatch('#[0-9a-fA-F]{6}',v):continue
        if k not in DEFAULTS or k.startswith('m3e_') or (k in OPTIONS and v not in OPTIONS[k]) or (k not in OPTIONS and type(v)!=bool):raise ValueError('Invalid setting '+k)
    return data
def settings():
    out=dict(DEFAULTS)
    for f in [Path('/etc/tensakios/defaults.json'),STATE/'settings.json']:
        if f.is_file():out.update(validate(json.loads(f.read_text())))
    # An earlier desktop may have saved its name with the user's preferences.
    # The running session always wins, without changing the login manager's default.
    if SESSIONS.is_file() or 'm3e'==out['profiles'] or os.environ.get('TENSAKIOS_HYPR_PROFILE') or 'tensakim3e' in os.environ.get('XDG_CURRENT_DESKTOP','').lower():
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
    fx=profiles.effects(data,edition)
    text=text[:-1].rstrip(',')+',shadow=%s,passes=%d}'%(str(fx['shadow']).lower(),fx['passes'])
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
        opts['services']['visualiserBars']=fx['bars']
        opts.setdefault('dashboard',{}).update(mediaUpdateInterval=fx['media'],resourceUpdateInterval=fx['resource'])
        appearance=opts.setdefault('appearance',{})
        appearance.setdefault('anim',{}).setdefault('durations',{})['scale']=fx['scale']
        appearance.setdefault('transparency',{})['enabled']=fx['transparent']
        if not shell.exists() or before!=json.dumps(opts,sort_keys=True):
            write(shell,json.dumps(opts,indent=2,ensure_ascii=False)+'\n')
def m3e_palette(data,file):
    # Only ever called from the custom session. Does not replace the Pure desktop's theme.
    from gi.repository import Gio
    schema=Gio.SettingsSchemaSource.get_default().lookup('org.tensakios.m3e',True)
    if not schema:raise RuntimeError('Missing tensaki M3E Shell settings schema')
    cfg=Gio.Settings.new_full(schema,None,None)
    fx=profiles.effects(data,'m3e')
    cfg.delay()
    for k,color in zip(('primary','secondary','accent'),profiles.palette(data,file)):
        cfg.set_string(k,color)
    cfg.set_boolean('automatic',data['dynamic'])
    cfg.set_boolean('intellihide',data['intellihide'])
    cfg.set_boolean('motion',fx['motion'])
    cfg.set_string('performance',data['performance'])
    cfg.set_int('dock-size',int(data['dock']))
    cfg.set_int('spring',fx['spring'])
    cfg.set_boolean('blur',fx['blur'])
    cfg.set_boolean('translucent',fx['translucent'])
    cfg.apply()
    Gio.Settings.sync()

def current_wallpaper(data,fallback):
    from gi.repository import Gio
    key='picture-uri-dark' if data['theme']=='dark' else 'picture-uri'
    uri=Gio.Settings.new('org.gnome.desktop.background').get_string(key)
    return Path(Gio.File.new_for_uri(uri).get_path() or fallback) if uri.startswith('file://') else fallback

def m3e_assets(edition,theme,iconset='system'):
    # Save the original *user* settings, including unset keys. Restore after a crash too.
    from gi.repository import Gio
    saved=STATE/'original-icons.json'
    if edition!='m3e' and iconset=='system' and not saved.exists():return
    ui=Gio.Settings.new('org.gnome.desktop.interface')
    roles={'icon-theme':('Papirus','Papirus-Dark'),'cursor-theme':('breeze_cursors',)}
    if not saved.exists():
        save(saved,json.dumps({k:v.unpack() if (v:=ui.get_user_value(k)) else None for k in roles}))
    original=json.loads(saved.read_text())
    for key,values in roles.items():
        custom=key=='icon-theme' and iconset!='system'
        if edition=='m3e' or custom:
            preferred=looks.icon_name(iconset) if custom else values[-1 if theme=='dark' else 0]
            if (Path('/usr/share/icons')/preferred).is_dir():ui.set_string(key,preferred)
        elif ui.get_string(key) in values or ui.get_string(key) in [looks.icon_name(k) for k in looks.LOOKS]:
            if original[key] is None:ui.reset(key)
            else:ui.set_string(key,original[key])
    Gio.Settings.sync()
    if edition!='m3e' and iconset=='system':saved.unlink(missing_ok=True)

def sync_palette():
    from gi.repository import Gio
    data=settings()
    if edition_for(data)!='m3e':return
    theme='dark' if Gio.Settings.new('org.gnome.desktop.interface').get_string('color-scheme')=='prefer-dark' else 'light'
    if data['theme']!=theme:
        data['theme']=theme
        store(data)
        m3e_assets('m3e',theme,data['iconset'])
    m3e_palette(data,current_wallpaper(data,WALL/(data['wallpaper']+'.png')))

def gnome(data,file,motion,wallpaper=True):
    edition=edition_for(data)
    if edition not in ('gnome','m3e'):edition='gnome'
    fx=profiles.effects(data,edition)
    def gs(schema,key,value):run('gsettings','set','org.gnome.desktop.'+schema,key,value)
    run('gsettings','set','org.tensakios.windows','tiling',str(data.get('management')=='tiling').lower())
    gs('interface','color-scheme','prefer-'+data['theme'])
    gs('interface','enable-animations',str(motion).lower())
    gs('interface','accent-color',dict(mono='slate',blue='blue',sage='green',lilac='purple')[data['accent']])
    if wallpaper:
        for k in ('picture-uri','picture-uri-dark'):gs('background',k,file.as_uri())
    run('gsettings','set','org.tensakios.windows','animation-factor',str(fx['animation_factor']))
    if edition=='m3e':
        if not wallpaper:file=current_wallpaper(data,file)
        m3e_palette(data,file)
    if not initialized('gnome').exists():
        layouts=['us'] if data['keymap']=='us' else ['us',data['keymap']]
        gs('input-sources','sources',str([('xkb',k) for k in layouts]))
def plasma_launcher():
    # This runs through the current user's Plasma session. Never touch another user's layout.
    script=SHARE/'plasma-start.js'
    marker=STATE/'start-panel'
    if marker.exists() or not script.is_file():return
    try:
        reply=sp.run(['gdbus','call','--session','--dest','org.kde.plasmashell',
            '--object-path','/PlasmaShell','--method','org.kde.PlasmaShell.evaluateScript',
            'print('+script.read_text().rstrip().rstrip(';')+');'],capture_output=True,text=True,timeout=5)
        if reply.returncode==0 and 'installed' in reply.stdout:save(marker,'1')
    except (FileNotFoundError,sp.TimeoutExpired):pass

def plasma(data,file,motion,wallpaper=True):
    plasma_launcher()
    fx=profiles.effects(data,'plasma')
    for key,field in [('blurEnabled','blur'),('contrastEnabled','contrast'),('translucencyEnabled','translucency')]:
        run('kwriteconfig6','--file','kwinrc','--group','Plugins','--key',key,str(fx[field]).lower())
    run('kwriteconfig6','--file','kwinrc','--group','Plugins','--key','tensakitilesEnabled',str(data.get('management')=='tiling').lower())
    run('gdbus','call','--session','--dest','org.kde.KWin','--object-path','/KWin','--method','org.kde.KWin.reconfigure')
    run('plasma-apply-colorscheme','tensakios' if data['theme']=='dark' else 'BreezeLight')
    run('plasma-apply-desktoptheme','tensakios' if data['theme']=='dark' else 'default')
    if wallpaper:run('plasma-apply-wallpaperimage',str(file))
    previous=STATE/'plasma-icon-theme'
    if data['iconset']!='system' or previous.is_file():
        if not previous.exists():
            old=sp.run(['kreadconfig6','--file','kdeglobals','--group','Icons','--key','Theme','--default','breeze'],capture_output=True,text=True,timeout=5,check=True)
            save(previous,old.stdout.strip())
        theme=looks.icon_name(data['iconset']) if data['iconset']!='system' else previous.read_text()
        if not run('plasma-changeicons',theme):
            run('kwriteconfig6','--file','kdeglobals','--group','Icons','--key','Theme',theme)
        if data['iconset']=='system':previous.unlink(missing_ok=True)
    run('kwriteconfig6','--file','kdeglobals','--group','KDE','--key','AnimationDurationFactor',fx['animation_factor'] if motion else '0')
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
    if 'tensakim3e' in desktop.split(':') or ('gnome' in desktop and os.environ.get('XDG_SESSION_DESKTOP')=='tensakim3e'):return 'm3e'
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
def adapters(data,prepared=False,wallpaper=True):
    edition=edition_for(data)
    m3e_assets(edition,data['theme'],data['iconset'])
    icons(data,data['theme'])
    file=WALL/(data['wallpaper']+'.png')
    if edition=='labwc':return
    fx=profiles.effects(data,edition)
    if edition in ('gnome','m3e','plasma'):
        (plasma if edition=='plasma' else gnome)(data,file,fx['motion'],wallpaper)
    elif wallpaper:
        {'hyprland':pure,'caelestia':caelestia}[edition](data,file,fx['motion'],prepared)
    run('powerprofilesctl','set',fx['power'])
def start():
    data=settings()
    if '--prepare' in sys.argv:
        hypr_prepare(data)
        return
    marker=initialized(edition_for(data))
    # Always project performance into the current desktop, even after another session changed it.
    first=not marker.exists()
    adapters(data,prepared=True,wallpaper=first or edition_for(data)=='hyprland')
    if first:save(marker,'1')
    if edition_for(data) in ('hyprland','caelestia'):
        sp.Popen(['tensaki-session','--icons'])
    if not (STATE/'welcomed').exists() and shutil.which('tensaki-welcome'):
        sp.Popen(['tensaki-tour' if shutil.which('tensaki-tour') and not Path('/run/archiso').exists() else 'tensaki-welcome'])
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
    elif '--cycle-mode' in sys.argv:
        data=settings()
        if edition_for(data)=='m3e':
            modes=profiles.MODES
            data['performance']=modes[(modes.index(data['performance'])+1)%len(modes)]
            store(data)
            adapters(data,wallpaper=False)
    elif '--palette' in sys.argv:sync_palette()
    elif '--power' in sys.argv:power()
    else:start()
