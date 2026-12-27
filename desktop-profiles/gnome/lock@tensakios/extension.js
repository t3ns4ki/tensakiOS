// SPDX-License-Identifier: GPL-3.0-or-later
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {MonitorConstraint} from 'resource:///org/gnome/shell/ui/layout.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// A visual sibling of the shield. Never inspect or interact with the login dialog.
export default class LockBrand extends Extension {
    enable() {
        this.changed = Main.sessionMode.connect('updated', () => this.sync());
        this.sync();
    }
    sync() {
        if (!Main.sessionMode.isLocked) {
            this.layer?.destroy();
            this.layer = null;
            return;
        }
        if (this.layer) return;
        this.layer = new St.Widget({reactive: false, can_focus: false,
            layout_manager: new Clutter.BinLayout()});
        this.layer.add_constraint(new MonitorConstraint({primary: true}));
        this.layer.add_child(new St.Widget({reactive: false, can_focus: false,
            x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.END,
            style_class: 'tensaki-lock-wordmark', accessible_name: 'tensakiOS'}));
        Main.layoutManager.screenShieldGroup.add_child(this.layer);
    }
    disable() {
        Main.sessionMode.disconnect(this.changed);
        this.layer?.destroy();
        this.layer = null;
    }
}
