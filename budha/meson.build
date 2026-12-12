# The package is installed into Python's site directory, so tests and tools
# import it from the source tree without any path changes. Every module must
# be listed (tests/test_install_lists.py checks).
py.install_sources(
  files(
    '__init__.py',
    'application.py',
    'main.py',
    'window.py',
  ),
  subdir: 'budha',
)

subdir('conversation')
subdir('hermes')
subdir('ui')
