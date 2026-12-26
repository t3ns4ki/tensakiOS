# SPDX-License-Identifier: GPL-3.0-or-later
"""Managed settings for the two Hyprland sessions. No shell commands from input."""
import fcntl
import json
import os
import subprocess as sp
import time

WINDOWS={'gap':4,'margin':8,'border':2,'corners':16,'blur':True,'focus':True,
         'speed':0,'tap':True,'natural':False}
LIMITS={'gap':(0,24),'margin':(0,40),'border':(0,6),'corners':(0,36),'speed':(-100,100)}
# Real options in Caelestia Shell 2.6.0. Missing preferences use upstream defaults.
SHELL={
    'sidebar':('sidebar','showOnHover',False),
    'dashboard':('dashboard','showOnHover',True),
    'clock':('services','clockFormat','TwentyFourHour'),
    'weather':('services','weatherUnits','Celsius'),
    'sensors':('services','sensorUnits','Celsius'),
}
UNITS=('Celsius','Fahrenheit','Kelvin','Auto')
CHOICES={'clock':('TwentyFourHour','TwelveHour','Auto'),'weather':UNITS,'sensors':UNITS}

def validate(key,value):
    if key in LIMITS:
        lo,hi=LIMITS[key]
        if type(value) is int and lo<=value<=hi:return value
    elif key in CHOICES:
        if value in CHOICES[key]:return value
    elif (key in WINDOWS or key in SHELL) and type(value) is bool:return value
    raise ValueError('Invalid desktop setting · '+key)

def read_object(path):
    if not path.exists():return {}
    if path.is_symlink() or not path.is_file() or path.stat().st_size>2**20:
        raise ValueError(str(path))
    obj=json.loads(path.read_text())
    if not isinstance(obj,dict):raise ValueError(str(path))
    return obj

def defaults(edition):
    result=dict(WINDOWS)
    if edition=='caelestia':result.update({k:v[2] for k,v in SHELL.items()})
    return result

def read(session,edition):
    raw=read_object(session.STATE/'desktop.json')
    result={k:validate(k,raw.get(k,default)) for k,default in WINDOWS.items()}
    if edition=='caelestia':
        shell=read_object(session.CONFIG/'caelestia/shell.json')
        for k,(section,name,default) in SHELL.items():
            fields=shell.get(section,{})
            if not isinstance(fields,dict):raise ValueError('shell.json · '+section)
            result[k]=validate(k,fields.get(name,default))
    return result

def lua(state):
    # All values are bounded integers or booleans. No arbitrary Lua or commands.
    try:raw=read_object(state/'desktop.json')
    except (OSError,ValueError):raw={}
    fields=[]
    for key,default in WINDOWS.items():
        try:value=validate(key,raw.get(key,default))
        except ValueError:value=default
        fields.append(key+'='+str(value).lower())
    return ','.join(fields)

def reload_hypr():
    for cmd in ('reload','configerrors'):
        if cmd=='configerrors':time.sleep(.22)
        res=sp.run(['hyprctl',cmd],text=True,capture_output=True,timeout=6)
        text=(res.stdout+'\n'+res.stderr).strip()
        if res.returncode or (cmd=='configerrors' and text and text.lower()!='ok'):
            raise RuntimeError('Hyprland · '+(text[:600] or cmd))

def apply(session,old,new,opened,wanted,reload=reload_hypr):
    edition=old['profiles']
    if edition not in ('caelestia','hyprland') or new['profiles']!=edition:raise ValueError('Desktop')
    session.validate(new)
    if set(wanted)!=set(defaults(edition)):raise ValueError('Invalid desktop options')
    for k,v in wanted.items():validate(k,v)
    main=session.CONFIG/'hypr/hyprland.lua'
    if not main.is_file() or not main.samefile(session.SHARE/'hyprland.lua'):
        raise ValueError('custom')
    session.STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (session.STATE/'desktop.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        current=read(session,edition)
        edits={k:v for k,v in wanted.items() if v!=opened[k]}
        if session.settings()!=old or any(current[k]!=opened[k] and current[k]!=v for k,v in edits.items()):
            raise ValueError('conflict')
        state=session.STATE
        prefs=state/'desktop.json'
        shell=session.CONFIG/'caelestia/shell.json'
        paths=[prefs,state/'settings.json',state/'hypr.lua']
        if edition=='caelestia':paths.append(shell)
        if any(p.is_symlink() for p in paths):raise ValueError('custom')
        previous={p:p.read_text() if p.exists() else None for p in paths}
        cfg=read_object(prefs)
        cfg.update({k:v for k,v in edits.items() if k in WINDOWS})
        written={}
        def write(p,text):
            if text!=previous[p]:
                session.save(p,text)
                written[p]=text
        try:
            write(prefs,json.dumps(cfg,indent=2)+'\n')
            write(state/'settings.json',json.dumps(new,indent=2)+'\n')
            session.hypr_prepare(new,edits=edits,write=write)
            reload()
        except Exception:
            # Restore only files still containing this transaction's own output.
            for p,value in reversed(written.items()):
                if p.is_symlink() or not p.is_file() or p.read_text()!=value:continue
                if previous[p] is None:p.unlink()
                else:session.save(p,previous[p])
            if written:
                try:reload()
                except (OSError,RuntimeError,sp.TimeoutExpired):pass
            raise
    if any(old[k]!=new[k] for k in ('theme','wallpaper','accent','performance','motion')):
        session.adapters(new,prepared=True)
    elif old['lowercase']!=new['lowercase']:
        session.icons(new,new['theme'])
