"""Einstieg für Cadwork: startet das Autoplaner-Menü."""

import os
import sys

script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

# Nur die eigenen Module neu laden, damit Änderungen auf der Platte greifen.
for mod_name in list(sys.modules.keys()):
    if mod_name.startswith("shb_autoplaner."):
        del sys.modules[mod_name]

from shb_autoplaner.app.main import cadwork_menu  # noqa: E402

cadwork_menu()
