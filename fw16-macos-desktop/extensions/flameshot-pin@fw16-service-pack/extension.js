// SPDX-FileCopyrightText: 2026 Jordi Bericat
// SPDX-License-Identifier: GPL-3.0-or-later

// GNOME Wayland ignores Qt's WindowStaysOnTopHint and has no client-side
// all-workspaces request. Apply both states to Flameshot's pin windows when
// the compositor announces them, and re-assert after moving between
// workspaces or monitors when Mutter clears the sticky state.

import GLib from 'gi://GLib';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const PIN_TITLE = 'flameshot-pin';
const APPLY_DELAY_MS = 100;

export default class FlameshotPinExtension extends Extension {
    enable() {
        this._windows = new Map();
        this._windowCreatedId = global.display.connect(
            'window-created',
            (_display, window) => this._track(window));
        for (const actor of global.get_window_actors())
            this._track(actor.meta_window);
    }

    disable() {
        if (this._windowCreatedId) {
            global.display.disconnect(this._windowCreatedId);
            this._windowCreatedId = 0;
        }
        if (this._windows) {
            for (const window of [...this._windows.keys()])
                this._forget(window);
        }
        this._windows = null;
    }

    _track(window) {
        if (!window || this._windows.has(window))
            return;

        const state = {signals: [], timeoutId: 0};
        state.signals.push(window.connect('notify::title',
            () => this._apply(window)));
        state.signals.push(window.connect('workspace-changed',
            () => this._queueApply(window, state)));
        state.signals.push(window.connect('notify::monitor',
            () => this._queueApply(window, state)));
        state.signals.push(window.connect('unmanaged',
            () => this._forget(window)));
        this._windows.set(window, state);

        // Wait briefly for the Wayland surface to be ready, as other
        // window-rule extensions do for Mutter timing constraints.
        this._queueApply(window, state);
    }

    _queueApply(window, state) {
        if (state.timeoutId)
            GLib.source_remove(state.timeoutId);
        state.timeoutId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, APPLY_DELAY_MS, () => {
            state.timeoutId = 0;
            if (this._windows?.get(window) === state)
                this._apply(window);
            return GLib.SOURCE_REMOVE;
        });
    }

    _forget(window) {
        const state = this._windows?.get(window);
        if (!state)
            return;

        if (state.timeoutId) {
            GLib.source_remove(state.timeoutId);
            state.timeoutId = 0;
        }
        for (const id of state.signals) {
            try {
                window.disconnect(id);
            } catch {
                // The window may already be finalized during teardown.
            }
        }
        this._windows.delete(window);
    }

    _apply(window) {
        if (window.get_title() !== PIN_TITLE)
            return;
        if (!window.above)
            window.make_above();
        if (!window.on_all_workspaces)
            window.stick();
    }
}
