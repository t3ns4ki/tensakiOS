"""Global preferences are saved once. Only project the active desktop's settings."""
from colorsys import rgb_to_hls,hls_to_rgb

MODES=('lightweight','balanced','expressive')
EDITIONS=('gnome','m3e','plasma','hyprland','caelestia')
SEEDS=('#7554bf','#217580','#bd4365')

def effects(data,edition):
    if edition not in EDITIONS:raise ValueError('Unsupported session')
    idx=MODES.index(data['performance'])
    motion=bool(idx and data['motion'])
    result=dict(motion=motion, power=('power-saver','balanced','performance')[idx],
                duration=(0,220,420)[idx] if motion else 0)
    if edition in ('gnome','m3e'):
        result.update(animations=motion,animation_factor=(1.,.85,1.)[idx] if motion else 1.)
        if edition=='m3e':
            result.update(spring=(0,180,355)[idx] if motion else 0,
                          translucent=idx>0,blur=idx==2)
    elif edition=='plasma':
        result.update(animation_factor=('0','0.75','1.1')[idx] if motion else '0',
                      blur=idx>0,contrast=idx==2,translucency=idx==2)
    else:
        result.update(shadow=idx==2,blur=idx>0,passes=(1,1,2)[idx])
        if edition=='caelestia':
            result.update(scale=(0.,.84,1.)[idx] if motion else 0.,
                          bars=(18,36,60)[idx],media=(1250,750,500)[idx],
                          resource=(3500,2000,1000)[idx],transparent=idx==2)
    return result

def hexrgb(channels):
    return '#'+''.join(f'{round(c*255):02x}' for c in channels)

def tone(color,light):
    h,l,s=rgb_to_hls(*(int(color[i:i+2],16)/255 for i in (1,3,5)))
    return hexrgb(hls_to_rgb(h,.32 if light else .81,s))

def from_pixels(pixels):
    # Use the most populous chromatic hue bin. Neutral wallpapers keep a subtle iris palette.
    bins={}
    for r,g,b in pixels:
        h,l,s=rgb_to_hls(r/255,g/255,b/255)
        if not .12<l<.88 or s<.14:continue
        k=round(h*24)%24
        bins[k]=bins.get(k,0)+s
    if not bins:return SEEDS
    h=max(bins,key=bins.get)/24
    return tuple(hexrgb(hls_to_rgb((h+d)%1,l,s)) for d,l,s in ((0,.48,.57),(.105,.38,.38),(-.19,.47,.6)))

def wallpaper_palette(path):
    import gi
    gi.require_version('GdkPixbuf','2.0')
    from gi.repository import GdkPixbuf,GLib
    try:
        img=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path),48,48,True)
    except GLib.Error:return SEEDS
    buf=img.get_pixels()
    def pixels():
        for y in range(img.get_height()):
            for x in range(img.get_width()):
                i=y*img.get_rowstride()+x*img.get_n_channels()
                if not img.get_has_alpha() or buf[i+3]>=128:yield buf[i:i+3]
    return from_pixels(pixels())

def palette(data,path):
    if data['dynamic']:return wallpaper_palette(path)
    return tuple(data['m3e_'+k] for k in ('primary','secondary','accent'))
