def test_the_package_imports_with_pinned_gi_versions():
    import gi

    import budha  # noqa: F401

    assert gi.get_required_version("Gtk") == "4.0"
    assert gi.get_required_version("Adw") == "1"
