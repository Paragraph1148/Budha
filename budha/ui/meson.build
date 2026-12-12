py.install_sources(
  files(
    '__init__.py',
    'activity.py',
    'approval_card.py',
    'clarification_card.py',
    'composer.py',
    'conversation_list.py',
    'transcript.py',
    'turn.py',
    'window.py',
  ),
  subdir: 'budha/ui',
)

blueprints = custom_target(
  'blueprints',
  input: files(
    'activity.blp',
    'approval-card.blp',
    'clarification-card.blp',
    'composer.blp',
    'conversation-list.blp',
    'shortcuts-dialog.blp',
    'transcript.blp',
    'turn.blp',
    'window.blp',
  ),
  output: '.',
  command: [
    find_program('blueprint-compiler'),
    'batch-compile', '@OUTPUT@', '@CURRENT_SOURCE_DIR@', '@INPUT@',
  ],
)

gnome.compile_resources(
  'budha',
  'budha.gresource.xml',
  gresource_bundle: true,
  dependencies: blueprints,
  install: true,
  install_dir: pkgdatadir,
)
