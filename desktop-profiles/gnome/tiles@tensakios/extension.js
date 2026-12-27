// SPDX-License-Identifier: GPL-3.0-or-later
import Gio from 'gi://Gio';
import St from 'gi://St';
import Meta from 'gi://Meta';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class Tiles extends Extension {
    enable() {
        this.settings = new Gio.Settings({schema_id: 'org.tensakios.windows'});
        this.events = [];
        const st = St.Settings.get();
        if ('slow_down_factor' in st) {
            this.speed = st.slow_down_factor;
            const apply = () => { st.slow_down_factor = this.settings.get_double('animation-factor'); };
            this.events.push([this.settings, this.settings.connect('changed::animation-factor', apply)]);
            apply();
        }
        for (const [target, signal] of [[this.settings, 'changed::tiling'],
            [global.workspace_manager,'active-workspace-changed'],
            ...['map','destroy','minimize','unminimize'].map(s=>[global.window_manager,s])])
            this.events.push([target,target.connect(signal,()=>this.queue())]);
        this.queue();
    }
    queue() {
        if (this.pending || !this.settings.get_boolean('tiling')) return;
        this.pending = global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW,()=>{
            this.pending = 0;
            if (this.settings.get_boolean('tiling')) this.arrange();
            return false;
        });
    }
    arrange() {
        const ws=global.workspace_manager.get_active_workspace();
        for (let i=0;i<global.display.get_n_monitors();i++) {
            const wins=ws.list_windows().filter(w=>w.get_monitor()===i &&
                w.get_window_type()===Meta.WindowType.NORMAL && !w.minimized &&
                !w.fullscreen && !w.maximized_horizontally && !w.maximized_vertically &&
                !w.get_transient_for() && w.allows_resize() && w.allows_move())
                .sort((a,b)=>a.get_stable_sequence()-b.get_stable_sequence());
            const area=ws.get_work_area_for_monitor(i);
            const cols=Math.ceil(Math.sqrt(wins.length));
            const height=Math.floor(area.height/Math.ceil(wins.length/cols));
            wins.forEach((w,j)=>{
                const row=Math.floor(j/cols);
                const width=Math.floor(area.width/Math.min(cols,wins.length-row*cols));
                w.move_resize_frame(false,area.x+(j%cols)*width+4,area.y+row*height+4,
                    Math.max(1,width-8),Math.max(1,height-8));
            });
        }
    }
    disable() {
        for (const [target,id] of this.events) target.disconnect(id);
        if (this.pending) global.compositor.get_laters().remove(this.pending);
        this.pending=0;
        if (this.speed !== undefined) St.Settings.get().slow_down_factor = this.speed;
        this.settings=null;
        this.events=[];
    }
}
