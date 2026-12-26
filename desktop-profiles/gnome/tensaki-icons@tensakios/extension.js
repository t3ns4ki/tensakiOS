// SPDX-License-Identifier: GPL-3.0-or-later
import Gio from 'gi://Gio';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

// GNOME keeps existing dash actors when a .desktop file changes. Refresh only
// the distribution's own themed icons, including the one on a running window.
export default class TensakiIcons extends Extension {
    enable() {
        this._prefs = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        this._color = this._prefs.connect('changed::color-scheme', () => this._sync());
        this._show = Main.overview.connect('showing', () => this._sync());
        this._shown = Main.overview.connect('shown', () => this._sync());
        this._sync();
    }
    _sync() {
        const dark = this._prefs.get_string('color-scheme') === 'prefer-dark';
        const name = dark ? 'tensakios-dark' : 'tensakios-light';
        function refresh(actor) {
            if (!actor) return;
            if (actor instanceof St.Icon && actor.gicon instanceof Gio.ThemedIcon) {
                const current = actor.gicon.get_names()[0];
                if (current !== name && /^tensakios(-light|-dark)?$/.test(current))
                    actor.gicon = Gio.ThemedIcon.new(name);
            }
            for (const child of actor.get_children()) refresh(child);
        }
        refresh(Main.overview.dash);
    }
    disable() {
        Main.overview.disconnect(this._show);
        Main.overview.disconnect(this._shown);
        this._prefs.disconnect(this._color);
        this._prefs = null;
    }
}
