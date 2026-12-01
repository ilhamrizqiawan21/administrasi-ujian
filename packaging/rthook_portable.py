"""PyInstaller runtime hook: mark this build as portable (see app.main)."""

import os

os.environ["UJIAN_CERDAS_PORTABLE"] = "1"
