"""Tries the installed app for computers: the one from the installer on Windows, the Flatpak on Linux.

    ERASE=yes python -m unittest desktop.test_desktop

It deletes the records of the app, so it asks for ERASE=yes. Needs websocket-client on Windows,
and WebKitWebDriver on Linux. Everybody in it is made up.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

from tests.page import HELP, MESSAGE, DevTools, wait

HERE = Path(__file__).resolve().parent
APP = "io.github.site-tally"
SHOTS = HERE / "build" / "shots"


class Windows:
    folder = Path(os.environ.get("LOCALAPPDATA", "."))
    program = folder / "Site Tally" / "site-tally.exe"
    licences = program.with_name("licences.txt")
    data = folder / APP
    file = data / "records.jsonl"
    databases = data / "EBWebView" / "Default" / "IndexedDB"
    # Where the engine, WebView2, looks for more arguments for this program: here, a port for the tests. An
    # administrator's program, as on GitHub, listens to the settings of the whole computer only.
    setting = [r"HKLM\Software\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments", "/v", "site-tally.exe", "/f"]

    def start(self):
        subprocess.run(["reg", "add", *self.setting, "/d", "--remote-debugging-port=9333"], check=True, capture_output=True)
        self.process = subprocess.Popen([self.program])
        self.page = DevTools(9333, "tauri.localhost")

    def js(self, code):
        return self.page.js(code)

    def click(self, link):
        self.js(f"press({json.dumps(link)});")

    def picture(self, file):
        file.write_bytes(base64.b64decode(self.page.call("Page.captureScreenshot")["data"]))

    def drag(self, start, end):
        for kind, (x, y), held in (("Moved", start, 0), ("Pressed", start, 1), ("Moved", end, 1), ("Released", end, 0)):
            self.page.call("Input.dispatchMouseEvent", type=f"mouse{kind}", x=x, y=y, button="left" if kind != "Moved" or held else "none", buttons=held, clickCount=1)

    def again(self):
        return subprocess.run([self.program], timeout=30).returncode

    def kill(self):
        subprocess.run(["reg", "delete", *self.setting], capture_output=True)
        subprocess.run(["taskkill", "/F", "/T", "/IM", "site-tally.exe"], capture_output=True)
        self.process.wait(30)
        time.sleep(1)  # the engine's own programs let go of their files

    def opened(self):
        """Addresses the browser was started with."""
        return subprocess.run(["powershell", "-Command", "Get-CimInstance Win32_Process | ForEach-Object CommandLine"], capture_output=True, text=True).stdout


class Linux:
    data = Path.home() / ".var" / "app" / APP
    file = data / "data" / APP / "records.jsonl"
    databases = data / "data" / APP / "databases"

    def __init__(self):
        place = subprocess.run(["flatpak", "info", "--show-location", APP], check=True, capture_output=True, text=True).stdout.strip()
        self.licences = Path(place) / "files" / "share" / "licenses" / APP / "licences.txt"
        self.fake = Path(tempfile.mkdtemp())
        # The network is only for the test driver, which reaches the page through a port. The app itself has none (flatpak/pack.sh).
        run = f"""flatpak run --share=network --filesystem={self.fake} --env=PATH={self.fake}:/app/bin:/usr/bin \\
            --env=TAURI_WEBVIEW_AUTOMATION="$TAURI_WEBVIEW_AUTOMATION" --env=WEBKIT_INSPECTOR_SERVER="$WEBKIT_INSPECTOR_SERVER" {APP}"""
        for name, text in (("app", f"#!/bin/sh\nexec {run}\n"), ("xdg-open", f'#!/bin/sh\necho "$1" >> {self.fake}/opened\n')):
            (self.fake / name).write_text(text)
            (self.fake / name).chmod(0o755)

    def ask(self, path, post=False, **body):
        request = urllib.request.Request(f"http://127.0.0.1:4444{path}", json.dumps(body).encode() if body or post else None, {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=60) as answer:
            return json.load(answer)["value"]

    def start(self):
        self.driver = subprocess.Popen(["WebKitWebDriver", "--port=4444"], env={**os.environ, "TAURI_WEBVIEW_AUTOMATION": "true"})
        wait(self.ready)
        session = self.ask("/session", capabilities={"alwaysMatch": {"webkitgtk:browserOptions": {"binary": str(self.fake / "app"), "args": []}}})
        self.session = f"/session/{session['sessionId']}"
        self.ask(self.session + "/timeouts", script=30000)

    def ready(self):
        try:
            return self.ask("/status")["ready"]
        except OSError:
            return False

    def js(self, code):
        value = self.ask(self.session + "/execute/async", args=[], script=f"""const done = arguments[arguments.length - 1];
            (async () => {{ {HELP} {code} }})().then((value) => done({{ value }}), (error) => done({{ error: String(error) }}));""")
        if "error" in value:
            raise AssertionError(value["error"])
        return value.get("value")

    def click(self, link):
        """A real click: the engine opens no window for a script."""
        found = self.ask(self.session + "/element", using="link text", value=link)
        self.ask(f"{self.session}/element/{next(iter(found.values()))}/click", post=True)

    def drag(self, start, end):
        def to(x, y):
            return {"type": "pointerMove", "duration": 200, "x": int(x), "y": int(y), "origin": "viewport"}
        steps = [to(*start), {"type": "pointerDown", "button": 0}, to(*end), {"type": "pointerUp", "button": 0}]
        self.ask(self.session + "/actions", actions=[{"type": "pointer", "id": "mouse", "parameters": {"pointerType": "mouse"}, "actions": steps}])

    def picture(self, file):
        """What the window shows. It comes a moment after the page, but it has to come: an empty one is under 5 KB."""
        def shown():
            png = base64.b64decode(self.ask(self.session + "/screenshot"))
            return len(png) > 10_000 and png
        file.write_bytes(wait(shown))

    def again(self):
        return subprocess.run(["flatpak", "run", APP], timeout=30).returncode

    def running(self):
        return APP in subprocess.run(["flatpak", "ps", "--columns=application"], capture_output=True, text=True).stdout

    def kill(self):
        subprocess.run(["flatpak", "kill", APP], capture_output=True)
        wait(lambda: not self.running())
        self.driver.kill()
        self.driver.wait()

    def opened(self):
        file = self.fake / "opened"
        return file.read_text() if file.exists() else ""


@unittest.skipUnless(os.environ.get("ERASE") == "yes", "It would delete the records on this computer: ERASE=yes")
class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SHOTS.mkdir(parents=True, exist_ok=True)

    def setUp(self):
        self.app = Windows() if sys.platform == "win32" else Linux()
        shutil.rmtree(self.app.data, ignore_errors=True)
        self.open()

    def tearDown(self):
        self.app.picture(SHOTS / f"{sys.platform}-{self.id().rsplit('.')[-1]}.png")
        self.app.kill()

    def open(self):
        self.app.start()
        wait(lambda: self.js("return Boolean(await until(() => $('h1')));"))  # the first try may meet a page that is still loading

    def js(self, code):
        return self.app.js(code)

    def new_operation(self):
        self.js("press('Yeni operasyon'); (await until(() => $('#name'))).value = 'Tatbikat'; press('Oluştur'); await title('Tatbikat');")

    def test_the_gate_log_survives_the_app_being_killed(self):
        self.new_operation()
        self.js(f"""press('Enkaz'); await until(() => $('#view').textContent.includes('Kadro boş')); press('Mesajdan yapıştır'); const box = await until(() => $('#message')); box.value = {json.dumps(MESSAGE)};
            box.dispatchEvent(new Event('input', {{ bubbles: true }})); (await until(() => $('#result .main'))).click(); await title('Tatbikat');""")  # it is there once they are saved
        self.assertEqual(self.js("return document.querySelectorAll('.out .chip').length;"), 6)
        self.app.drag(self.js("return spot('.chip');"), self.js("return spot('.site');"))
        self.js("await until(() => $('dialog[open]')); press('Tam, girdi'); await until(() => $('.site .chip'));")
        self.app.kill()  # as soon as it says that somebody is in
        self.open()
        self.assertIn("6 kişi", self.js("return (await until(() => $('.op'))).textContent;"))
        self.assertEqual(self.js("$('.op').click(); await until(() => $('.board')); return [...document.querySelectorAll('.site .name')].map((n) => n.textContent);"), ["Ahmet Örnek"])
        self.app.picture(SHOTS / f"{sys.platform}-board.png")
        facts = self.js("""location.hash = '#/about'; await until(() => $('dl') && !$('dl').textContent.includes('…'));
            return [...document.querySelectorAll('dl > div')].map((d) => [...d.children].map((x) => x.textContent).join(': ')).join('\\n');""")
        print("\n" + facts)
        self.assertIn("Bilgisayar uygulaması", facts)
        self.assertIn("Her satır iki ayrı yere yazılır", facts)

    def test_either_copy_brings_back_the_other(self):
        self.new_operation()
        for lost in (self.app.databases, self.app.file):
            with self.subTest(lost.name):
                self.app.kill()
                self.assertTrue(lost.exists())
                if lost.is_dir():
                    shutil.rmtree(lost)
                else:
                    lost.unlink()
                self.open()
                self.assertIn("Tatbikat", self.js("return (await until(() => $('.op'))).textContent;"))
                self.assertIn("Tatbikat", self.app.file.read_text(encoding="utf-8"))

    @unittest.skipUnless(sys.platform == "win32", "Flatpak keeps the records of an app apart from the app")
    def test_an_update_keeps_the_records(self):
        self.new_operation()
        self.app.kill()
        installer = next((HERE / "target" / "release" / "bundle" / "nsis").glob("*-setup.exe"))
        subprocess.run([installer, "/S"], check=True, timeout=120)
        self.open()
        self.assertIn("Tatbikat", self.js("return (await until(() => $('.op'))).textContent;"))

    def test_the_licences_of_its_parts_go_along(self):
        text = self.app.licences.read_text(encoding="utf-8")
        self.assertRegex(text, r"\ntauri 2\.")
        self.assertEqual("Microsoft WebView2 loader" in text, sys.platform == "win32")

    def test_only_one_window(self):
        self.new_operation()
        self.assertEqual(self.app.again(), 0)
        self.assertEqual(self.js("return $('h1').textContent;"), "Tatbikat")

    def test_nothing_leaves_and_links_open_in_the_browser(self):
        self.assertEqual(self.js("return await fetch('https://example.org/').then(() => 'sent', () => 'refused');"), "refused")
        before = self.js("location.hash = '#/about'; await until(() => $('dl')); return location.href;")
        self.app.click("Kaynak kod ve kılavuz")
        wait(lambda: "https://github.com/site-tally/site-tally.github.io" in self.app.opened())
        self.assertEqual(self.js("return location.href;"), before)


if __name__ == "__main__":
    unittest.main()
