"""Budha, a GNOME app for Hermes Agent."""

import gi

# Pinned once here so every module gets the same versions, whichever is
# imported first.
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Soup", "3.0")
