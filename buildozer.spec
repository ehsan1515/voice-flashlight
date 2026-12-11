[app]
title = چراغ قوه صوتی
package.name = voiceflashlight
package.domain = org.example
source.dir = .
source.include_exts = py,kv,png,jpg
version = 0.1
requirements = python3,kivy,pyjnius
orientation = portrait
fullscreen = 0
android.permissions = CAMERA,RECORD_AUDIO
android.api = 35
android.minapi = 23
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
