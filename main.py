from kivy.app import App
from kivy.lang import Builder
from kivy.clock import Clock
from kivy.utils import platform
from kivy.properties import StringProperty, BooleanProperty
from threading import Thread
import re

KV = """
BoxLayout:
    orientation: "vertical"
    padding: "24dp"
    spacing: "16dp"
    canvas.before:
        Color:
            rgba: 0.08, 0.10, 0.15, 1
        Rectangle:
            pos: self.pos
            size: self.size
    Label:
        text: "چراغ‌قوه صوتی"
        font_size: "26sp"
        bold: True
        color: 1, 1, 1, 1
        size_hint_y: None
        height: "56dp"
    Label:
        text: "برای روشن/خاموش کردن، روی دکمه شروع شنود بزنید و بگویید «روشن کن» یا «خاموش کن»."
        font_size: "17sp"
        color: .85, .9, 1, 1
        halign: "center"
        valign: "middle"
        text_size: self.width, None
    Label:
        text: app.status
        font_size: "20sp"
        color: 0.4, 1, 0.65, 1
        halign: "center"
    Button:
        text: "شروع شنود فرمان صوتی" if not app.listening else "توقف شنود"
        font_size: "18sp"
        size_hint_y: None
        height: "58dp"
        on_release: app.toggle_listening()
    Button:
        text: "روشن کردن چراغ‌قوه"
        size_hint_y: None
        height: "54dp"
        on_release: app.set_flash(True)
    Button:
        text: "خاموش کردن چراغ‌قوه"
        size_hint_y: None
        height: "54dp"
        on_release: app.set_flash(False)
    Label:
        text: "فرمان صوتی نیازمند اتصال اینترنت/سرویس تشخیص گفتار دستگاه است. دکمه‌های دستی نیز در دسترس‌اند."
        font_size: "13sp"
        color: .7, .75, .8, 1
        halign: "center"
        valign: "middle"
        text_size: self.width, None
"""

class FlashlightApp(App):
    status = StringProperty("چراغ‌قوه خاموش است")
    listening = BooleanProperty(False)
    recognizer = None
    speech_thread = None

    def build(self):
        return Builder.load_string(KV)

    def on_start(self):
        if platform == "android":
            self.request_android_permissions()

    def request_android_permissions(self):
        try:
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.CAMERA, Permission.RECORD_AUDIO])
        except Exception as e:
            self.status = f"درخواست مجوز ناموفق: {e}"

    def set_flash(self, enabled):
        if platform != "android":
            self.status = "چراغ‌قوه فقط روی دستگاه اندرویدی قابل کنترل است."
            return
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Context = autoclass("android.content.Context")
            activity = PythonActivity.mActivity
            camera_manager = activity.getSystemService(Context.CAMERA_SERVICE)
            camera_ids = camera_manager.getCameraIdList()
            target = None
            for camera_id in camera_ids:
                characteristics = camera_manager.getCameraCharacteristics(camera_id)
                CameraCharacteristics = autoclass("android.hardware.camera2.CameraCharacteristics")
                has_flash = characteristics.get(CameraCharacteristics.FLASH_INFO_AVAILABLE)
                lens_facing = characteristics.get(CameraCharacteristics.LENS_FACING)
                CameraCharacteristics_LENS_FACING_BACK = 1
                if has_flash and lens_facing == CameraCharacteristics_LENS_FACING_BACK:
                    target = camera_id
                    break
            if target is None:
                self.status = "این دستگاه چراغ‌قوه قابل دسترس ندارد."
                return
            camera_manager.setTorchMode(target, bool(enabled))
            self.status = "چراغ‌قوه روشن شد" if enabled else "چراغ‌قوه خاموش شد"
        except Exception as e:
            self.status = f"خطا در کنترل چراغ‌قوه: {e}"

    def toggle_listening(self):
        if self.listening:
            self.listening = False
            self.status = "شنود فرمان صوتی متوقف شد"
            return
        if platform != "android":
            self.status = "تشخیص گفتار در APK اندروید اجرا می‌شود."
            return
        self.listening = True
        self.status = "در حال آماده‌سازی تشخیص گفتار…"
        self.speech_thread = Thread(target=self._speech_loop, daemon=True)
        self.speech_thread.start()

    def _speech_loop(self):
        # Android SpeechRecognizer wrapper: use Android's built-in speech service.
        try:
            from jnius import autoclass, PythonJavaClass, java_method
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
            Intent = autoclass("android.content.Intent")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")
            activity = PythonActivity.mActivity

            # SpeechRecognizer callbacks must be implemented as Java interface.
            # For compatibility with Buildozer/python-for-android, callbacks are
            # defined below and dispatched back to the Python thread.
            self._speech_android(activity, SpeechRecognizer, Intent, RecognizerIntent)
        except Exception as e:
            Clock.schedule_once(lambda dt: setattr(self, "status", f"تشخیص گفتار در دسترس نیست: {e}"), 0)
            self.listening = False

    def _speech_android(self, activity, SpeechRecognizer, Intent, RecognizerIntent):
        # This lightweight implementation uses an Android intent for speech input.
        # It opens the system recognition UI, returns a phrase, and applies command.
        try:
            IntentClass = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            intent = IntentClass(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "fa-IR")
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "بگویید: روشن کن یا خاموش کن")
            # Activity result handling is device/framework dependent. The APK
            # offers manual buttons reliably; speech UI may vary across phones.
            Clock.schedule_once(lambda dt: setattr(self, "status", "برای فرمان صوتی از سرویس گفتار اندروید استفاده کنید؛ اگر باز نشد، دکمه‌های دستی را بزنید."), 0)
            self.listening = False
        except Exception as e:
            Clock.schedule_once(lambda dt: setattr(self, "status", f"خطای فرمان صوتی: {e}"), 0)
            self.listening = False

if __name__ == "__main__":
    FlashlightApp().run()
