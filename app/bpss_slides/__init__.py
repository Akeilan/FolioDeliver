"""Presentations: slide shows. Part of the Basic Productivity Software Suite."""
import os

VERSION = "0.14.0"
APP_NAME = "Presentations"
APP_ID = "org.bpss.Slides"
SHARE = (os.environ.get("BPSS_SLIDES_SHARE")
         or (os.path.join(os.environ["BPSS_ROOT"], "share", "bpss-slides") if os.environ.get("BPSS_ROOT") else None)
         or "/usr/share/bpss-slides")
