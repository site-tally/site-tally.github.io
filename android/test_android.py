"""Tries the Android app on an emulator that is running.

    ANDROID_HOME=… android/build.sh && pip install websocket-client && python -m unittest discover android

It starts by removing the app with its records, so it refuses to run on a real phone.
Everybody in it is made up.
"""
import json
import re
import subprocess
import time
import unittest
import urllib.request
from pathlib import Path

import websocket

HERE = Path(__file__).resolve().parent
APP = "io.github.site_tally"
SHOTS = HERE / "build" / "shots"
MESSAGE = """Kurtarma:
1- Ahmet Örnek
2- Berk Örnek 0500 000 00 00
Arama: Ceren Örnek, Deniz Örnek
Elif Örnek - Medikal
İpek Örnek (misafir) - Örnek Belediyesi"""
HELP = """const until = async (what) => { for (let i = 0; i < 400; i++) { const v = what(); if (v) return v; await new Promise((r) => setTimeout(r, 25)); }
    throw new Error('did not happen: ' + what); };
  const $ = (q) => document.querySelector(q);
  const press = (text) => [...document.querySelectorAll('button, a')].find((e) => e.textContent.trim() === text).click();
"""


def adb(*args, check=True):
    done = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=120)
    if check and done.returncode:
        raise RuntimeError(f"adb {' '.join(args)}: {done.stdout}{done.stderr}")
    return done.stdout.strip()


def shell(command, check=True):
    return adb("shell", command, check=check)


def wait(what, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        value = what()
        if value:
            return value
        time.sleep(.3)
    raise AssertionError(f"did not happen within {seconds} s")


class Android(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if shell("getprop ro.boot.qemu") != "1" and shell("getprop ro.kernel.qemu") != "1":
            raise RuntimeError("This is not an emulator. The tests delete records, so they do not run on a real phone.")
        SHOTS.mkdir(parents=True, exist_ok=True)
        shell("settings put secure immersive_mode_confirmations confirmed")
        shell("settings put system accelerometer_rotation 0")

    def setUp(self):
        self.page = None
        adb("uninstall", APP, check=False)
        adb("install", str(HERE / "build" / "site-tally-test.apk"))

    def tearDown(self):
        self.picture(self.id().rsplit(".")[-1])
        if self.page:
            self.page.close()

    # Helpers

    def picture(self, name):
        with open(SHOTS / f"{shell('getprop ro.build.version.sdk')}-{name}.png", "wb") as file:
            subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=file, timeout=30)

    def open(self):
        """Opens the app as its icon does, and connects to the page in it."""
        shell(f"am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n {APP}/.Main")
        self.connect()

    def connect(self):
        if self.page:
            self.page.close()
        pid = wait(lambda: shell(f"pidof {APP}", check=False))
        adb("forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}")

        def address():
            try:
                pages = json.load(urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=5))
            except OSError:
                return None
            return next((p["webSocketDebuggerUrl"] for p in pages if p["type"] == "page" and "appassets" in p["url"]), None)

        self.page = websocket.create_connection(wait(address), suppress_origin=True, timeout=30)
        self.js("await until(() => $('h1'));")

    def js(self, code):
        """Runs code in the page and gives back what it returns."""
        self.page.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {
            "expression": f"(async () => {{ {HELP} {code} }})()", "awaitPromise": True, "returnByValue": True, "userGesture": True}}))
        while (answer := json.loads(self.page.recv())).get("id") != 1:
            pass
        result = answer["result"]
        if "exceptionDetails" in result:
            raise AssertionError(result["exceptionDetails"]["exception"].get("description"))
        return result["result"].get("value")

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
        self.js(f"phone.copy({json.dumps(MESSAGE)}); press('Mesajdan yapıştır'); (await until(() => $('#message')));")
        self.tap("Kopyaladığım mesajı yapıştır")
        self.js("(await until(() => $('#result .main'))).click(); await until(() => $('.part .count')?.textContent === '6 kişi');")
        shell(f"am force-stop {APP}")
        self.open()
        self.assertIn("6 kişi", self.js("return (await until(() => $('.op'))).textContent;"))
        self.js("$('.op').click(); await until(() => $('.part .count')?.textContent === '6 kişi');")
        self.js("history.back(); await until(() => $('.op')); press([...document.querySelectorAll('a')].at(-1).textContent.trim()); await until(() => $('dl'));")
        print("\n" + self.js("return [...document.querySelectorAll('dl > div')].map((d) => [...d.children].map((x) => x.textContent).join(': ')).join('\\n');"))
        print("persisted:", self.js("return await navigator.storage.persisted();"), "| asked:", self.js("return await navigator.storage.persist();"),
              "| estimate:", self.js("const e = await navigator.storage.estimate(); return `${e.usage} of ${e.quota}`;"))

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
            shell("settings put system user_rotation 1")
            self.js("await until(() => innerWidth > innerHeight);")
            self.assertEqual(self.js("return $('#name').value;"), "Yarım kal")
            self.picture("sideways")
        finally:
            shell("settings put system user_rotation 0")

    def test_the_keyboard_covers_nothing(self):
        self.open()
        full = self.js("return innerHeight;")
        self.tap("Yeni operasyon")
        self.js("await until(() => $('#name'));")
        box = self.js("const r = $('#name').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2].map((n) => n * devicePixelRatio);")
        top = int(re.search(r"statusBars.*?frame=\[\d+,\d+\]\[\d+,(\d+)\]", shell("dumpsys window | grep -m1 'type=statusBars.*frame='", check=False) or "statusBars frame=[0,0][0,0]").group(1))
        shell(f"input tap {int(box[0])} {int(box[1]) + top}")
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
