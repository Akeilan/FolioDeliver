"""Presentations application: windows, recent files, settings."""
import json
import os
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, SHARE, VERSION  # noqa: E402

# The desktop shell matches windows to their launcher (and so to the app
# icon) by WM_CLASS / application id: both are the app id, as is the name
# of the .desktop file.
GLib.set_prgname(APP_ID)
GLib.set_application_name(APP_NAME)
Gdk.set_program_class(APP_ID)

_CONFIG_ROOT = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
CONFIG = os.path.join(_CONFIG_ROOT, "bpss-slides")
# Earlier names of this app, newest first: their settings, recovery copies and file-type defaults
# are carried over the first time this version starts. The old folders are left alone.
OLD_NAMES = ("fol" "io-show", "fol" "io-deliver")
OLD_DESKTOP_IDS = ("org.fol" "io.Show.desktop", "org.fol" "io.Deliver.desktop")
DESKTOP_ID = APP_ID + ".desktop"


def move_defaults(path, old_ids, new_id):
    """Point file-type defaults in one mimeapps.list at the new desktop ID."""
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        return False
    changed = False
    out = []
    for line in lines:
        if "=" in line and not line.startswith(("[", "#")):
            key, val = line.split("=", 1)
            ids = [x for x in val.split(";") if x]
            new = []
            for x in ids:
                x2 = new_id if x in old_ids else x
                if x2 not in new:
                    new.append(x2)
            if new != ids:
                changed = True
                line = key + "=" + ";".join(new) + ";"
        out.append(line)
    if changed:
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            f.write("\n".join(out) + "\n")
        os.replace(tmp, path)
    return changed


def migrate():
    """Copy what the old names left behind, once; never deletes anything."""
    import shutil
    h = os.path.expanduser("~")
    roots = (os.environ.get("XDG_CONFIG_HOME") or os.path.join(h, ".config"),
             os.environ.get("XDG_DATA_HOME") or os.path.join(h, ".local", "share"))
    for root in roots:
        new = os.path.join(root, "bpss-slides")
        for name in OLD_NAMES:
            old = os.path.join(root, name)
            if os.path.isdir(old) and not os.path.exists(new):
                try:
                    shutil.copytree(old, new, symlinks=True)
                except OSError:
                    pass
    for path in (os.path.join(roots[0], "mimeapps.list"), os.path.join(roots[1], "applications", "mimeapps.list")):
        try:
            move_defaults(path, OLD_DESKTOP_IDS, DESKTOP_ID)
        except OSError:
            pass


class SlidesApp(Gtk.Application):
    def __init__(self):
        Gtk.Application.__init__(self, application_id=APP_ID,
                                 flags=Gio.ApplicationFlags.HANDLES_OPEN |
                                 Gio.ApplicationFlags.NON_UNIQUE)
        self.windows = []
        self.settings = self._load_settings()
        self._untitled = 0
        from .recovery import Recovery
        self.recovery = Recovery(self)

    # ------------------------------------------------------------ settings
    def _load_settings(self):
        try:
            with open(os.path.join(CONFIG, "settings.json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {"recent": [], "author": os.environ.get("USER", "")}

    def save_settings(self):
        os.makedirs(CONFIG, exist_ok=True)
        tmp = os.path.join(CONFIG, "settings.json.tmp")
        with open(tmp, "w") as f:
            json.dump(self.settings, f, indent=1)
        os.replace(tmp, os.path.join(CONFIG, "settings.json"))

    def add_recent(self, path):
        path = os.path.abspath(path)
        rec = [p for p in self.settings.get("recent", []) if p != path]
        rec.insert(0, path)
        self.settings["recent"] = rec[:50]
        try:
            self.save_settings()
        except OSError:
            pass

    def recent(self):
        return [p for p in self.settings.get("recent", []) if os.path.exists(p)]

    def pinned(self):
        return [p for p in self.settings.get("pinned", []) if os.path.exists(p)]

    def toggle_pin(self, path):
        pins = self.settings.setdefault("pinned", [])
        if path in pins:
            pins.remove(path)
        else:
            pins.insert(0, path)
        self.save_settings()

    def remove_recent(self, path):
        self.settings["recent"] = [p for p in self.settings.get("recent", []) if p != path]
        self.save_settings()

    def user_name(self):
        return self.settings.get("author") or os.environ.get("USER", "")

    def next_untitled(self):
        self._untitled += 1
        return "Presentation%d" % self._untitled

    def blank_template(self):
        for p in (os.path.join(SHARE, "templates", "Blank.pptx"),
                  os.path.join(os.path.dirname(__file__), "..", "..", "share", "templates",
                               "Blank.pptx")):
            if os.path.exists(p):
                return os.path.abspath(p)
        return None

    # ------------------------------------------------------------ life cycle
    def do_startup(self):
        Gtk.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(os.path.dirname(__file__), "theme.css"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        extra = os.path.join(os.path.dirname(__file__), "slides.css")
        if os.path.exists(extra):
            css2 = Gtk.CssProvider()
            css2.load_from_path(extra)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css2,
                                                     Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        # dark mode follows the desktop (S-08), switching while running
        from . import appearance
        self._dark_css = Gtk.CssProvider()
        self._dark_css.load_from_path(os.path.join(os.path.dirname(__file__), "theme-dark.css"))
        appearance.apply_initial()
        self._apply_dark(appearance.is_dark())
        appearance.on_change(self._apply_dark)
        # X2-04: same text height on 22.04 and 24.04 (24.04's Carlito has taller line metrics)
        from . import fontfix
        fontfix.install()
        # X2-01: every other window the app opens (dialogs, Find, Clipboard...) gets the app's own
        # dialog colours, so a dark or coloured desktop theme never shows through
        from gi.repository import GObject

        def _own(w, *a):
            try:
                if (w.get_window_type() == Gtk.WindowType.TOPLEVEL and not hasattr(w, "ribbon")
                        and not isinstance(w, Gtk.FileChooserDialog)):
                    w.get_style_context().add_class("bpss-dialog")
            except Exception:
                pass
            return True
        GObject.add_emission_hook(Gtk.Window, "realize", _own)

    def _apply_dark(self, dark):
        screen = Gdk.Screen.get_default()
        if screen is None:
            return
        if dark:
            Gtk.StyleContext.add_provider_for_screen(screen, self._dark_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        else:
            Gtk.StyleContext.remove_provider_for_screen(screen, self._dark_css)
        from . import icons
        icons.restyle()
        for w in Gtk.Window.list_toplevels():
            for fn in ("refresh_ribbon_icons",):
                if hasattr(w, fn):
                    getattr(w, fn)()
            w.queue_draw()

    def do_activate(self):
        if self.windows:
            self.windows[-1].present()
            return
        win = self.new_window()
        self._start_recovery(win)
        self._maybe_script(win)

    def _start_recovery(self, win):
        """AutoRecover: copies kept from now on, and what an earlier run left offered back (S12-01)."""
        if getattr(self, "_recovery_started", False):
            return
        self._recovery_started = True
        self.recovery.start()
        GLib.timeout_add(600, lambda: (self.recovery.offer(win) if win in self.windows else None, False)[1])

    def _maybe_script(self, win):
        script = os.environ.get("BPSS_TEST_SCRIPT")
        if script:
            def run_script():
                ns = {"app": self, "win": win, "GLib": GLib, "Gtk": Gtk, "Gdk": Gdk}
                try:
                    with open(script) as f:
                        exec(compile(f.read(), script, "exec"), ns)
                except Exception:
                    import traceback
                    traceback.print_exc()
                    sys.stdout.flush()
                    os._exit(3)
                return False
            GLib.timeout_add(int(os.environ.get("BPSS_TEST_DELAY", "2500")), run_script)

    def do_open(self, files, n_files, hint):
        win = None
        for f in files:
            path = f.get_path()
            if path:
                win = self.open_path(path)
        if win is not None:
            self._start_recovery(win)
            if getattr(self, "show_on_open", False):
                GLib.idle_add(lambda: (win.run("show-start"), False)[1])
            self._maybe_script(win)

    def new_window(self, path=None):
        from .window import SlidesWindow
        win = SlidesWindow(self, path)
        self.windows.append(win)
        win.present()
        return win

    def open_path(self, path, from_window=None):
        path = os.path.abspath(path)
        for w in self.windows:
            if w.path == path:
                w.present()
                return w
        # reuse an untouched blank window, as the original does
        if from_window is not None and from_window.path is None and not from_window.deck.modified \
                and from_window.deck.undo_label() is None:
            from_window.load(path)
            return from_window
        return self.new_window(path)

    def window_closed(self, win):
        try:
            self.save_settings()
        except OSError:
            pass
        self.recovery.forget(win)
        if win in self.windows:
            self.windows.remove(win)
        if not self.windows:
            from . import eot
            eot.remove_installed()
            GLib.idle_add(self.quit)


MIME_DEFAULTS = [
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.openxmlformats-officedocument.presentationml.slideshow",
    "application/vnd.openxmlformats-officedocument.presentationml.template",
    "application/vnd.ms-powerpoint.presentation.macroEnabled.12",
    "application/vnd.ms-powerpoint",
    "application/vnd.oasis.opendocument.presentation",
]


def make_default():
    for t in MIME_DEFAULTS:
        subprocess.run(["xdg-mime", "default", APP_ID + ".desktop", t],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv)
    if "--version" in argv:
        print("%s %s" % (APP_NAME, VERSION))
        return 0
    if "--make-default" in argv:
        make_default()
        print("%s is now the default for presentation files." % APP_NAME)
        return 0
    if "--reset-settings" in argv:
        p = os.path.join(CONFIG, "settings.json")
        if os.path.exists(p):
            os.remove(p)
        print("Settings reset.")
        return 0
    if not os.environ.get("BPSS_SLIDES_NO_MIGRATE"):
        migrate()
    app = SlidesApp()
    if "--show" in argv:
        # open the presentation straight into its slide show (the desktop file's action)
        argv.remove("--show")
        app.show_on_open = True
    code = app.run(argv)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code or 0)
