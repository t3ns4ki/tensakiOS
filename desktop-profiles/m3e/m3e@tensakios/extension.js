// SPDX-License-Identifier: GPL-3.0-or-later
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import * as QuickSettings from 'resource:///org/gnome/shell/ui/quickSettings.js';
import * as Util from 'resource:///org/gnome/shell/misc/util.js';
import {Shelf} from './dock.js';
import {palette} from './palette.js';
import {sheet} from './style.js';

export default class MaterialShell extends Extension {
    enable() {
        if (Main.sessionMode.currentMode !== 'tensakim3e') return;
        this.events = [];
        this.cache = GLib.build_filenamev([GLib.get_user_cache_dir(), 'tensakios']);
        GLib.mkdir_with_parents(this.cache, 0o700);
        const marker = this.cache + '/m3e-starting';
        GLib.file_set_contents(marker, '51');
        try {
            this.cfg = this.getSettings();
            this.ui = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
            this.bg = new Gio.Settings({schema_id: 'org.gnome.desktop.background'});
            this.home = new St.Button({style_class: 'panel-button tensaki-home', can_focus: true,
                accessible_name: 'tensaki Start', track_hover: true});
            this.mark = new St.Icon({icon_size: 21});
            this.home.set_child(this.mark);
            const launch = () => { Main.overview.hide(); Util.spawn(['tensaki-start']); };
            this.listen(this.home, 'clicked', launch);
            this.bound = Main.wm.addKeybinding('tensaki-start', this.cfg, Meta.KeyBindingFlags.NONE,
                Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, launch);
            Main.panel._leftBox.insert_child_at_index(this.home, 0);
            const quick = Main.panel.statusArea.quickSettings;
            this.focus = new QuickSettings.QuickToggle({title: 'tensaki Settings',
                iconName: 'preferences-desktop-appearance-symbolic'});
            this.listen(this.focus, 'clicked', () => {
                quick.menu.close();
                Util.spawn(['tensaki-settings']);
            });
            this.mode = new QuickSettings.QuickToggle({title: 'Balanced', iconName: 'speedometer-symbolic'});
            this.listen(this.mode, 'clicked', () => Util.spawn(['tensaki-session', '--cycle-mode']));
            quick.menu.addItem(this.mode, 1);
            quick.menu.addItem(this.focus, 1);
            for (const item of [quick._volumeOutput, quick._brightness]) {
                for (const {slider} of item?.quickSettingsItems ?? []) {
                    if (!slider) continue;
                    this.listen(slider, 'notify::value', () => {
                        if (!slider.mapped || !this.speed) return;
                        slider.set_pivot_point(0.5, 0.5);
                        slider.scale_y = 1.18;
                        slider.ease({scale_y: 1, duration: this.speed, mode: Clutter.AnimationMode.EASE_OUT_BACK});
                    });
                }
            }
            for (const menu of [quick.menu, Main.panel.statusArea.dateMenu.menu]) {
                this.listen(menu, 'open-state-changed', (_, open) => {
                    if (!open || !this.speed) return;
                    menu.box.set_pivot_point(0.5, 0);
                    menu.box.scale_y = 0.94;
                    menu.box.ease({scale_y: 1, duration: this.speed, mode: Clutter.AnimationMode.EASE_OUT_BACK});
                });
            }
            this.shelf = new Shelf(this.cfg, this.path);
            this.shelf.enable();
            this.listen(this.cfg, 'changed', () => this.queue());
            this.listen(this.ui, 'changed::color-scheme', () => {
                this.queue();
                this.wallpaper(true);
            });
            for (const key of ['picture-uri','picture-uri-dark'])
                this.listen(this.bg, 'changed::' + key, () => this.wallpaper());
            this.paint();
            this.ready = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 10, () => {
                GLib.unlink(marker);
                this.ready = 0;
                return GLib.SOURCE_REMOVE;
            });
        } catch (e) {
            this.disable();
            throw e;
        }
    }

    listen(object, signal, fn) {
        this.events.push([object, object.connect(signal, fn)]);
    }
    wallpaper(syncTheme = false) {
        this.syncTheme ||= syncTheme;
        if (this.recolor) GLib.source_remove(this.recolor);
        this.recolor = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 350, () => {
            this.recolor = 0;
            if (this.syncTheme || this.cfg.get_boolean('automatic')) Util.spawn(['tensaki-session', '--palette']);
            this.syncTheme = false;
            return GLib.SOURCE_REMOVE;
        });
    }
    queue() {
        if (this.pending) return;
        this.pending = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            this.pending = 0;
            this.paint();
            return GLib.SOURCE_REMOVE;
        });
    }
    paint() {
        this.speed = this.cfg.get_int('spring');
        const name = this.cfg.get_string('performance');
        this.mode.title = name.charAt(0).toUpperCase() + name.slice(1);
        this.mode.iconName = name === 'lightweight' ? 'power-profile-power-saver-symbolic'
            : name === 'expressive' ? 'power-profile-performance-symbolic' : 'power-profile-balanced-symbolic';
        const dark = this.ui.get_string('color-scheme') === 'prefer-dark';
        if (this.shelf.dark !== dark) {
            this.shelf.dark = dark;
            this.shelf.queue(true);
        }
        this.mark.gicon = Gio.icon_new_for_string(this.path + (dark ? '/dark.svg' : '/light.svg'));
        const colors = palette(['primary','secondary','accent'].map(k => this.cfg.get_string(k)),
            dark, this.cfg.get_boolean('translucent'));
        const theme = St.ThemeContext.get_for_stage(global.stage).get_theme();
        this.slot = this.slot ? 0 : 1;
        const file = Gio.File.new_for_path(this.cache + '/shell-' + this.slot + '.css');
        GLib.file_set_contents(file.get_path(), sheet(colors, Math.round(this.speed / 2)));
        theme.load_stylesheet(file);
        this.unload();
        this.file = file;
        this.theme = theme;
    }
    unload() {
        if (this.file) {
            // Shell copies custom sheets to a new St.Theme on color scheme changes.
            const current = St.ThemeContext.get_for_stage(global.stage).get_theme();
            current.unload_stylesheet(this.file);
            if (this.theme !== current) this.theme.unload_stylesheet(this.file);
            GLib.unlink(this.file.get_path());
            this.file = this.theme = null;
        }
    }
    disable() {
        if (this.bound) Main.wm.removeKeybinding('tensaki-start');
        this.bound = false;
        for (const key of ['pending','ready','recolor']) {
            if (this[key]) GLib.source_remove(this[key]);
            this[key] = 0;
        }
        for (const [object, id] of this.events?.splice(0) ?? []) object.disconnect(id);
        for (const key of ['shelf','home','focus','mode']) {
            this[key]?.destroy();
            this[key] = null;
        }
        this.unload();
        this.mark = this.ui = this.bg = this.cfg = null;
    }
}
