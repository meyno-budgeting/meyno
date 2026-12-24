"""Configure the Qt platform for GUI tests so they run without a display."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
