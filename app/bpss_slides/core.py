"""The presentation engine (slides_core, Rust), found next to the app when installed or in the
source tree's build folder when run from there."""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(_HERE, ".."),                                  # /usr/lib/bpss-slides
          os.path.join(_HERE, "..", "..", "engine", "out"),
          os.path.join(_HERE, "..", "..", "engine", "target", "release")):
    p = os.path.abspath(p)
    if any(os.path.exists(os.path.join(p, "slides_core" + x)) for x in (".so", ".pyd")) and p not in sys.path:
        sys.path.insert(0, p)

import slides_core  # noqa: E402

Presentation = slides_core.Presentation

EMU_PT = 12700.0


def surface_from(w, h, stride, data):
    """An engine image (ARGB32 bytes) as a cairo surface."""
    import cairo
    buf = bytearray(data)
    return cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h, stride)
