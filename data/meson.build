app_path = '/' + app_id.replace('.', '/') + '/'
substitutions = {'APP_ID': app_id, 'APP_PATH': app_path}

desktop_file = i18n.merge_file(
  input: configure_file(
    input: base_id + '.desktop.in.in',
    output: app_id + '.desktop.in',
    configuration: substitutions,
  ),
  output: app_id + '.desktop',
  type: 'desktop',
  po_dir: '../po',
  install: true,
  install_dir: get_option('datadir') / 'applications',
)

metainfo_file = i18n.merge_file(
  input: configure_file(
    input: base_id + '.metainfo.xml.in.in',
    output: app_id + '.metainfo.xml.in',
    configuration: substitutions,
  ),
  output: app_id + '.metainfo.xml',
  po_dir: '../po',
  install: true,
  install_dir: get_option('datadir') / 'metainfo',
)

schema_file = configure_file(
  input: base_id + '.gschema.xml.in',
  output: app_id + '.gschema.xml',
  configuration: substitutions,
  install: true,
  install_dir: get_option('datadir') / 'glib-2.0' / 'schemas',
)

install_data(
  'icons/hicolor/scalable/apps/' + base_id + '.svg',
  rename: app_id + '.svg',
  install_dir: get_option('datadir') / 'icons' / 'hicolor' / 'scalable' / 'apps',
)
install_data(
  'icons/hicolor/symbolic/apps/' + base_id + '-symbolic.svg',
  rename: app_id + '-symbolic.svg',
  install_dir: get_option('datadir') / 'icons' / 'hicolor' / 'symbolic' / 'apps',
)

test(
  'validate desktop file',
  find_program('desktop-file-validate'),
  args: [desktop_file],
  suite: 'data',
)
test(
  'validate metainfo',
  find_program('appstreamcli'),
  args: ['validate', '--no-net', '--explain', metainfo_file],
  suite: 'data',
)
test(
  'validate schema',
  find_program('glib-compile-schemas'),
  args: ['--strict', '--dry-run', meson.current_build_dir()],
  depends: [],
  suite: 'data',
)
