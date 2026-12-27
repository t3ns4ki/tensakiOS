// SPDX-License-Identifier: GPL-3.0-or-later
import Gio from 'gi://Gio';
import * as Util from 'resource:///org/gnome/shell/misc/util.js';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as Favorites from 'resource:///org/gnome/shell/ui/appFavorites.js';

export function overlaps(a, b) {
    return a.x < b.x + b.width && b.x < a.x + a.width &&
        a.y < b.y + b.height && b.y < a.y + a.height;
}

export class Shelf {
    constructor(settings, path) {
        this.cfg = settings;
        this.path = path;
        this.windows = [];
        this.events = [];
        this.frames = [];
        this.apps = Shell.AppSystem.get_default();
        this.favorites = Favorites.getAppFavorites();
        this.tracker = Shell.WindowTracker.get_default();
        this.box = new St.BoxLayout({style_class: 'tensaki-shelf', reactive: true, track_hover: true});
        this.edge = new St.Widget({reactive: true, track_hover: true});
    }

    enable() {
        this.box.connect('destroy', () => this.stop());
        Main.layoutManager.addChrome(this.box, {trackFullscreen: true});
        Main.layoutManager.addChrome(this.edge, {trackFullscreen: true});
        for (const [object, signals] of [
            [this.apps, ['app-state-changed', 'installed-changed']],
            [this.favorites, ['changed']], [this.tracker, ['notify::focus-app']],
            [global.workspace_manager, ['active-workspace-changed']],
            [global.window_manager, ['map','destroy','minimize','unminimize']],
            [Main.layoutManager, ['monitors-changed']], [this.cfg, ['changed']],
        ]) {
            for (const signal of signals)
                this.events.push([object, object.connect(signal, () => this.queue(true))]);
        }
        for (const [object, signal] of [[this.box, 'notify::hover'], [this.edge, 'notify::hover'],
            [Main.overview, 'showing'], [Main.overview, 'hidden']])
            this.events.push([object, object.connect(signal, () => this.queue(false))]);
        this.rebuild();
    }

    queue(rebuild) {
        if (this.closed) return;
        this.dirty ||= rebuild;
        if (this.pending) return;
        this.pending = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 32, () => {
            this.pending = 0;
            if (this.dirty) this.rebuild();
            else this.redraw();
            return GLib.SOURCE_REMOVE;
        });
    }

    rebuild() {
        this.dirty = false;
        this.disconnect(this.frames);
        this.box.destroy_all_children();
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor) return;
        const apps = [...new Set([...this.favorites.getFavorites(), ...this.apps.get_running()])]
            .filter(a => a.get_id() !== 'tensaki-start.desktop');
        const size = Math.min(this.cfg.get_int('dock-size'), Math.max(30, Math.floor(monitor.height / 10)));
        const cap = Math.max(1, Math.floor((monitor.width - 48) / (size + 12)) - 1);
        this.speed = this.cfg.get_int('spring');
        const add = (name, icon, action, grid) => {
            const button = new St.Button({accessible_name: name, child: icon, can_focus: true,
                style_class: grid ? 'tensaki-favorite tensaki-grid' : 'tensaki-favorite'});
            button.connect('clicked', action);
            button.set_pivot_point(0.5, 0.9);
            button.connect('notify::hover', () => {
                if (!this.speed) return;
                const scale = button.hover ? 1.11 : 1;
                button.ease({scale_x: scale, scale_y: scale, duration: this.speed,
                    mode: Clutter.AnimationMode.EASE_OUT_BACK});
            });
            this.box.add_child(button);
            return button;
        };
        for (const app of apps.slice(0, cap)) {
            const button = add(app.get_name(), app.create_icon_texture(size), () => app.activate(), false);
            if (app.state === Shell.AppState.RUNNING) button.add_style_pseudo_class('running');
            if (app === this.tracker.focus_app) button.add_style_pseudo_class('active');
        }
        const art = this.dark ? 'dark' : 'light';
        const logo = new St.Icon({gicon: Gio.icon_new_for_string(this.path + '/' + art + '.svg'),
            icon_size: Math.round(size * 0.68)});
        const slot = new St.Bin({width: size, height: size, child: logo});
        add('tensaki Start', slot, () => Util.spawn(['tensaki-start']), true);
        const count = Math.min(apps.length, cap) + 1;
        const width = count * (size + 12) + 12;
        const height = size + 27;
        const x = monitor.x + Math.round((monitor.width - width) / 2);
        const y = monitor.y + monitor.height - height - 10;
        this.rect = {x, y, width, height};
        this.box.set_position(x, y);
        this.box.set_size(width, height);
        this.edge.set_position(x, y + height + 8);
        this.edge.set_size(width, 2);
        if (this.box.get_effect('glass')) this.box.remove_effect_by_name('glass');
        if (this.cfg.get_boolean('blur') && Shell.BlurEffect && Shell.BlurMode) {
            try {
                this.box.add_effect_with_name('glass', new Shell.BlurEffect({
                    mode: Shell.BlurMode.BACKGROUND, radius: 18, brightness: 0.85}));
            } catch (error) { console.warn(error.message); }
        }
        this.windows = [];
        if (this.cfg.get_boolean('intellihide')) {
            for (const win of global.workspace_manager.get_active_workspace().list_windows()) {
                if (![Meta.WindowType.NORMAL, Meta.WindowType.DIALOG,
                    Meta.WindowType.MODAL_DIALOG].includes(win.get_window_type())) continue;
                this.windows.push(win);
                for (const signal of ['position-changed', 'size-changed', 'notify::minimized'])
                    this.frames.push([win, win.connect(signal, () => this.queue(false))]);
            }
        }
        this.redraw();
    }

    redraw() {
        if (!this.rect) return;
        const visible = !Main.overview.visible && !Main.sessionMode.isLocked;
        this.box.visible = visible;
        this.edge.visible = visible;
        const blocked = this.windows.some(win => !win.minimized &&
            win.showing_on_its_workspace() && overlaps(win.get_frame_rect(), this.rect));
        if (this.edge.hover) this.peek = true;
        if (!blocked || !visible || (!this.edge.hover && !this.box.hover &&
            global.get_pointer()[1] < this.rect.y)) this.peek = false;
        const hide = blocked && !this.peek && !this.box.hover;
        this.box.ease({translation_y: hide ? this.rect.height + 12 : 0,
            duration: this.speed, mode: hide ? Clutter.AnimationMode.EASE_OUT_QUAD : Clutter.AnimationMode.EASE_OUT_BACK});
    }

    disconnect(list) {
        for (const [actor, id] of list.splice(0)) actor.disconnect(id);
    }
    stop() {
        if (this.closed) return;
        this.closed = true;
        if (this.pending) GLib.source_remove(this.pending);
        this.disconnect(this.events);
        this.disconnect(this.frames);
        this.windows = [];
    }
    destroy() {
        if (this.closed) return;
        this.stop();
        this.edge.destroy();
        this.box.destroy();
    }
}
