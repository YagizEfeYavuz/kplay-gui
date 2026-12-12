import gi

# Uygulamada __main__ yapıyor; testler modülleri doğrudan aldığı için burada
for name, version in (("Gtk", "4.0"), ("Adw", "1"), ("Gdk", "4.0"), ("GdkPixbuf", "2.0")):
    gi.require_version(name, version)
