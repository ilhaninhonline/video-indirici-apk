import mimetypes
import os
import shutil
import tempfile
import threading

import certifi

os.environ["SSL_CERT_FILE"] = certifi.where()

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

import yt_dlp

# Android'de ffmpeg olmadığı için tek parça (video+ses birlikte) formatlar seçilir.
FORMATLAR = {
    "En iyi (tek dosya)": "b[ext=mp4]/b",
    "720p": "b[height<=720][ext=mp4]/b[height<=720]/b",
    "480p": "b[height<=480][ext=mp4]/b[height<=480]/b",
    "Sadece ses": "bestaudio[ext=m4a]/bestaudio",
}


def gecici_klasor():
    if platform == "android":
        try:
            from jnius import autoclass
            act = autoclass("org.kivy.android.PythonActivity").mActivity
            return act.getExternalFilesDir(None).getAbsolutePath()
        except Exception:
            pass
    return tempfile.gettempdir()


def indirilenlere_kaydet(yol):
    """Android 10+ için MediaStore ile Downloads/VideoIndirici klasörüne kopyalar."""
    from jnius import autoclass

    ContentValues = autoclass("android.content.ContentValues")
    Downloads = autoclass("android.provider.MediaStore$Downloads")
    act = autoclass("org.kivy.android.PythonActivity").mActivity
    cr = act.getContentResolver()
    v = ContentValues()
    v.put("_display_name", os.path.basename(yol))
    v.put("mime_type", mimetypes.guess_type(yol)[0] or "application/octet-stream")
    v.put("relative_path", "Download/VideoIndirici")
    uri = cr.insert(Downloads.EXTERNAL_CONTENT_URI, v)
    out = cr.openOutputStream(uri)
    with open(yol, "rb") as f:
        while True:
            parca = f.read(1 << 20)
            if not parca:
                break
            out.write(bytearray(parca))
    out.flush()
    out.close()


class Ana(BoxLayout):
    def __init__(self, **kw):
        super().__init__(orientation="vertical", padding=dp(14), spacing=dp(10), **kw)
        self.busy = False

        self.add_widget(Label(text="Video İndirici", font_size="22sp", size_hint_y=None, height=dp(44)))

        self.url = TextInput(hint_text="Video linkini yapıştırın", multiline=False,
                             size_hint_y=None, height=dp(48))
        self.add_widget(self.url)

        satir = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        yapistir = Button(text="Yapıştır", size_hint_x=0.35)
        yapistir.bind(on_release=lambda *_: setattr(self.url, "text", (Clipboard.paste() or "").strip()))
        self.kalite = Spinner(text="En iyi (tek dosya)", values=list(FORMATLAR))
        satir.add_widget(yapistir)
        satir.add_widget(self.kalite)
        self.add_widget(satir)

        self.btn = Button(text="İndir", size_hint_y=None, height=dp(52))
        self.btn.bind(on_release=self.indir)
        self.add_widget(self.btn)

        self.bar = ProgressBar(max=100, size_hint_y=None, height=dp(8))
        self.add_widget(self.bar)

        self.gunluk = Label(text="Hazır.", halign="left", valign="top", size_hint_y=None)
        self.gunluk.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                         texture_size=lambda w, v: setattr(w, "height", v[1]))
        sv = ScrollView()
        sv.add_widget(self.gunluk)
        self.add_widget(sv)
        self.add_widget(Label(text="Umut İlhan tarafından hazırlanmıştır", font_size="12sp", color=(0.6, 0.6, 0.6, 1),
                              size_hint_y=None, height=dp(28)))

    def log(self, metin):
        Clock.schedule_once(lambda dt: setattr(self.gunluk, "text", self.gunluk.text + "\n" + metin))

    def ilerleme(self, y):
        Clock.schedule_once(lambda dt: setattr(self.bar, "value", y))

    def indir(self, *_):
        link = self.url.text.strip()
        if not link:
            return self.log("Önce bir link yapıştırın.")
        if self.busy:
            return
        self.busy = True
        self.btn.disabled = True
        self.bar.value = 0
        self.gunluk.text = "Başlıyor…"
        threading.Thread(target=self.calis, args=(link, FORMATLAR[self.kalite.text]), daemon=True).start()

    def calis(self, link, fmt):
        tmp = tempfile.mkdtemp(dir=gecici_klasor())

        def hook(d):
            if d["status"] == "downloading":
                toplam = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                if toplam:
                    self.ilerleme(d.get("downloaded_bytes", 0) / toplam * 100)

        opts = {
            "outtmpl": os.path.join(tmp, "%(title).80B.%(ext)s"),
            "noplaylist": True, "quiet": True, "no_warnings": True,
            "format": fmt, "progress_hooks": [hook],
            "restrictfilenames": True, "cachedir": False, "retries": 3,
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([link])
            dosyalar = [os.path.join(tmp, f) for f in os.listdir(tmp)]
            if not dosyalar:
                raise RuntimeError("Dosya indirilemedi.")
            dosya = max(dosyalar, key=os.path.getsize)
            if platform == "android":
                try:
                    indirilenlere_kaydet(dosya)
                    self.log("Tamamlandı. Dosya: İndirilenler/VideoIndirici klasöründe.")
                except Exception as e:
                    self.log(f"Kaydedilemedi: {e}\nDosya şurada: {dosya}")
                    return
            else:
                self.log("Tamamlandı: " + dosya)
            self.ilerleme(100)
        except Exception as e:
            self.log("Hata: " + str(e).replace("ERROR: ", "")[:300])
        finally:
            if platform == "android":
                shutil.rmtree(tmp, ignore_errors=True)
            self.busy = False
            Clock.schedule_once(lambda dt: setattr(self.btn, "disabled", False))


class VideoIndirici(App):
    title = "Video İndirici"

    def build(self):
        return Ana()


if __name__ == "__main__":
    VideoIndirici().run()
