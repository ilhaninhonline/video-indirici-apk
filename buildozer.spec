[app]
title = Video Indirici
package.name = videoindirici
package.domain = org.videoindirici
source.dir = .
source.include_exts = py
version = 1.0
requirements = python3,kivy==2.3.0,yt-dlp,certifi,openssl
orientation = portrait
fullscreen = 0
android.permissions = INTERNET
android.api = 33
android.minapi = 29
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
