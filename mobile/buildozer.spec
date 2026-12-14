[app]
title = Earthquake Catalog
package.name = earthquakecatalog
package.domain = org.misa
source.dir = .
source.include_exts = py,kv
version = 1.0
requirements = python3,kivy,certifi
orientation = portrait
fullscreen = 0
android.permissions = INTERNET
android.archs = arm64-v8a, x86_64
android.extra_manifest_application_arguments = android-application.xml

[buildozer]
log_level = 2
