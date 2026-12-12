# pytest comes from the .venv that tools/bootstrap makes; the tests import
# the package from the source tree.
pytest = find_program('pytest', required: false)
if pytest.found()
  test(
    'pytest',
    pytest,
    args: ['-q', meson.current_source_dir()],
    env: {'PYTHONPATH': meson.project_source_root()},
    suite: 'python',
    timeout: 120,
  )
endif
