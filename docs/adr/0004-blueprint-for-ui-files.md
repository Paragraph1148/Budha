# Write UI definitions in Blueprint

Budha's UI files are Blueprint, compiled to GtkBuilder XML at build time by the blueprint-compiler that comes with the GNOME 51 SDK. Blueprint is much easier to read and review than XML, which matters for an app whose code has to be fully justifiable to Circle reviewers. Its upstream still calls it experimental, but building with the SDK's pinned version keeps that risk contained.

## Considered options

- **GtkBuilder XML:** stable, and used by most Python Circle apps, but verbose.

Decided 2026-12-12 by recommendation; the user delegated the grilling answers.
