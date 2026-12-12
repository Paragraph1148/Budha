configure_file(
  input: 'budha.in',
  output: 'budha',
  configuration: {
    'PYTHON': py.full_path(),
    'PYTHON_SITE_DIR': get_option('prefix') / py.get_install_dir(),
    'APP_ID': app_id,
    'VERSION': meson.project_version(),
    'PROFILE': get_option('profile'),
    'PKGDATADIR': pkgdatadir,
    'LOCALEDIR': localedir,
  },
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)
