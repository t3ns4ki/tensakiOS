#!/usr/bin/python3 -I
"""User-owned Caelestia decorations. No daemon, network or shell commands."""
import json, os, sys, tempfile
from pathlib import Path
from PIL import Image, ImageOps, ImageSequence

SIZE=224
def picture(frame,zoom,x,y):
    im=ImageOps.exif_transpose(frame).convert('RGBA')
    w,h=im.size
    if zoom==1 and max(w,h)<=min(w,h)*1.18:
        return ImageOps.pad(im,(SIZE,SIZE),Image.Resampling.LANCZOS,color=(0,0,0,0))
    side=min(w,h)/zoom
    left=(w-side)*x
    top=(h-side)*y
    return im.resize((SIZE,SIZE),Image.Resampling.LANCZOS,box=(left,top,left+side,top+side))

def open_image(path):
    if Path(path).stat().st_size>32*1024**2:raise ValueError('Maximum file size is 32 MiB')
    im=Image.open(path,formats=('GIF','PNG','JPEG','WEBP'))
    if im.width*im.height>20000000:
        im.close()
        raise ValueError('Maximum image size is 20 MP')
    return im

def export(src,dest,zoom,x,y):
    with open_image(src) as im:
        frames=[]
        durations=[]
        loop=im.info.get('loop')
        for i,frame in enumerate(ImageSequence.Iterator(im)):
            if i>=240 or (i+1)*im.width*im.height>120000000:
                raise ValueError('Animation too large · 240 frames / 120 MP maximum')
            frames.append(picture(frame,zoom,x,y))
            durations.append(max(50,frame.info.get('duration',100) or 100))
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as f:
            tmp=Path(f.name)
        try:
            if len(frames)==1:frames[0].save(tmp,format='PNG')
            else:frames[0].save(tmp,format='GIF',save_all=True,append_images=frames[1:],
                    duration=durations,disposal=2,**({} if loop is None else {'loop':loop}))
            os.replace(tmp,dest)
        finally:tmp.unlink(missing_ok=True)

def main(slot):
    if slot not in ('media','session'):raise ValueError('Slot')
    import gi
    gi.require_version('Gtk','4.0')
    from gi.repository import Gtk,Gdk,GLib,Gio
    folder=Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'tensakios'
    folder.mkdir(parents=True,mode=0o700,exist_ok=True)
    dest=folder/(slot+'.image')
    manifest=folder/(slot+'.json')
    app=Gtk.Application(application_id='org.tensakios.sticker.'+slot)
    ru=os.getenv('LANG','').startswith('ru')
    def tr(a,b):return b if ru else a
    def activate(app):
        if app.get_active_window():
            app.get_active_window().present()
            return
        win=Gtk.ApplicationWindow(application=app,title='tensakiOS · '+tr('Sticker','Стикер'),default_width=380)
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=14,margin_top=22,margin_start=22,margin_end=22,margin_bottom=22)
        win.set_child(box)
        style=Gtk.CssProvider()
        style.load_from_data(b'button {padding:12px;border-radius:24px;} .suggested-action {font-weight:bold;} picture {background:alpha(currentColor,0.06);border-radius:26px;}')
        Gtk.StyleContext.add_provider_for_display(win.get_display(),style,600)
        hint=Gtk.Label(wrap=True,label=tr('Photo, sticker or GIF','Фото, стикер или GIF'))
        box.append(hint)
        view=Gtk.Picture(width_request=SIZE,height_request=SIZE,halign=Gtk.Align.CENTER,overflow=Gtk.Overflow.HIDDEN)
        box.append(view)
        scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,1,4,.01)
        box.append(scale)
        def button(text,fn):
            b=Gtk.Button(label=text)
            b.connect('clicked',fn)
            box.append(b)
            return b
        state=[None,.5,.5]
        def refresh(*_):
            if not state[0]:return
            out=picture(state[0],scale.get_value(),*state[1:])
            view.set_paintable(Gdk.MemoryTexture.new(SIZE,SIZE,Gdk.MemoryFormat.R8G8B8A8,GLib.Bytes.new(out.tobytes()),SIZE*4))
        scale.connect('value-changed',refresh)
        drag=Gtk.GestureDrag()
        view.add_controller(drag)
        origin=[]
        drag.connect('drag-begin',lambda *_:origin.__setitem__(slice(None),state[1:]))
        def move(_,dx,dy):
            if not state[0]:return
            side=min(state[0].size)/scale.get_value()
            for i,delta in enumerate((dx,dy)):
                excess=state[0].size[i]-side
                state[i+1]=max(0,min(1,origin[i]-delta*side/(SIZE*excess))) if excess else .5
            refresh()
        drag.connect('drag-update',move)
        def choose(*_):
            dlg=Gtk.FileChooserNative.new(tr('Select image','Выбрать изображение'),win,Gtk.FileChooserAction.OPEN,None,None)
            filt=Gtk.FileFilter()
            for mime in ['png','gif','webp','jpeg']:filt.add_mime_type('image/'+mime)
            dlg.add_filter(filt)
            def selected(dialog,response):
                if response!=Gtk.ResponseType.ACCEPT:return
                try:
                    path=dialog.get_file().get_path()
                    with open_image(path) as im:state[:]=[ImageOps.exif_transpose(im),.5,.5]
                    scale.set_value(1)
                    refresh()
                    hint.set_text(tr('Drag to crop · Zoom · 1:1','Перемещение и масштаб · 1:1'))
                    save.set_sensitive(True)
                    save.path=path
                except Exception as exc:
                    save.set_sensitive(False)
                    hint.set_text(str(exc))
            dlg.connect('response',selected)
            dlg.show()
            win.chooser=dlg
        def commit(remove):
            try:
                if remove:dest.unlink(missing_ok=True)
                else:export(save.path,dest,scale.get_value(),*state[1:])
                with tempfile.NamedTemporaryFile('w',dir=folder,delete=False) as f:
                    json.dump({'revision':dest.stat().st_mtime_ns if not remove else 0},f)
                os.replace(f.name,manifest)
                win.close()
            except Exception as exc:hint.set_text(str(exc))
        button(tr('Choose image','Выбрать изображение'),choose)
        save=button(tr('Save','Сохранить'),lambda *_:commit(False))
        save.add_css_class('suggested-action')
        save.set_sensitive(False)
        if dest.exists():
            with open_image(dest) as im:state[0]=im.copy()
            refresh()
            button(tr('Remove','Удалить'),lambda *_:commit(True))
        win.present()
        if not dest.exists():choose()
    app.connect('activate',activate)
    app.run([])
if __name__=='__main__':main(sys.argv[1])
