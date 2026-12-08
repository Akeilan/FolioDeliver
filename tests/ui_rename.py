# Run inside Presentations (BPSS_TEST_SCRIPT), started by rename_test.sh: the BPSS rename (0.14) — the
# app's name everywhere it shows, and settings carried over from the old folder.
import os
import sys
import time

from gi.repository import Gtk

FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    sys.stdout.flush()
    if not cond:
        FAILS.append(what)


def pump(t=0.3):
    end = time.time() + t
    while time.time() < end:
        # a playing clip keeps events coming: never past the deadline
        while Gtk.events_pending() and time.time() < end + 1.0:
            Gtk.main_iteration_do(False)
        time.sleep(0.003)


from bpss_slides import APP_ID, APP_NAME  # noqa: E402
from bpss_slides import app as A  # noqa: E402

pump()
check(APP_NAME == "Presentations", "the app is called Presentations")
check(APP_ID == "org.bpss.Slides", "its id is org.bpss.Slides")
check("Presentations" in (win.get_title() or ""), "window title: %s" % win.get_title())
OLDS = ("Deliver", "Fol" + "io", "Show ")
check(not any(o in (win.get_title() or "") for o in OLDS), "no old name in the title")
check(win.get_icon_name() == "bpss-slides", "window icon bpss-slides")
check(A.CONFIG.endswith("/bpss-slides"), "settings folder bpss-slides")
if os.environ.get("RENAME_EXPECT_AUTHOR"):
    check(app.settings.get("author") == os.environ["RENAME_EXPECT_AUTHOR"], "settings came over from the old folder")
    check(os.path.isdir(os.path.join(os.path.dirname(A.CONFIG), A.OLD_NAMES[0])), "the old folder is left in place")
    check(os.path.exists(os.path.join(A.CONFIG, "settings.json")), "the new folder has the settings")
# the About box and the File view
seen = {}
orig = Gtk.Dialog.run


def look(d):
    seen["about"] = (d.get_program_name() if isinstance(d, Gtk.AboutDialog) else d.get_title(), d.get_logo_icon_name() if isinstance(d, Gtk.AboutDialog) else None)
    return Gtk.ResponseType.CANCEL


Gtk.Dialog.run = look
try:
    win.run("about")
except Exception as e:
    print("about:", e)
Gtk.Dialog.run = orig
pump()
for w in Gtk.Window.list_toplevels():
    if isinstance(w, Gtk.AboutDialog):
        seen.setdefault("about", (w.get_program_name(), w.get_logo_icon_name()))
        w.destroy()
check(seen.get("about", ("", ""))[0] == "Presentations", "About: %s" % (seen.get("about"),))
win.show_backstage()
pump()
texts = []


def walk(w):
    if isinstance(w, Gtk.Label):
        texts.append(w.get_text())
    if isinstance(w, Gtk.Container):
        w.forall(walk)


walk(win)
win.backstage.close()
check(not any(o in t for t in texts for o in ("Deliver", "Fol" + "io")), "no old name anywhere in the window and File view")
print("UI FAILED: %d" % len(FAILS) if FAILS else "UI all passed")
sys.stdout.flush()
win.deck.modified = False
sys.stdout.flush()
os._exit(1 if FAILS else 0)
