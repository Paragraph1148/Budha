project(
  'budha',
  version: '0.0.0',
  meson_version: '>= 1.5.0',
  license: 'GPL-3.0-or-later',
)

i18n = import('i18n')
gnome = import('gnome')
python = import('python')

py = python.find_installation('python3')

base_id = 'io.github.Paragraph1148.Budha'
if get_option('profile') == 'development'
  app_id = base_id + '.Devel'
else
  app_id = base_id
endif

pkgdatadir = get_option('prefix') / get_option('datadir') / meson.project_name()
localedir = get_option('prefix') / get_option('localedir')

subdir('data')
subdir('budha')
subdir('bin')
subdir('po')
subdir('tests')

gnome.post_install(
  glib_compile_schemas: true,
  gtk_update_icon_cache: true,
  update_desktop_database: true,
)
