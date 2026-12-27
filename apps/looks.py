# SPDX-License-Identifier: GPL-3.0-or-later
"""The chooser, desktop adapters and the build-time vector assets share these roles."""
from typing import NamedTuple

class Look(NamedTuple):
    name:str
    theme:str
    primary:str
    secondary:str
    accent:str
    background:str
    surface:str

LOOKS={
    'night':Look('macOS-like Dark','dark','#438af5','#9967ea','#ff7461','#14192c','#242c45'),
    'coast':Look('macOS-like Light','light','#1666c0','#099a97','#ef6756','#dde8f2','#f0f5fc'),
    'mocha':Look('Catppuccin Mocha','dark','#cba6f7','#94e2d5','#f38ba8','#1e1e2e','#313244'),
    'grove':Look('Juniper','dark','#4db497','#93c9a6','#ffb477','#122321','#213736'),
}
def icon_name(key):
    return 'tensaki-'+key

def apply(data,key):
    look=LOOKS[key]
    data.update(look=key,iconset=key,theme=look.theme,dynamic=False,
                wallpaper=key+'-fhd',m3e_primary=look.primary,
                m3e_secondary=look.secondary,m3e_accent=look.accent,
                accent={'night':'blue','coast':'blue','mocha':'lilac','grove':'sage'}[key],
                secondary='lilac' if key=='night' else 'sage')

def colors(data,tokens):
    result=tokens[data['theme']].copy()
    look=LOOKS.get(data.get('look'))
    if look and look.theme==data['theme']:result.update(bg=look.background,surface=look.surface)
    return result
