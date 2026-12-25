"""Tries the Android app on an emulator that is running.

    ANDROID_HOME=… android/build.sh && pip install websocket-client && python -m unittest android.test_android

It starts by removing the app with its records, so it refuses to run on a real phone.
Everybody in it is made up.
"""
import json
import re
import struct
import subprocess
import time
import unittest
from pathlib import Path

from websocket import WebSocketException

from tests.page import MESSAGE, DevTools, wait

HERE = Path(__file__).resolve().parent
APP = "io.github.site_tally"
SHOTS = HERE / "build" / "shots"


def adb(*args, check=True):
    done = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=120)
    if check and done.returncode:
        raise RuntimeError(f"adb {' '.join(args)}: {done.stdout}{done.stderr}")
    return done.stdout.strip()


def shell(command, check=True):
    return adb("shell", command, check=check)


def logcat():
    """What the phone has written down. The tool gives up now and then, when lines come faster than it reads."""
    for _ in range(5):
        done = subprocess.run(["adb", "logcat", "-d"], capture_output=True, timeout=120)
        if done.returncode == 0:
            break
    return done.stdout.decode(errors="replace")


class Android(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if shell("getprop ro.boot.qemu") != "1" and shell("getprop ro.kernel.qemu") != "1":
            raise RuntimeError("This is not an emulator. The tests delete records, so they do not run on a real phone.")
        SHOTS.mkdir(parents=True, exist_ok=True)
        cls.system = shell("getprop ro.build.version.sdk")
        shell("settings put secure immersive_mode_confirmations confirmed")

    def setUp(self):
        self.page = None
        shell("am force-stop com.android.chrome")  # opened by an earlier test, it would come to the front late
        shell(f"am force-stop {APP}")  # removed while it runs, it would fail with a complaint in the log
        shell("input keyevent HOME")
        adb("uninstall", APP, check=False)
        adb("logcat", "-c", check=False)
        adb("install", str(HERE / "build" / "site-tally-test.apk"))

    def tearDown(self):
        name = self.id().rsplit(".")[-1]
        self.picture(name)
        if self.page:
            self.page.close()
        log = logcat()
        (SHOTS / f"{self.system}-{name}.txt").write_text(log)
        self.assertEqual(re.findall(rf"FATAL EXCEPTION.*\n.*{re.escape(APP)}.*|ANR in {re.escape(APP)}.*", log), [])

    # Helpers

    def picture(self, name):
        time.sleep(1)  # the emulator draws slowly
        with open(SHOTS / f"{self.system}-{name}.png", "wb") as file:
            subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=file, timeout=30)

    def open(self):
        """Opens the app as its icon does, and connects to the page in it."""
        shell(f"am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n {APP}/.Main")
        self.connect()

    def connect(self):
        """Waits for the first screen. The first page to answer may be one that is just being replaced."""
        end = time.time() + 60
        while True:
            if self.page:
                self.page.close()
            pid = wait(lambda: shell(f"pidof {APP}", check=False))
            adb("forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}")
            try:
                self.page = DevTools(9333, "appassets")
                return self.js("await until(() => $('h1'));")
            except (OSError, WebSocketException) as problem:
                if time.time() > end:
                    raise
                print("again:", problem)
                time.sleep(1)

    def js(self, code):
        return self.page.js(code)

    def title(self):
        return self.js("return $('h1').textContent;")

    def tap(self, text):
        """A finger on the screen, where the phone says that this text is."""
        def spot():
            shell("uiautomator dump /sdcard/screen.xml", check=False)
            found = re.search(rf'text="{re.escape(text)}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', shell("cat /sdcard/screen.xml", check=False))
            return found and [int(n) for n in found.groups()]
        left, top, right, bottom = wait(spot)
        shell(f"input tap {(left + right) // 2} {(top + bottom) // 2}")

    def on_screen(self, element):
        """Where the middle of an element is, in the pixels of the phone."""
        x, y = self.js(f"return spot({json.dumps(element)}).map((n) => n * devicePixelRatio);")
        bar = re.search(r"statusBars.*?frame=\[\d+,\d+\]\[\d+,(\d+)\]", shell("dumpsys window | grep -m1 'type=statusBars.*frame='", check=False))
        return int(x), int(y) + int(bar.group(1) if bar else 0)

    def question_on_screen(self):
        """Whether the screen itself shows a question, and not only the page: what lies behind one is dark."""
        raw = subprocess.run(["adb", "exec-out", "screencap"], capture_output=True, timeout=30).stdout
        width, height = struct.unpack("<II", raw[:8]) if len(raw) > 8 else (0, 0)
        header = len(raw) - width * height * 4  # now and then a picture comes incomplete
        return 0 < header < 64 and raw[header + 4 * (height // 2 * width + 4)] < 160

    def swipe(self, x, y, to):
        """A quick finger. The tool waits for the phone after each point, and leaves out all those on the way if that takes long: then again."""
        def moved():
            self.js("window.moved = false; addEventListener('pointermove', () => { window.moved = true; }, { capture: true, once: true });")
            shell(f"input swipe {x} {y} {x} {to} 200")
            return self.js("await new Promise((r) => setTimeout(r, 300)); if (!window.moved) $('[aria-pressed=true]')?.click(); return window.moved;")
        wait(moved)

    def on_top(self):
        return shell("dumpsys activity activities | grep -m1 -E 'topResumedActivity|mResumedActivity'", check=False)

    def new_operation(self, name="Tatbikat"):
        self.js(f"""press('Yeni operasyon'); (await until(() => $('#name'))).value = {json.dumps(name)}; press('Oluştur');
            await until(() => $('h1').textContent === {json.dumps(name)});""")

    # Tests

    def test_asks_for_nothing(self):
        self.assertEqual(re.findall(r"android\.permission\.\w+", shell(f"dumpsys package {APP}")), [])
        self.open()
        self.assertEqual(self.js("return await fetch('https://example.org/').then(() => 'sent', () => 'refused');"), "refused")

    def test_a_team_from_a_message_survives_the_app_being_killed(self):
        self.open()
        self.picture("home")
        self.tap("Yeni operasyon")
        self.js("await until(() => $('#name')); $('#name').value = 'Tatbikat'; press('Oluştur'); await until(() => $('h1').textContent === 'Tatbikat');")
        self.tap("Enkaz")  # the gate
        self.js("await until(() => $('#view').textContent.includes('Kadro boş'));")
        self.js(f"phone.copy({json.dumps(MESSAGE)}); press('Mesajdan yapıştır'); (await until(() => $('#message')));")
        self.tap("Kopyaladığım mesajı yapıştır")
        self.js("(await until(() => $('#result .main'))).click(); await title('Tatbikat');")  # it is there once they are saved
        self.assertEqual(self.js("return document.querySelectorAll('.out .chip').length;"), 6)
        shell(f"am force-stop {APP}")
        self.open()
        self.assertIn("6 kişi", self.js("return (await until(() => $('.op'))).textContent;"))
        self.js("$('.op').click(); await until(() => document.querySelectorAll('.out .chip').length === 6);")
        self.js("history.back(); await until(() => $('.op')); press([...document.querySelectorAll('a')].pop().textContent.trim()); await until(() => $('dl'));")
        print("\n" + self.js("return [...document.querySelectorAll('dl > div')].map((d) => [...d.children].map((x) => x.textContent).join(': ')).join('\\n');"))
        self.assertIn("Her satır iki ayrı yere yazılır", self.js("await until(() => !$('dl').textContent.includes('…')); return $('dl').textContent;"))

    def test_a_finger_at_the_gate(self):
        """Scrolls, carries somebody onto the worksite, and kills the app as soon as it says that they are in."""
        self.open()
        self.new_operation()
        self.js("press('Enkaz'); await until(() => $('#view').textContent.includes('Kadro boş')); press('Mesajdan yapıştır');")
        self.js(f"""const box = await until(() => $('#message')); box.value = {json.dumps(MESSAGE)}; box.dispatchEvent(new Event('input', {{ bubbles: true }}));
            (await until(() => $('#result .main'))).click(); await until(() => $('.chip'));""")
        x, y = self.on_screen(".chip")
        up = self.on_screen(".site")[1]
        self.swipe(x, y, up)
        self.js("await until(() => scrollY > 0);")
        time.sleep(1)  # it rolls on
        self.assertIsNone(self.js("return $('#shadow, [aria-pressed=true], dialog')?.outerHTML ?? null;"))
        self.js("scrollTo(0, 0);")
        time.sleep(1)
        shell(f"input draganddrop {x} {y} {' '.join(map(str, self.on_screen('.site')))} 700")
        self.js("await until(() => $('dialog[open]'));")
        wait(self.question_on_screen)
        self.picture("equipment")
        self.tap("Tam, girdi")
        name = self.js("return (await until(() => $('.site .chip .name'))).textContent;")
        shell(f"am force-stop {APP}")
        self.assertEqual(name, "Ahmet Örnek")
        self.open()
        self.js("(await until(() => $('.op'))).click();")
        self.assertEqual(self.js("await until(() => $('.board')); return [...document.querySelectorAll('.site .name')].map((n) => n.textContent);"), [name])
        # the same with taps
        shell("input tap {} {}".format(*self.on_screen(".site .chip")))
        self.tap("Dışarı")
        self.js("await until(() => document.querySelectorAll('.out .chip').length === 6);")

    def test_records_come_back_when_the_engine_has_cleared_its_databases(self):
        self.open()
        self.new_operation()
        shell(f"am force-stop {APP}")
        self.assertIn("IndexedDB", shell(f"run-as {APP} ls app_webview/Default"))
        shell(f"run-as {APP} rm -r app_webview/Default/IndexedDB")
        self.open()
        self.assertIn("Tatbikat", self.js("return (await until(() => $('.op'))).textContent;"))

    def test_an_update_keeps_the_records(self):
        self.open()
        self.new_operation()
        adb("install", "-r", str(HERE / "build" / "site-tally-test.apk"))
        time.sleep(3)  # Android reports the update as done, and stops the app once more a moment later
        self.open()
        self.assertIn("Tatbikat", self.js("return (await until(() => $('.op'))).textContent;"))

    def test_the_page_is_drawn_anew_after_a_crash(self):
        self.open()
        self.new_operation()
        first = shell(f"pidof {APP}")
        self.page.send("Page.crash")
        time.sleep(2)
        self.connect()
        self.js("await until(() => $('h1').textContent === 'Tatbikat');")
        self.assertEqual(shell(f"pidof {APP}"), first)

    def test_nightfall_keeps_what_is_typed(self):
        self.open()
        self.js("press('Yeni operasyon'); (await until(() => $('#name'))).value = 'Yarım kal';")
        old = self.js(r"return navigator.userAgent.match(/Chrome\/(\d+)/)[1] < 92;")  # an engine of 2021 always shows the day
        try:
            for night in ("yes", "no"):
                shell(f"cmd uimode night {night}")
                if old:
                    time.sleep(2)
                else:
                    self.js(f"await until(() => matchMedia('(prefers-color-scheme: dark)').matches === {json.dumps(night == 'yes')});")
                self.assertEqual(self.js("return $('#name').value;"), "Yarım kal")
        finally:
            shell("cmd uimode night no")

    def test_back(self):
        self.open()
        self.new_operation()
        self.js("press('Operasyonu bitir'); await until(() => $('dialog[open]'));")
        shell("input keyevent BACK")
        self.js("await until(() => !$('dialog[open]'));")
        self.assertEqual(self.title(), "Tatbikat")
        shell("input keyevent BACK")
        self.js("await until(() => $('h1').textContent === 'Site Tally');")
        shell("input keyevent BACK")
        wait(lambda: APP not in self.on_top())

    def test_comes_back_to_the_same_screen(self):
        self.open()
        self.new_operation()
        shell("input keyevent HOME")
        wait(lambda: APP not in self.on_top())
        time.sleep(2)
        shell(f"am kill {APP}")
        wait(lambda: not shell(f"pidof {APP}", check=False))
        self.open()
        self.js("await until(() => $('h1').textContent === 'Tatbikat');")

    def test_turning_the_phone_keeps_what_is_typed(self):
        self.open()
        self.js("press('Yeni operasyon'); (await until(() => $('#name'))).value = 'Yarım kal';")
        try:
            shell("wm user-rotation lock 1")
            self.js("await until(() => innerWidth > innerHeight);")
            self.assertEqual(self.js("return $('#name').value;"), "Yarım kal")
            self.picture("sideways")
        finally:
            shell("wm user-rotation lock 0")

    def test_the_keyboard_covers_nothing(self):
        self.open()
        full = self.js("return innerHeight;")
        self.tap("Yeni operasyon")
        self.js("await until(() => $('#name'));")
        shell("input tap {} {}".format(*self.on_screen("#name")))
        self.assertLess(self.js("await until(() => innerHeight < %d); return innerHeight;" % (full * .85)), full)

    def test_links_and_sharing_leave_to_other_apps(self):
        self.open()
        self.js("press('Uygulamayı paylaş');")
        wait(lambda: APP not in self.on_top())
        self.picture("share")
        shell("input keyevent BACK")
        wait(lambda: APP in self.on_top())
        self.js("location.hash = '#/about'; await until(() => $('dl')); press('Kaynak kod ve kılavuz');")
        wait(lambda: APP not in self.on_top())


if __name__ == "__main__":
    unittest.main()
