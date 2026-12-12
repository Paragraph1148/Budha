# 01: Project skeleton

Milestone 0.1.0.

Set up the Meson project so an empty Budha window builds, installs and runs inside the GNOME 51 SDK.

- Use the Python package `budha/`, installed into the Python site directory so tests import it without changing paths.
- Add the app ID `io.github.Paragraph1148.Budha`, with a `development` profile that uses `.Devel`.
- Add the desktop file, MetaInfo, GSettings schema and a placeholder icon. Each one is validated by a `meson test` (`desktop-file-validate`, `appstreamcli validate`, `glib-compile-schemas --strict`).
- Compile the Blueprint UI files and bundle them in a GResource.
- Set up gettext, even though nothing is translated yet.
- Add a `tools/sdk` script that runs any command inside `org.gnome.Sdk//51` with the project mounted, and `tools/run` to start the app the same way.
- Run pytest and ruff from a local virtual environment made by `tools/sdk`.

Done when `tools/sdk meson test -C _build` passes and `tools/run` shows an empty `AdwApplicationWindow` titled Budha.
