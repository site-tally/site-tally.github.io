"""Tests of the app in a real browser, through Playwright.

Run from the repository:  python -m unittest discover tests
BROWSER=webkit (the engine of Safari) or BROWSER=firefox runs what works there too.
Everybody in these tests is made up.
"""
import functools
import http.server
import json
import os
import random
import re
import signal
import tempfile
import threading
import unittest
from pathlib import Path

from playwright.sync_api import Error, expect, sync_playwright

BROWSER = os.environ.get("BROWSER", "chromium")
only_chromium = unittest.skipUnless(BROWSER == "chromium", "needs Chromium")
ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
PHONE = {"viewport": {"width": 393, "height": 760}, "device_scale_factor": 2, "has_touch": True,
         "locale": "tr-TR", "timezone_id": "Europe/Istanbul", **({} if BROWSER == "firefox" else {"is_mobile": True})}
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/26.0 Mobile/15E148 Safari/604.1")
ANDROID = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36 Edg/151.0.0.0"
LINUX = "Mozilla/5.0 (X11; Linux x86_64; rv:148.0) Gecko/20100101 Firefox/148.0"
MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15"
CHROMEBOOK = "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
# A setting for the keyboards of Android phones. WebKit says that it does not know it, and goes on.
HARMLESS = 'Viewport argument key "interactive-widget" not recognized and ignored.'
PATIENCE = 15000  # ms: now and then the disk of a busy machine takes seconds to create a database
expect.set_options(timeout=PATIENCE)
MESSAGE = """[13:05, 23.12.2026] Gönderen: Arkadaşlar yarınki tatbikat kadrosu:
*Kurtarma (3):*
1- Ahmet Örnek
2- Berk Örnek 0500 000 00 00
3) Cem Örnek (lider)

Arama: Ceren Örnek, Deniz Örnek
Elif Örnek - Medikal
Gül Örnek - Arama Kurtarma
Hakan Örnek
İpek Örnek (misafir) - Örnek Belediyesi
Saat 09:00 toplanma"""


class Server(http.server.ThreadingHTTPServer):
    """Serves the app as a web host would, with a build number, and can misbehave."""
    daemon_threads = True

    def __init__(self, port=0, folder="/fork/", build="test-1"):
        self.folder, self.build = folder, build
        self.changed = {}  # path → other contents, or None for an error
        super().__init__(("127.0.0.1", port), functools.partial(Handler, directory=str(APP)))
        self.port = self.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}{folder}"
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, request, client_address):
        pass  # a browser that was closed in the middle of a download

    def stop(self):
        self.shutdown()
        self.server_close()


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if not self.path.startswith(self.server.folder):
            return self.send_error(404)
        path = self.path.removeprefix(self.server.folder).split("?")[0] or "index.html"
        body = self.server.changed.get(path, (APP / path).read_bytes() if (APP / path).is_file() else None)
        if body is None:
            return self.send_error(500)
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.end_headers()
        return self.wfile.write(body.replace(b"__BUILD__", self.server.build.encode()))

    def log_message(self, *args):
        pass


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Server()
        cls.playwright = sync_playwright().start()
        cls.browser = getattr(cls.playwright, BROWSER).launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.stop()

    def setUp(self):
        self.problems, self.requests = [], []

    def tearDown(self):
        self.assertEqual(self.problems, [])

    def device(self, tab=False, **options):
        """A new, empty device, with the app already installed unless it is to be a browser tab."""
        context = self.browser.new_context(**{**PHONE, **options})
        if not tab:
            context.add_init_script("""(() => { const real = window.matchMedia.bind(window);
              window.matchMedia = (query) => query === '(display-mode: standalone)' ? { matches: true } : real(query); })()""")
        self.addCleanup(context.close)
        context.set_default_timeout(PATIENCE)
        context.on("weberror", lambda e: self.problems.append(str(e.error)))
        context.on("console", lambda m: self.problems.append(m.text) if m.type in ("error", "warning") and m.text != HARMLESS else None)
        context.on("request", lambda r: self.requests.append(r.url))
        return context

    def show(self, context, address="", url=None):
        page = context.new_page()
        page.goto((url or self.server.url) + address)
        page.wait_for_selector("h1")
        return page

    def open(self, address="", **options):
        return self.show(self.device(**options), address)

    # What a user does

    def press(self, page, name, role="button", exact=True):
        page.get_by_role(role, name=name, exact=exact).click()

    def title(self, page, text):
        expect(page.get_by_role("heading", level=1)).to_have_text(text)

    def new_operation(self, page, name="Tatbikat", gate="Enkaz"):
        self.press(page, "Yeni operasyon", "link")
        page.fill("#name", name)
        self.press(page, "Oluştur")
        self.title(page, name)
        self.press(page, gate)
        expect(page.locator("#view")).to_contain_text("Kadro boş")

    def add(self, page, name, role="Kurtarma"):
        page.fill("#name", name)
        page.get_by_role("radio", name=role).check()
        self.press(page, "Ekle")
        expect(page.locator(".added")).to_contain_text(f"{name} eklendi")

    def paste(self, page, text):
        self.press(page, "Mesajdan yapıştır", "link")
        page.fill("#message", text)

    def answer(self, page, name):
        page.get_by_role("dialog").get_by_role("button", name=name, exact=True).click()

    def to_team(self, page):
        page.get_by_role("link", name=re.compile(r"^Kadro \d+$")).click()
        self.title(page, "Kadro")

    def roster(self, page):
        """The team list as it is on its screen: {role: [names]}."""
        self.to_team(page)
        found = page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('h3')].map((h) =>
          [h.firstChild.textContent, [...h.nextElementSibling.querySelectorAll('.name')].map((n) => n.firstChild.textContent)]))""")
        self.press(page, "Geri")
        expect(page.locator(".board, .card")).not_to_have_count(0)
        return found

    def js(self, page, module, body, arg=None):
        return page.evaluate(f"async (arg) => {{ const m = await import('./js/{module}.js'); {body} }}", arg)

    def stored(self, page):
        """What the database holds, read apart from the app's own copy."""
        return self.js(page, "db", "return m.readAll()")


class Message(AppTest):
    """Reading the team list out of a message."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page = cls.browser.new_page()
        cls.page.goto(cls.server.url)

    def read(self, text):
        found = self.js(self.page, "roster", "return m.readList(arg)", text)
        people = [(p["name"], p["role"], *([p["org"]] if p["org"] else [])) for p in found["people"]]
        return people, found["skipped"]

    def test_a_whole_message(self):
        people, skipped = self.read(MESSAGE)
        self.assertEqual(people, [
            ("Ahmet Örnek", "rescue"), ("Berk Örnek", "rescue"), ("Cem Örnek", "management"), ("Ceren Örnek", "search"),
            ("Deniz Örnek", "search"), ("Elif Örnek", "medical"), ("Gül Örnek", None), ("Hakan Örnek", None),
            ("İpek Örnek", "guest", "Örnek Belediyesi")])
        self.assertEqual(skipped, ["Arkadaşlar yarınki tatbikat kadrosu:", "Saat 09:00 toplanma"])

    def test_one_person(self):
        for text, name, role in [
            ("Ahmet Örnek", "Ahmet Örnek", None),
            ("AHMET ÖRNEK KURTARMA", "AHMET ÖRNEK", "rescue"),
            ("Ahmet Örnek kurtarmacı", "Ahmet Örnek", "rescue"),
            ("Kurtarma Ahmet Örnek", "Ahmet Örnek", "rescue"),
            ("Ahmet Örnek – Arama Ekibi", "Ahmet Örnek", "search"),
            ("Ahmet Örnek-Lojistik", "Ahmet Örnek", "logistics"),
            ("Ahmet Örnek/Medikal", "Ahmet Örnek", "medical"),
            ("Ahmet Örnek\tLOJİSTİK", "Ahmet Örnek", "logistics"),
            ("Ahmet Örnek, Medikal", "Ahmet Örnek", "medical"),
            ("Ahmet Örnek: hemşire", "Ahmet Örnek", "medical"),
            ("Ahmet Örnek [Ekip Lideri]", "Ahmet Örnek", "management"),
            ("Kurtarma - Ahmet Örnek", "Ahmet Örnek", "rescue"),
            ("Ahmet Örnek ekip lideri", "Ahmet Örnek", "management"),
            ("Ekip lideri Ahmet Örnek", "Ahmet Örnek", "management"),
            ("Ahmet Örnek arama kurtarma uzmanı", "Ahmet Örnek", None),
            ("Ahmet arama", "Ahmet", "search"),
            ("Ahmet arama kurtarma", "Ahmet", None),
            ("Kurtarma ekip lideri: Ahmet Örnek", "Ahmet Örnek", "rescue"),
            ("Güvenlik sorumlusu: Ahmet Örnek", "Ahmet Örnek", "management"),
            ("Ahmet Örnek - Arama/Kurtarma", "Ahmet Örnek", None),
            ("Ahmet Örnek-Deneme - Arama", "Ahmet Örnek-Deneme", "search"),
            ("Ahmet Örnek-Deneme", "Ahmet Örnek-Deneme", None),
            ("Ahmet Sağlık", "Ahmet Sağlık", None),
            ("Ayşe Nur Konuk", "Ayşe Nur Konuk", None),
            ("Dr. Ahmet Örnek", "Dr. Ahmet Örnek", None),
            ("ahmet örnek", "ahmet örnek", None),
            ("Misafir 1", "Misafir 1", "guest"),
            ("• 👷 *Ahmet Örnek* ✅", "Ahmet Örnek", None),
            ("1️⃣ Ahmet Örnek", "Ahmet Örnek", None),
            ("12. Ahmet Örnek (Medikal) +90 500 000 00 00", "Ahmet Örnek", "medical"),
            ("[24.12 13:05] Gönderen: Ahmet Örnek", "Ahmet Örnek", None),
            ("24.12.2026 13:05 - Gönderen: Ahmet Örnek", "Ahmet Örnek", None),
            ("Mary-Jane O'Neil - Medic", "Mary-Jane O'Neil", "medical"),
            ("Rescue team: Mary Sample", "Mary Sample", "rescue"),
        ]:
            with self.subTest(text):
                self.assertEqual(self.read(text), ([(name, role)], []))

    def test_guests_keep_their_organisation(self):
        for text in ("Ali Örnek - Misafir - Örnek Haber", "Ali Örnek (misafir) - Örnek Haber", "Misafir: Ali Örnek (Örnek Haber)"):
            with self.subTest(text):
                self.assertEqual(self.read(text), ([("Ali Örnek", "guest", "Örnek Haber")], []))
        self.assertEqual(self.read("Misafir 2 - Örnek Haber"), ([("Misafir 2", "guest", "Örnek Haber")], []))

    def test_headings(self):
        for heading, role in [
            ("Kurtarma", "rescue"), ("KURTARMA:", "rescue"), ("Kurtarma ekibi (2)", "rescue"), ("Kurtarma 2:", "rescue"),
            ("Kurtarma 2", "rescue"), ("Kurtarma - 2 kişi", "rescue"), ("*Kurtarmacılar*", "rescue"), ("Sağlıkçılar:", "medical"),
            ("Misafirler", "guest"), ("Arama Kurtarma:", None), ("Arama - Kurtarma", None), ("Ekip 1:", None),
            ("Enkaz A ekibi:", None), ("Logistics team:", "logistics"),
        ]:
            with self.subTest(heading):
                people, _ = self.read(f"Arama:\nCeren Örnek\n{heading}\nAhmet Örnek\nBerk Örnek\n\nDeniz Örnek")
                self.assertEqual(people, [("Ceren Örnek", "search"), ("Ahmet Örnek", role), ("Berk Örnek", role), ("Deniz Örnek", None)])
        both = [("Ceren Örnek", "search"), ("Deniz Örnek", "search")]
        # neither an empty line right after the heading nor a telephone number ends the group
        self.assertEqual(self.read("Arama\n\nCeren Örnek\nDeniz Örnek")[0], both)
        self.assertEqual(self.read("Arama\nCeren Örnek\n0500 000 00 00\nDeniz Örnek")[0], both)

    def test_several_on_a_line(self):
        self.assertEqual(self.read("Arama - Ahmet Örnek, Berk Örnek ve Cem Örnek (doktor)"),
                         ([("Ahmet Örnek", "search"), ("Berk Örnek", "search"), ("Cem Örnek", "medical")], []))

    def test_nobody_drops_out_unseen(self):
        """Every name is either in the list or in the part that says it was not read."""
        names = ["Ahmet Örnek", "Berk Örnek", "Cem Örnek"]
        for shape in ("{} 34", "{} (A rh+)", "Şoför: {}", "Kamp sorumlusu: {}", "{} - şoför", "{}; 12.05.1990",
                      "{} saat 9 da gelecek", "Tel: 0500 000 00 00 {}", "{} = Kurtarma", "{} @ Örnek", "<{}>", '"{}"', "{}...",
                      "{}\u00a0", "- [ ] {}", "{} 😀 ok", "Kurtarma, {}"):
            with self.subTest(shape):
                people, skipped = self.read("\n".join(shape.format(n) for n in names))
                everything = " | ".join([p[0] for p in people] + skipped)
                for name in names:
                    self.assertIn(name, everything)
        self.assertEqual(self.read("Yarın sabah görüşürüz"), ([], ["Yarın sabah görüşürüz"]))
        self.assertEqual(self.read(" \n\n"), ([], []))

    def test_numbers_are_not_kept(self):
        people, skipped = self.read("Ahmet Örnek 0500 000 00 00\nBerk Örnek, 11111111110\nCem Örnek 01.01.1990\n+90 (500) 000-00-00")
        self.assertEqual(people, [("Ahmet Örnek", None), ("Berk Örnek", None), ("Cem Örnek", None)])
        self.assertEqual(skipped, [])

    def test_same_name(self):
        def same(a, b):
            return self.js(self.page, "roster", "return m.fold(arg[0]) === m.fold(arg[1])", [a, b])
        self.assertTrue(same("AYŞE  ILGAZ", "Ayşe Ilgaz "))
        self.assertTrue(same("İpek Çağrı", "ipek cagri"))
        self.assertFalse(same("Ayşe Ilgaz", "Ayşe Ilgın"))


class Screens(AppTest):
    def test_operation_and_team(self):
        page = self.open()
        self.press(page, "Yeni operasyon", "link")
        self.assertRegex(page.input_value("#name"), r"^\d+ \w+ $")  # the date, ready to be continued
        page.keyboard.type("İstanbul")
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", level=1)).to_contain_text("İstanbul")
        self.press(page, "BoO")
        expect(page.locator("#view")).to_contain_text("Kadro boş")
        self.press(page, "Kişi ekle", "link")
        self.add(page, "Berk Örnek")
        page.fill("#name", "  Ahmet   Örnek ")
        page.keyboard.press("Enter")  # the role stays for the next person
        expect(page.locator(".added")).to_have_text("Ahmet Örnek eklendi. Kadroda 2 kişi var.")
        self.add(page, "Çiğdem Örnek", "Medikal")
        page.get_by_role("radio", name="Misafir").check()
        page.fill("#org", "Örnek Belediyesi")
        self.add(page, "Ömer Örnek", "Misafir")
        self.press(page, "Bitti")
        expect(page.locator(".chip")).to_have_count(4)
        self.assertEqual(self.roster(page), {"Kurtarma": ["Ahmet Örnek", "Berk Örnek"], "Medikal": ["Çiğdem Örnek"], "Misafir": ["Ömer Örnek"]})
        self.to_team(page)
        expect(page.locator(".part")).to_contain_text("4 kişi")
        expect(page.locator("#view")).to_contain_text("Örnek Belediyesi")

    def test_what_is_missing_is_said(self):
        page = self.open()
        self.press(page, "Yeni operasyon", "link")
        page.fill("#name", "  ")
        self.press(page, "Oluştur")
        expect(page.locator("#name-error")).to_have_text("Operasyona bir ad verin.")
        page.fill("#name", "Tatbikat")
        self.press(page, "Oluştur")
        self.press(page, "Enkaz")
        self.press(page, "Kişi ekle", "link")
        self.press(page, "Ekle")
        expect(page.locator("#name-error")).to_have_text("Ad soyad yazın.")
        expect(page.locator("#role-error")).to_have_text("Görevini seçin.")
        self.add(page, "Ahmet Örnek", "Arama")
        page.fill("#name", "AHMET ORNEK")
        self.press(page, "Ekle")
        expect(page.locator("#name-error")).to_contain_text("Ahmet Örnek zaten kadroda (Arama)")
        self.assertEqual(len([e for e in self.stored(page) if e["kind"] == "person.add"]), 1)

    def test_change_and_remove_a_person(self):
        page = self.open()
        self.new_operation(page)
        self.press(page, "Kişi ekle", "link")
        for name in ("Ahmet Örnek", "Berk Örnek"):
            self.add(page, name)
        self.press(page, "Bitti")
        self.to_team(page)
        self.press(page, "Ahmet Örnek", "link")
        page.fill("#name", "berk örnek")
        self.press(page, "Kaydet")
        expect(page.locator("#name-error")).to_contain_text("zaten kadroda")
        page.fill("#name", "Ahmet Örnekoğlu")
        page.get_by_role("radio", name="Lojistik").check()
        self.press(page, "Kaydet")
        self.title(page, "Kadro")
        self.press(page, "Geri")
        self.assertEqual(self.roster(page), {"Kurtarma": ["Berk Örnek"], "Lojistik": ["Ahmet Örnekoğlu"]})
        self.to_team(page)
        self.press(page, "Berk Örnek", "link")
        self.press(page, "Kadrodan çıkar")
        self.answer(page, "Vazgeç")
        self.press(page, "Kadrodan çıkar")
        self.answer(page, "Çıkar")
        self.title(page, "Kadro")
        self.press(page, "Geri")
        self.assertEqual(self.roster(page), {"Lojistik": ["Ahmet Örnekoğlu"]})
        # nothing was changed or deleted in the log
        self.assertEqual([e["kind"] for e in self.stored(page)], ["op.new", "area.add", "person.add", "person.add", "person.edit", "person.remove"])
        # the first name is free again, and whoever gets it is another person
        self.press(page, "Kişi ekle", "link")
        self.add(page, "Ahmet Örnek")
        self.press(page, "Bitti")
        self.title(page, "Tatbikat")
        self.assertEqual(self.roster(page), {"Kurtarma": ["Ahmet Örnek"], "Lojistik": ["Ahmet Örnekoğlu"]})

    def test_paste(self):
        page = self.open()
        self.new_operation(page)
        self.press(page, "Kişi ekle", "link")
        self.add(page, "Ahmet Örnek", "Arama")
        self.press(page, "Bitti")
        self.to_team(page)
        self.paste(page, MESSAGE + "\nHakan Örnek - Kurtarma\nJale Örnek")
        expect(page.locator("#result")).to_contain_text("3 kişinin görevi mesajda belli değil")
        expect(page.locator("#result .warn").last).to_contain_text("Saat 09:00 toplanma")
        self.assertEqual(page.locator(".row.off .quiet").all_inner_texts(), ["Zaten kadroda", "Mesajda iki kez geçiyor"])
        self.press(page, "9 kişiyi ekle")
        expect(page.get_by_label("Gül Örnek için görev")).to_be_focused()  # not added: a role is missing
        self.assertEqual(len(self.stored(page)), 3)
        page.get_by_label("Gül Örnek için görev").select_option("Kurtarma")
        page.get_by_label("Jale Örnek için görev").select_option("Eklenmesin")
        page.get_by_label("Hakan Örnek için görev").select_option("Arama")
        expect(page.locator("#unclear")).to_be_hidden()
        page.get_by_label("Elif Örnek için görev").select_option("Lojistik")
        page.fill("#message", page.input_value("#message") + "\nKaan Örnek - Arama")  # what was picked stays
        self.press(page, "9 kişiyi ekle")
        self.title(page, "Kadro")
        self.press(page, "Geri")
        self.assertEqual(self.roster(page), {
            "Arama": ["Ahmet Örnek", "Ceren Örnek", "Deniz Örnek", "Hakan Örnek", "Kaan Örnek"], "Kurtarma": ["Berk Örnek", "Gül Örnek"],
            "Lojistik": ["Elif Örnek"], "Yönetim": ["Cem Örnek"], "Misafir": ["İpek Örnek"]})

    def test_one_role_for_all_that_are_unclear(self):
        page = self.open()
        self.new_operation(page)
        self.paste(page, "Ahmet Örnek\nBerk Örnek\nCem Örnek - Medikal\nDeniz Örnek")
        page.get_by_label("Hepsinin görevi aynıysa").select_option("Kurtarma")
        self.press(page, "4 kişiyi ekle")
        self.title(page, "Tatbikat")
        self.assertEqual(self.roster(page), {"Kurtarma": ["Ahmet Örnek", "Berk Örnek", "Deniz Örnek"], "Medikal": ["Cem Örnek"]})

    @only_chromium
    def test_paste_from_the_clipboard(self):
        page = self.open(permissions=["clipboard-read", "clipboard-write"])
        self.new_operation(page)
        page.evaluate("navigator.clipboard.writeText('Ahmet Örnek - Arama')")
        self.press(page, "Mesajdan yapıştır", "link")
        self.press(page, "Kopyaladığım mesajı yapıştır")
        expect(page.get_by_label("Ahmet Örnek için görev")).to_have_value("search")
        page.evaluate("() => { navigator.clipboard.readText = () => Promise.reject(new Error('denied')); }")
        self.press(page, "Kopyaladığım mesajı yapıştır")
        expect(page.locator("#toast")).to_contain_text("izin vermedi")
        expect(page.locator("#message")).to_be_focused()

    def test_names_cannot_become_code(self):
        page = self.open()
        self.new_operation(page, "<img src=x onerror=alert(1)>")
        self.press(page, "Kişi ekle", "link")
        self.add(page, "<b>Ahmet</b> \"Örnek\"")
        self.press(page, "Bitti")
        self.title(page, "<img src=x onerror=alert(1)>")
        self.assertEqual(self.roster(page), {"Kurtarma": ["<b>Ahmet</b> \"Örnek\""]})
        self.assertEqual(page.locator("#view b, img").count(), 0)

    def test_life_of_an_operation(self):
        page = self.open()
        self.new_operation(page, "Birinci")
        self.paste(page, "Ahmet Örnek - Arama\nAli Örnek - Misafir")
        self.press(page, "2 kişiyi ekle")
        self.press(page, "Adını değiştir")
        page.get_by_role("dialog").get_by_role("textbox").fill("26 Şubat")
        self.answer(page, "Kaydet")
        self.title(page, "26 Şubat")
        expect(page.get_by_role("button", name="Sil")).to_have_count(0)  # only a finished one can be deleted
        self.press(page, "Operasyonu bitir")
        self.answer(page, "Bitir")
        expect(page.locator(".state")).to_have_text("Bitti")
        expect(page.get_by_role("link", name="Kişi ekle")).to_have_count(0)
        self.press(page, "Geri")

        # the team of an earlier operation, without its guests
        self.press(page, "Yeni operasyon", "link")
        page.fill("#name", "İkinci")
        page.get_by_label("Kadro").select_option("26 Şubat kadrosu (1 kişi, misafirler hariç)")
        self.press(page, "Oluştur")
        self.title(page, "İkinci")
        self.press(page, "İkisi de")
        self.assertEqual(self.roster(page), {"Arama": ["Ahmet Örnek"]})
        self.press(page, "Geri")
        self.title(page, "Site Tally")
        self.assertEqual(page.locator(".op .name").all_inner_texts(), ["İkinci", "26 Şubat"])  # running first

        page.locator(".op").last.click()
        self.press(page, "Yeniden aç")
        expect(page.locator(".state")).to_have_count(0)
        self.press(page, "Operasyonu bitir")
        self.answer(page, "Bitir")
        self.press(page, "Sil")
        self.answer(page, "Vazgeç")
        self.press(page, "Sil")
        expect(page.get_by_role("dialog")).to_contain_text("2 kişi ve bütün kayıtlar")
        self.answer(page, "Kalıcı olarak sil")
        expect(page.locator(".op .name")).to_have_text(["İkinci"])
        self.assertEqual(len({e["op"] for e in self.stored(page)}), 1)

    def test_back(self):
        """The arrow and the phone's own back button do the same and leave no loops."""
        page = self.open()
        self.new_operation(page)
        self.press(page, "Kişi ekle", "link")
        self.add(page, "Ahmet Örnek")
        page.go_back()
        self.title(page, "Tatbikat")
        self.to_team(page)
        self.press(page, "Ahmet Örnek", "link")
        self.press(page, "Geri")
        self.title(page, "Kadro")
        page.go_back()
        self.title(page, "Tatbikat")
        self.press(page, "Operasyonu bitir")
        page.evaluate("history.back()")  # takes the question away together with the screen
        self.title(page, "Site Tally")
        expect(page.get_by_role("dialog")).to_have_count(0)
        page.locator(".op").click()
        self.title(page, "Tatbikat")
        page.reload()
        self.press(page, "Geri")
        self.title(page, "Site Tally")
        self.assertEqual(page.evaluate("history.state?.depth ?? 0"), 0)

    def test_odd_addresses(self):
        page = self.open("#/op/nothing/person/1")
        self.title(page, "Site Tally")
        self.new_operation(page)
        middle = self.show(page.context, f"#{page.url.split('#')[1]}/add")  # opened right in the middle
        self.press(middle, "Geri")
        self.title(middle, "Tatbikat")
        self.press(middle, "Geri")
        self.title(middle, "Site Tally")

    def test_a_double_tap_adds_once(self):
        twice = "() => { const b = document.querySelector('.main'); b.click(); b.click(); }"
        page = self.open()
        self.press(page, "Yeni operasyon", "link")
        page.fill("#name", "Tatbikat")
        page.evaluate(twice)
        self.title(page, "Tatbikat")
        self.press(page, "Enkaz")
        self.press(page, "Kişi ekle", "link")
        page.fill("#name", "Ahmet Örnek")
        page.get_by_role("radio", name="Arama").check()
        page.evaluate(twice)
        expect(page.locator(".added")).to_contain_text("eklendi")
        self.assertEqual([e["kind"] for e in self.stored(page)], ["op.new", "area.add", "person.add"])

    def test_small_screens_and_large_targets(self):
        page = self.open(viewport={"width": 320, "height": 568})

        def check():
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
            self.assertEqual(page.evaluate("""() => [...document.querySelectorAll('button, a.button, a.row, select, .choices label, input:not([type=radio])')]
              .filter((e) => e.checkVisibility() && e.getBoundingClientRect().height < 56).map((e) => e.outerHTML)"""), [])
        check()
        self.new_operation(page, "Çok uzun adlı bir tatbikat Kahramanmaraş Onikişubat")
        check()
        self.paste(page, "Muhammedabdurrahman Örnekoğullarından - Kurtarma\nAyşe Örnek")
        check()
        page.get_by_label("Ayşe Örnek için görev").select_option("Yönetim")
        self.press(page, "2 kişiyi ekle")
        expect(page.locator(".chip")).to_have_count(2)
        check()
        self.press(page, "Ayşe Örnek", exact=False)
        check()
        page.locator("#gate").get_by_role("button", name="Enkaz A").click()
        check()
        self.press(page, "Eksik var")
        check()
        self.answer(page, "Vazgeç")
        self.press(page, "Kişi ekle", "link")
        self.title(page, "Kişi ekle")
        check()
        self.press(page, "Geri")
        self.press(page, "Alanlar", "link")
        self.title(page, "Alanlar")
        check()

    def test_time_as_at_the_site(self):
        """A record made abroad keeps the time it had there, and a clock set back does not change the order."""
        page = self.open()
        event = {"at": 1771200000000, "tz": 345}  # 2026-02-16 00:00 UTC, written in Kathmandu
        self.assertEqual(self.js(page, "i18n", "return m.moment(arg)", event), "16 Şub 05:45")
        self.js(page, "db", """
          await m.append('x', 'aa', [{ kind: 'op.new', name: 'A' }], new Date(2026, 1, 2, 10));
          await m.append('x', 'aa', [{ kind: 'op.name', name: 'B' }], new Date(2026, 1, 1, 10));""")
        page.reload()
        expect(page.locator(".op .name")).to_have_text("B")
        self.assertEqual([(e["seq"], e["tz"]) for e in self.stored(page)], [(1, 180), (2, 180)])

    def test_events_of_a_newer_version_are_kept(self):
        page = self.open()
        self.js(page, "db", "await m.append('x', 'aa', [{ kind: 'op.new', name: 'A' }, { kind: 'drill.start', person: 'p' }])")
        page.reload()
        expect(page.locator(".op")).to_contain_text("0 kişi")
        self.assertEqual(len(self.stored(page)), 2)


class GateTest(AppTest):
    """At a gate. Nothing here may ever lose a person: whoever is on the team is in exactly one box."""
    TEAM = "Kurtarma: Ahmet Örnek, Berk Örnek, Cem Örnek\nArama: Deniz Örnek\nElif Örnek - Medikal\nİpek Örnek - Misafir"

    def gate(self, gate="Enkaz", team=TEAM, **options):
        page = self.open(**options)
        self.new_operation(page, gate=gate)
        self.paste(page, team)
        page.locator("#result .main").click()
        expect(page.locator(".chip")).not_to_have_count(0)
        return page

    def chip(self, page, name):
        return page.locator(".chip", has_text=name)

    def where(self, page):
        """The board as it is on the screen: {box: [names]}. Checks that the numbers on it agree."""
        page.locator(".box").first.wait_for()  # after a reload it comes a moment later than the page
        found = page.evaluate("""() => [...document.querySelectorAll('.box')].map((box) => [box.querySelector('h2').textContent,
          Number(box.querySelector('.head strong').textContent), [...box.querySelectorAll('.name')].map((n) => n.textContent.split(' ')[0])])""")
        for name, number, people in found:
            self.assertEqual(number, len(people), name)
        everybody = [person for _, _, people in found for person in people]
        self.assertEqual(len(everybody), len(set(everybody)))
        self.assertEqual(sorted(everybody), sorted(p["name"].split()[0] for p in self.people(page)))
        return {name: people for name, _, people in found}

    def people(self, page):
        return self.js(page, "store", "return [...m.operations()[0].people.values()]")

    def to(self, page, place):
        """Chooses a place at the lower edge, a moment after the last tap, as a person would."""
        page.wait_for_timeout(420)
        page.locator("#gate .buttons").get_by_role("button", name=place, exact=True).click()

    def move(self, page, place, *names, gear="full"):
        for name in names:
            self.chip(page, name).click()
        self.to(page, place)
        if gear:
            self.answer(page, "Tam, girdi" if len(names) == 1 else f"Hepsi tam, {len(names)} kişi girdi")
        expect(page.locator("#gate")).not_to_contain_text("nereye geçti")

    def newest(self, page):
        """The newest entry on the screen of the gate log, line by line, without its time."""
        time, *lines = [line for line in page.locator(".log li").first.inner_text().split("\n") if line]
        self.assertRegex(time, r"^\d\d:\d\d$")
        return lines

    def gate_log(self, page):
        """What was written at the gates, without what the store adds to every event."""
        return [{k: v for k, v in e.items() if k not in ("op", "dev", "seq", "at", "tz")} for e in self.stored(page) if e["kind"] in ("move", "gear", "undo")]


FULL = ["helmet", "goggles", "ears", "mask", "gloves", "boots"]


class Board(GateTest):
    def test_which_gate(self):
        for gate, areas in (("BoO", ["BoO"]), ("Enkaz", ["Enkaz A"]), ("İkisi de", ["Enkaz A", "BoO"])):
            with self.subTest(gate):
                self.assertEqual(list(self.where(self.gate(gate))), [*areas, "Dışarıda"])

    def test_in_and_out(self):
        page = self.gate()
        expect(page.locator("#gate")).to_contain_text("Bir isme dokunun")
        expect(self.chip(page, "Ahmet")).to_contain_text("--:-- · Kurtarma")  # nothing is known about him yet
        self.chip(page, "Ahmet").click()
        expect(self.chip(page, "Ahmet")).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#gate")).to_contain_text("Ahmet Örnek nereye geçti?")
        self.assertEqual(page.locator("#gate .main").all_inner_texts(), ["Enkaz A"])  # he is outside already
        self.to(page, "Enkaz A")
        self.assertEqual(page.locator(".gear li").all_inner_texts(), ["Kask", "Gözlük", "Kulaklık", "Maske", "Eldiven", "Bot"])
        self.answer(page, "Tam, girdi")
        expect(page.locator(".site .chip")).to_have_count(1)
        self.assertEqual(self.where(page), {"Enkaz A": ["Ahmet"], "Dışarıda": ["Berk", "Cem", "Deniz", "Elif", "İpek"]})
        self.assertRegex(self.chip(page, "Ahmet").inner_text(), r"^Ahmet Örnek\n\d\d:\d\d · Kurtarma$")
        self.assertRegex(page.locator("#gate p").inner_text(), r"^\d\d:\d\d\nEnkaz A giriş: Ahmet Örnek$")
        self.move(page, "Dışarı", "Ahmet", gear=None)
        self.assertEqual(self.where(page)["Enkaz A"], [])
        self.assertEqual(self.gate_log(page), [
            {"kind": "move", "person": "ahmet ornek", "from": None, "to": "enkaz a", "gear": FULL},
            {"kind": "move", "person": "ahmet ornek", "from": "enkaz a", "to": None}])

    def test_nobody_enters_without_a_look_at_the_equipment(self):
        page = self.gate()
        self.chip(page, "Ahmet").click()
        for leave in (lambda: self.answer(page, "Vazgeç"), lambda: page.keyboard.press("Escape")):
            self.to(page, "Enkaz A")
            leave()
            expect(page.get_by_role("dialog")).to_have_count(0)
            self.assertEqual(self.where(page)["Enkaz A"], [])
        # not even past the screen
        refused = self.js(page, "store", """const op = m.operations()[0];
          try { await m.pass(op.id, ['ahmet ornek'], 'enkaz a'); return 'written'; } catch (error) { return error.message; }""")
        self.assertEqual(refused, "nobody looked at the equipment")
        self.assertEqual(self.gate_log(page), [])
        # the camp asks for nothing
        page = self.gate("BoO")
        self.move(page, "BoO", "Ahmet", gear=None)
        self.assertEqual(self.where(page)["BoO"], ["Ahmet"])

    def test_whoever_lacks_something_stays(self):
        page = self.gate()
        for name in ("Ahmet", "Berk", "Deniz"):
            self.chip(page, name).click()
        self.to(page, "Enkaz A")
        self.press(page, "Eksik var")
        expect(page.get_by_role("button", name="Eksiği işaretleyin")).to_be_disabled()
        page.locator("summary", has_text="Deniz").click()
        for piece in ("Maske", "Bot"):
            page.locator("details[open]").get_by_role("checkbox", name=piece).check()
        expect(page.locator("details[open] summary")).to_contain_text("eksik: maske, bot")
        page.wait_for_timeout(420)
        self.answer(page, "2 kişi girdi, 1 kişi kaldı")
        expect(page.locator(".site .chip")).to_have_count(2)
        self.assertEqual(self.where(page)["Dışarıda"], ["Cem", "Deniz", "Elif", "İpek"])
        expect(self.chip(page, "Deniz")).to_contain_text("eksik: maske, bot")
        self.assertRegex(page.locator("#gate p").inner_text(), r"^\d\d:\d\d\nEnkaz A giriş: Ahmet Örnek, Berk Örnek\nEnkaz A giremedi: Deniz Örnek$")
        self.assertEqual(self.gate_log(page)[2], {"kind": "gear", "person": "deniz ornek", "to": "enkaz a", "missing": ["mask", "boots"]})
        self.move(page, "Enkaz A", "Deniz")  # came back with everything
        expect(self.chip(page, "Deniz")).not_to_contain_text("eksik")
        # one alone: nobody goes in
        self.chip(page, "Cem").click()
        self.to(page, "Enkaz A")
        self.press(page, "Eksik var")
        page.get_by_role("checkbox", name="Kask").check()
        page.wait_for_timeout(420)
        self.answer(page, "Eksiği yaz, giriş yok")
        expect(self.chip(page, "Cem")).to_contain_text("eksik: kask")
        self.assertEqual(self.where(page)["Enkaz A"], ["Ahmet", "Berk", "Deniz"])

    def test_a_whole_box(self):
        page = self.gate("İkisi de")
        self.press(page, "Hepsi")
        expect(page.locator("#gate")).to_contain_text("6 kişi nereye geçti?")
        self.assertEqual(page.locator("#gate .main").all_inner_texts(), ["Enkaz A", "BoO"])
        self.to(page, "BoO")
        expect(page.locator(".camp .chip")).to_have_count(6)
        self.assertEqual(self.where(page), {"Enkaz A": [], "BoO": ["Ahmet", "Berk", "Cem", "Deniz", "Elif", "İpek"], "Dışarıda": []})
        self.assertIn("BoO giriş: Ahmet Örnek ve 5 kişi daha", page.locator("#gate p").inner_text())
        self.press(page, "Hepsi")
        self.press(page, "Hepsi")  # and none
        expect(page.locator("[aria-pressed=true]")).to_have_count(0)
        self.chip(page, "Cem").click()
        self.press(page, "Vazgeç")
        expect(page.locator("[aria-pressed=true]")).to_have_count(0)

    def test_straight_from_the_camp(self):
        page = self.gate("İkisi de")
        self.move(page, "BoO", "Ahmet", "Berk", gear=None)
        for name in ("Ahmet", "Berk", "Cem"):  # Cem was never written down in the camp
            self.chip(page, name).click()
        self.to(page, "Enkaz A")
        self.answer(page, "Hepsi tam, 3 kişi girdi")
        expect(page.locator(".site .chip")).to_have_count(3)
        self.press(page, "Kayıtlar", "link")
        self.assertEqual(self.newest(page), ["BoO → Enkaz A, ekipman tam", "Ahmet Örnek (Kurtarma)", "Berk Örnek (Kurtarma)", "Enkaz A giriş, ekipman tam", "Cem Örnek (Kurtarma)"])

    def test_undo(self):
        page = self.gate()
        self.js(page, "store", """const op = m.operations()[0]; const real = Date.now;
          const db = await import('./js/db.js'); const [first] = await db.readAll();
          await db.append(op.id, first.dev, [{ kind: 'move', person: 'ahmet ornek', from: null, to: 'enkaz a', gear: [] }], new Date(Date.now() - 24 * 3600 * 1000));""")
        page.reload()
        before = self.chip(page, "Ahmet").inner_text()
        self.assertRegex(before, r"^Ahmet Örnek\n\d+ \w+ \d\d:\d\d · Kurtarma$")  # not of today: with the day
        self.move(page, "Dışarı", "Ahmet", gear=None)
        page.wait_for_timeout(420)
        self.press(page, "Geri al")
        expect(page.locator("#gate")).to_contain_text("geri alındı")
        self.assertEqual(self.where(page)["Enkaz A"], ["Ahmet"])
        self.assertEqual(self.chip(page, "Ahmet").inner_text(), before)  # still inside since yesterday, and not since the undo
        expect(page.get_by_role("button", name="Geri al")).to_have_count(0)  # one step, or a second tap would take back what is right
        page.reload()
        self.assertEqual(self.where(page)["Enkaz A"], ["Ahmet"])
        self.assertEqual([e["kind"] for e in self.gate_log(page)], ["move", "move", "undo"])  # nothing was deleted
        self.press(page, "Kayıtlar", "link")
        expect(page.locator(".log")).to_have_count(2)  # two days
        *entry, taken_back = self.newest(page)
        self.assertEqual(entry, ["Enkaz A çıkış", "Ahmet Örnek (Kurtarma)"])
        self.assertRegex(taken_back, r"^Geri alındı, \d\d:\d\d$")

    def test_undo_takes_back_the_whole_entry(self):
        page = self.gate()
        for name in ("Ahmet", "Berk"):
            self.chip(page, name).click()
        self.to(page, "Enkaz A")
        self.press(page, "Eksik var")
        page.locator("summary", has_text="Berk").click()
        page.locator("details[open]").get_by_role("checkbox", name="Kask").check()
        page.wait_for_timeout(420)
        self.answer(page, "1 kişi girdi, 1 kişi kaldı")
        page.wait_for_timeout(420)
        self.press(page, "Geri al")
        expect(page.locator("#gate")).to_contain_text("geri alındı")
        self.assertEqual(self.where(page)["Enkaz A"], [])
        expect(self.chip(page, "Berk")).not_to_contain_text("eksik")

    def test_a_double_tap_writes_nothing_more(self):
        """What comes up under the finger is not pressed by the second half of a double tap."""
        page = self.gate("İkisi de")
        self.chip(page, "Ahmet").click()
        page.wait_for_timeout(420)
        camp = page.locator("#gate").get_by_role("button", name="BoO").bounding_box()
        x, y = camp["x"] + camp["width"] / 2, camp["y"] + camp["height"] / 2
        page.mouse.click(x, y)
        expect(page.get_by_role("button", name="Geri al")).to_be_visible()
        undo = page.get_by_role("button", name="Geri al").bounding_box()
        self.assertTrue(undo["x"] < x < undo["x"] + undo["width"] and undo["y"] < y < undo["y"] + undo["height"])  # it came up right there
        page.evaluate("""([clientX, clientY]) => { const undo = [...document.querySelectorAll('#gate button')].pop();
          for (let i = 0; i < 2; i += 1) undo.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX, clientY, detail: i + 1 })); }""", [x, y])
        page.wait_for_timeout(200)
        self.assertEqual([e["kind"] for e in self.gate_log(page)], ["move"])

    def test_choosing_moves_nobody(self):
        """If the names shifted when one is chosen, the next tap would choose the wrong person."""
        page = self.gate("İkisi de", self.TEAM + "\nMuhammedabdurrahman Örnekoğullarından - Kurtarma")
        places = "() => [...document.querySelectorAll('.chip, .box')].map((e) => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })"
        before = page.evaluate(places)
        for name in ("Muhammed", "Berk"):
            self.chip(page, name).click()
        page.evaluate("scrollTo(0, 0)")
        self.assertEqual(page.evaluate(places), before)

    def test_nobody_goes_in_twice(self):
        """Two windows, and the second does not know yet what the first has written."""
        page = self.gate()
        self.js(page, "store", """const { id } = m.operations()[0];
          for (let i = 0; i < 2; i += 1) await m.pass(id, ['ahmet ornek', 'nobody'], 'enkaz a', new Map());""")
        self.assertEqual(len(self.gate_log(page)), 1)

    def test_the_longest_inside_come_first(self):
        page = self.gate()
        for name in ("Elif", "Cem", "Ahmet"):
            self.move(page, "Enkaz A", name)
        self.assertEqual(self.where(page)["Enkaz A"], ["Elif", "Cem", "Ahmet"])

    def test_nobody_is_struck_off_while_inside(self):
        page = self.gate()
        self.move(page, "Enkaz A", "Ahmet", "Berk")
        self.to_team(page)
        self.press(page, "Ahmet Örnek", "link")
        self.press(page, "Kadrodan çıkar")
        expect(page.get_by_role("dialog")).to_contain_text("Ahmet Örnek şu an içeride görünüyor (Enkaz A)")
        self.answer(page, "Tamam")
        page.fill("#name", "Ahmet Örnekoğlu")
        self.press(page, "Kaydet")
        self.press(page, "Geri")
        self.assertEqual(self.where(page)["Enkaz A"], ["Ahmet", "Berk"])  # a new name does not move him
        self.press(page, "Operasyonu bitir")
        expect(page.get_by_role("dialog")).to_contain_text("Enkazda 2 kişi görünüyor")
        expect(page.get_by_role("dialog")).to_contain_text("Ahmet Örnekoğlu, Berk Örnek")
        self.answer(page, "Tamam")
        self.move(page, "Dışarı", "Ahmet", "Berk", gear=None)
        self.press(page, "Operasyonu bitir")
        self.answer(page, "Bitir")
        expect(page.locator(".state")).to_have_text("Bitti")
        self.assertEqual(self.where(page), {"Enkaz A": [], "Dışarıda": ["Ahmet", "Berk", "Cem", "Deniz", "Elif", "İpek"]})
        expect(page.locator("button.chip, #gate, .box button")).to_have_count(0)  # to look at only

    def test_nobody_is_struck_off_who_went_in_a_moment_ago(self):
        page = self.gate()
        self.to_team(page)
        self.press(page, "Ahmet Örnek", "link")
        other = self.show(page.context, f"#/op/{page.url.split('/op/')[1].split('/')[0]}")
        self.move(other, "Enkaz A", "Ahmet")
        page.wait_for_timeout(200)
        self.press(page, "Kadrodan çıkar")
        expect(page.get_by_role("dialog")).to_contain_text("şu an içeride görünüyor")

    def test_whose_exit_is_taken_back_is_inside_again_even_off_the_team(self):
        page = self.gate()
        self.move(page, "Enkaz A", "Ahmet")
        before = self.chip(page, "Ahmet").inner_text()
        self.move(page, "Dışarı", "Ahmet", gear=None)
        self.to_team(page)
        self.press(page, "Ahmet Örnek", "link")
        self.press(page, "Kadrodan çıkar")
        self.answer(page, "Çıkar")
        self.press(page, "Geri")
        expect(page.locator(".chip")).to_have_count(5)
        self.press(page, "Geri al")
        expect(page.locator(".site .chip")).to_have_count(1)
        self.assertEqual(self.where(page)["Enkaz A"], ["Ahmet"])
        self.assertEqual(self.chip(page, "Ahmet").inner_text(), before)

    def test_areas(self):
        page = self.gate()
        self.press(page, "Alanlar", "link")
        for name in ("Enkaz B", "Okul"):
            self.press(page, "Enkaz ekle")
            box = page.get_by_role("dialog").get_by_role("textbox")
            expect(box).to_have_value("Enkaz B" if name == "Enkaz B" else "Enkaz C")
            box.fill(name)
            self.answer(page, "Kaydet")
            expect(page.locator(".area", has_text=name)).to_have_count(1)
        self.press(page, "BoO ekle")
        self.answer(page, "Kaydet")
        expect(page.get_by_role("button", name="BoO ekle")).to_have_count(0)
        page.locator(".area", has_text="Okul").get_by_role("button", name="Adı").click()
        page.get_by_role("dialog").get_by_role("textbox").fill("ENKAZ b")
        self.answer(page, "Kaydet")
        expect(page.get_by_role("dialog")).to_contain_text("ENKAZ b zaten var")
        self.answer(page, "Tamam")
        page.locator(".area", has_text="Okul").get_by_role("button", name="Adı").click()
        page.get_by_role("dialog").get_by_role("textbox").fill("Lise")
        self.answer(page, "Kaydet")
        expect(page.locator(".area .name")).to_have_text(["Enkaz A", "Enkaz B", "Lise", "BoO"])
        self.press(page, "Geri")
        self.assertEqual(list(self.where(page)), ["Enkaz A", "Enkaz B", "Lise", "BoO", "Dışarıda"])
        self.move(page, "Lise", "Ahmet")
        self.press(page, "Alanlar", "link")
        page.locator(".area", has_text="Lise").get_by_role("button", name="Kaldır").click()
        expect(page.get_by_role("dialog")).to_contain_text("Lise: içeride 1 kişi görünüyor")
        self.answer(page, "Tamam")
        self.press(page, "Geri")
        self.move(page, "Dışarı", "Ahmet", gear=None)
        self.press(page, "Alanlar", "link")
        page.locator(".area", has_text="Lise").get_by_role("button", name="Kaldır").click()
        self.answer(page, "Kaldır")
        expect(page.locator(".area")).to_have_count(3)
        self.press(page, "Geri")
        self.assertEqual(list(self.where(page)), ["Enkaz A", "Enkaz B", "BoO", "Dışarıda"])
        # Ahmet had not come out after all: the area comes back with him
        page.wait_for_timeout(420)
        self.press(page, "Geri al")
        expect(page.locator("#gate")).to_contain_text("geri alındı")
        self.assertEqual(self.where(page)["Lise"], ["Ahmet"])

    def test_an_operation_of_an_older_version(self):
        page = self.open()
        self.js(page, "db", """await m.append('x', 'aa', [{ kind: 'op.new', name: 'Eski' },
          { kind: 'person.add', person: 'ahmet ornek', name: 'Ahmet Örnek', role: 'rescue' }]);""")
        page.reload()
        page.locator(".op").click()
        self.press(page, "Enkaz")
        expect(page.locator(".chip")).to_have_count(1)
        self.assertEqual(self.where(page), {"Enkaz A": [], "Dışarıda": ["Ahmet"]})

    def test_who_is_chosen_is_kept_and_forgotten(self):
        page = self.gate()
        self.chip(page, "Ahmet").click()
        other = self.show(page.context, f"#{page.url.split('#')[1]}")
        self.move(other, "Enkaz A", "Berk")
        expect(page.locator(".site .chip")).to_have_count(1)  # another window has written; the choice here stays
        expect(self.chip(page, "Ahmet")).to_have_attribute("aria-pressed", "true")
        # nothing changes behind a question; it comes when that is answered
        self.to(page, "Enkaz A")
        self.move(other, "Enkaz A", "Cem")
        page.wait_for_timeout(200)
        expect(page.locator(".site .chip")).to_have_count(1)
        self.answer(page, "Vazgeç")
        expect(page.locator(".site .chip")).to_have_count(2)
        self.press(page, "Kayıtlar", "link")
        self.press(page, "Geri")  # but whoever was chosen long ago must not go along with the next one
        expect(page.locator(".chip")).to_have_count(6)
        expect(page.locator("[aria-pressed=true]")).to_have_count(0)

    def test_what_could_not_be_saved_has_not_happened(self):
        page = self.gate()
        self.move(page, "Enkaz A", "Ahmet")
        page.evaluate("() => { IDBObjectStore.prototype.add = () => { throw new DOMException('full', 'QuotaExceededError'); }; }")
        self.chip(page, "Ahmet").click()
        self.to(page, "Dışarı")
        expect(page.locator("#alarm")).to_have_text("KAYDEDİLEMEDİ. Bunu kâğıda yazın.")
        self.assertEqual(self.where(page)["Enkaz A"], ["Ahmet"])
        self.assertTrue(self.problems)
        self.problems.clear()

    def test_the_lower_edge_covers_nobody(self):
        for width, height in ((320, 568), (393, 760), (1280, 720)):
            with self.subTest(width):
                page = self.gate("İkisi de", "\n".join(f"Ali {chr(65 + n // 26)}{chr(65 + n % 26)} - Kurtarma" for n in range(40)), viewport={"width": width, "height": height})
                self.press(page, "Hepsi")
                page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
                last, bar = page.locator("footer").bounding_box(), page.locator("#gate").bounding_box()
                self.assertLessEqual(last["y"] + last["height"], bar["y"])


class Dragging(GateTest):
    """People are carried from box to box, with a mouse and with a finger."""

    def middle(self, target):
        box = target.bounding_box()
        return box["x"] + box["width"] / 2, box["y"] + min(box["height"] / 2, 40)

    def carry(self, page, name, target, drop=True):
        page.mouse.move(*self.middle(self.chip(page, name)))
        page.mouse.down()
        x, y = target if isinstance(target, tuple) else self.middle(target)
        page.mouse.move(x, y, steps=5)
        if drop:
            page.mouse.up()

    def test_into_a_box(self):
        page = self.gate("İkisi de", viewport={"width": 1200, "height": 800})
        self.carry(page, "Ahmet", page.locator(".camp"), drop=False)
        expect(page.locator("#shadow")).to_have_text("Ahmet Örnek")
        expect(page.locator(".over")).to_have_count(1)
        expect(page.locator(".camp")).to_have_class(re.compile("over"))
        page.mouse.up()
        expect(page.locator(".camp .chip")).to_have_count(1)
        expect(page.locator("#shadow, .over, [aria-pressed=true]")).to_have_count(0)
        self.carry(page, "Berk", page.locator(".site"))
        self.answer(page, "Tam, girdi")
        expect(page.locator(".site .chip")).to_have_count(1)
        self.carry(page, "Cem", page.locator(".site"))
        self.answer(page, "Vazgeç")  # back to where he was
        expect(page.locator("[aria-pressed=true]")).to_have_count(0)
        self.assertEqual(self.where(page), {"Enkaz A": ["Berk"], "BoO": ["Ahmet"], "Dışarıda": ["Cem", "Deniz", "Elif", "İpek"]})
        self.carry(page, "Berk", page.locator(".out"))
        expect(page.locator(".site .chip")).to_have_count(0)
        self.assertEqual(len(self.gate_log(page)), 3)

    def test_all_who_are_chosen_come_along(self):
        page = self.gate("İkisi de", viewport={"width": 1200, "height": 800})
        for name in ("Ahmet", "Berk", "Cem"):
            self.chip(page, name).click()
        self.carry(page, "Berk", page.locator(".camp"), drop=False)
        expect(page.locator("#shadow")).to_have_text("Ahmet Örnek ve 2 kişi daha")
        page.mouse.up()
        expect(page.locator(".camp .chip")).to_have_count(3)
        self.chip(page, "Berk").click()
        self.carry(page, "Ahmet", page.locator(".out"))  # not one of the chosen: he goes alone
        expect(page.locator(".out .chip")).to_have_count(4)
        self.assertEqual(self.where(page)["BoO"], ["Berk", "Cem"])

    def test_let_go_anywhere_else(self):
        """Nothing happens over the bar, over the same box, with Escape, or if the mouse has left the window."""
        page = self.gate("İkisi de", viewport={"width": 1200, "height": 800})
        self.carry(page, "Ahmet", page.locator("#bar"))
        self.carry(page, "Ahmet", self.middle(self.chip(page, "Elif")))
        self.carry(page, "Ahmet", (-40, 300))
        self.carry(page, "Ahmet", page.locator(".camp"), drop=False)
        page.keyboard.press("Escape")
        expect(page.locator("#shadow")).to_have_count(0)
        page.mouse.up()
        page.wait_for_timeout(100)
        expect(page.locator("#shadow, .over, [aria-pressed=true]")).to_have_count(0)
        self.assertEqual(self.gate_log(page), [])
        self.chip(page, "Ahmet").click()  # and the next click is a click again
        expect(self.chip(page, "Ahmet")).to_have_attribute("aria-pressed", "true")

    def test_onto_a_button_at_the_lower_edge(self):
        """On a phone the box may be out of sight. The places to go to come up at the lower edge."""
        page = self.gate()
        self.carry(page, "Ahmet", (200, 300), drop=False)
        x, y = self.middle(page.locator("#gate .buttons").get_by_role("button", name="Enkaz A"))
        page.mouse.move(x, y, steps=4)
        page.mouse.up()
        self.answer(page, "Tam, girdi")
        expect(page.locator(".site .chip")).to_have_count(1)

    def test_a_place_that_comes_up_under_the_pointer_is_not_meant(self):
        page = self.gate("İkisi de", viewport={"width": 393, "height": 600})
        self.js(page, "store", "await m.addAreas(m.operations()[0].id, ['site', 'Enkaz B'], ['site', 'Enkaz C'])")
        page.reload()
        self.move(page, "BoO", "Ahmet", gear=None)
        chip = self.chip(page, "Cem")
        chip.evaluate("(e) => scrollTo(0, scrollY + e.getBoundingClientRect().top + 40 - document.querySelector('#gate').getBoundingClientRect().top)")  # just above the lower edge
        x, y = self.middle(chip)
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 15, y, steps=3)
        self.assertTrue(page.evaluate("([x, y]) => Boolean(document.elementFromPoint(x, y).closest('#gate [data-to]'))", [x + 15, y]))  # it lies over the person now
        expect(page.locator(".over")).to_have_count(0)
        page.mouse.up()
        page.wait_for_timeout(100)
        expect(page.get_by_role("dialog")).to_have_count(0)
        self.assertEqual(len(self.gate_log(page)), 1)

    def test_nothing_is_drawn_again_while_somebody_is_in_the_hand(self):
        page = self.gate(viewport={"width": 900, "height": 800})
        other = self.show(page.context, f"#{page.url.split('#')[1]}")
        self.carry(page, "Ahmet", page.locator(".site"), drop=False)
        self.js(other, "store", "await m.load(); await m.pass(m.operations()[0].id, ['berk ornek'], 'enkaz a', new Map())")
        self.assertEqual(len(self.gate_log(other)), 1)
        page.wait_for_timeout(200)
        expect(page.locator(".site .chip")).to_have_count(0)
        page.mouse.up()
        self.answer(page, "Tam, girdi")
        expect(page.locator(".site .chip")).to_have_count(2)
        self.assertEqual(self.where(page)["Enkaz A"], ["Berk", "Ahmet"])

    def finger(self, page):
        cdp = page.context.new_cdp_session(page)

        def touch(kind, x=None, y=None):
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if x is None else [{"x": x, "y": y}]})
        return touch

    @only_chromium
    def test_with_a_finger(self):
        page = self.gate()
        touch = self.finger(page)
        x, y = self.middle(self.chip(page, "Ahmet"))
        # one that moves at once is scrolling
        touch("touchStart", x, y)
        for step in range(1, 12):
            touch("touchMove", x, y - 12 * step)
        touch("touchEnd")
        expect(page.locator("#shadow, [aria-pressed=true]")).to_have_count(0)
        page.wait_for_function("scrollY > 60")
        page.wait_for_timeout(500)
        page.evaluate("scrollTo(0, 0)")
        # one that rests first lifts, and the page stays where it is
        x, y = self.middle(self.chip(page, "Ahmet"))
        touch("touchStart", x, y)
        page.wait_for_timeout(400)
        expect(page.locator("#shadow")).to_have_text("Ahmet Örnek")
        to_x, to_y = self.middle(page.locator(".site"))
        for step in range(1, 9):
            touch("touchMove", x + (to_x - x) * step / 8, y + (to_y - y) * step / 8)
        expect(page.locator(".site")).to_have_class(re.compile("over"))
        touch("touchEnd")
        self.assertEqual(page.evaluate("scrollY"), 0)
        self.answer(page, "Tam, girdi")
        expect(page.locator(".site .chip")).to_have_count(1)

    @only_chromium
    def test_a_slow_tap_is_a_tap(self):
        """With gloves a tap may take longer than it takes to lift somebody."""
        page = self.gate()
        touch = self.finger(page)
        x, y = self.middle(self.chip(page, "Ahmet"))
        for hold in (100, 400, 900):
            for chosen in ("true", "false"):
                with self.subTest(hold, chosen=chosen):
                    touch("touchStart", x, y)
                    page.wait_for_timeout(hold)
                    touch("touchMove", x + 4, y + 3)  # no finger rests quite still
                    touch("touchEnd")
                    expect(self.chip(page, "Ahmet")).to_have_attribute("aria-pressed", chosen)
                    page.wait_for_timeout(150)
                    expect(self.chip(page, "Ahmet")).to_have_attribute("aria-pressed", chosen)
        touch("touchStart", x, y)
        page.wait_for_timeout(400)
        touch("touchCancel")  # a call comes in
        expect(page.locator("#shadow, [aria-pressed=true]")).to_have_count(0)


class Log(AppTest):
    """What the list of events says, worked out here a second time and in another way."""

    def test_everybody_is_somewhere(self):
        page = self.open()
        chance = random.Random(2)
        found = {"moves": 0, "undone": 0, "refused": 0}
        for _ in range(60):
            team, areas, place, since, history, events, last, struck = {}, {}, {}, {}, [], [], None, set()
            seq = 0

            def write(*entries):
                nonlocal seq
                for entry in entries:
                    seq += 1
                    events.append({"op": "x", "dev": "aa", "seq": seq, "at": at, "tz": 180, **entry})
                return [f"aa-{seq - n}" for n in range(len(entries))][::-1]
            at = 0
            write({"kind": "op.new", "name": "A"})
            for step in range(60):
                at = 1000 * (step + 1) - 5000 * (step % 9 == 0)  # now and then the clock is set back
                roll = chance.random()
                if roll < .2 or len(team) < 3:
                    key = f"p{seq}"
                    write({"kind": "person.add", "person": key, "name": key, "role": "rescue"})
                    team[key], place[key], since[key] = key, None, None
                elif roll < .3:
                    key = f"a{seq}"
                    write({"kind": "area.add", "area": key, "type": chance.choice(["site", "camp"]), "name": key})
                    areas[key] = True
                elif roll < .35 and areas:
                    write({"kind": "area.remove", "area": chance.choice(list(areas))})  # even with people in it
                elif roll < .4:
                    gone = chance.choice(list(team))
                    write({"kind": "person.remove", "person": gone})
                    struck.add(gone)
                    if place[gone] is None:  # whoever is inside stays on the board
                        del team[gone]
                elif roll < .5 and last:
                    names, before = last
                    write(*({"kind": "undo", "of": name} for name in names))
                    for key, old in before.items():
                        place[key], since[key] = old
                        team[key] = key
                        if key in struck and old[0] is None:  # was struck off since then, and outside after all
                            del team[key]
                    last = None
                    found["undone"] += 1
                elif roll < .55:
                    write({"kind": "gear", "person": chance.choice(list(team)), "to": chance.choice([*areas, "elsewhere"]), "missing": ["mask"]})
                    last = None
                    found["refused"] += 1
                else:
                    to = chance.choice([None, *areas])
                    who = [key for key in chance.sample(list(team), chance.randint(1, len(team))) if place[key] != to]
                    if not who:
                        continue
                    before = {key: (place[key], since[key]) for key in who}
                    names = write(*({"kind": "move", "person": key, "from": place[key], "to": to} for key in who))
                    for key, name in zip(who, names):
                        place[key], since[key] = to, name
                    last, struck = (names, before), set()
                    found["moves"] += len(who)
            history.append(events)
            boxes = self.js(page, "log", """const op = m.replay(arg);
              return m.boxes(op).map((box) => [box.id, box.people.map((p) => [p.id, p.since && `${p.since.dev}-${p.since.seq}`])])""", events)
            seen = [(person, box, since_) for box, people in boxes for person, since_ in people]
            self.assertEqual(sorted(seen, key=str), sorted(((key, place[key], since[key]) for key in team), key=str))
            self.assertEqual(len(seen), len(team))
        self.assertTrue(all(number > 40 for number in found.values()), found)

    def test_an_area_nobody_has_heard_of_still_holds_people(self):
        page = self.open()
        boxes = self.js(page, "log", "return m.boxes(m.replay(arg)).map((box) => [box.name ?? null, box.people.length])", [
            {"op": "x", "dev": "aa", "seq": 1, "at": 1, "tz": 0, "kind": "op.new", "name": "A"},
            {"op": "x", "dev": "aa", "seq": 2, "at": 1, "tz": 0, "kind": "person.add", "person": "p", "name": "P", "role": "rescue"},
            {"op": "x", "dev": "aa", "seq": 3, "at": 2, "tz": 0, "kind": "move", "person": "p", "from": None, "to": "enkaz z"},
            {"op": "x", "dev": "aa", "seq": 4, "at": 2, "tz": 0, "kind": "area.name", "area": "enkaz q", "name": "Q"},
            {"op": "x", "dev": "aa", "seq": 5, "at": 2, "tz": 0, "kind": "person.edit", "person": "q", "name": "Q", "role": "rescue"}])
        self.assertEqual(boxes, [["enkaz z", 1], [None, 0]])

    def test_who_turns_out_to_be_inside_is_on_the_board(self):
        """An exit is taken back after the person was struck off, or was even added a second time."""
        page = self.open()
        person = {"kind": "person.add", "person": "p", "name": "P", "role": "rescue"}
        for again in ([], [person]):
            events = [{"op": "x", "dev": "aa", "seq": n + 1, "at": n, "tz": 0, **e} for n, e in enumerate([
                {"kind": "op.new", "name": "A"}, {"kind": "area.add", "area": "s", "type": "site", "name": "S"}, person,
                {"kind": "move", "person": "p", "from": None, "to": "s"}, {"kind": "move", "person": "p", "from": "s", "to": None},
                {"kind": "person.remove", "person": "p"}, *again, {"kind": "undo", "of": "aa-5"}])]
            boxes = self.js(page, "log", "return m.boxes(m.replay(arg)).map((box) => box.people.map((p) => [p.name, p.since.seq]))", events)
            self.assertEqual(boxes, [[["P", 4]], []])

    def test_what_was_known_at_any_moment(self):
        """The first events of the list give the state after them, with mistakes that were found only later."""
        page = self.open()
        events = [{"op": "x", "dev": "aa", "seq": n + 1, "at": n, "tz": 0, **e} for n, e in enumerate([
            {"kind": "op.new", "name": "A"}, {"kind": "area.add", "area": "s", "type": "site", "name": "S"},
            {"kind": "person.add", "person": "p", "name": "P", "role": "rescue"},
            {"kind": "move", "person": "p", "from": None, "to": "s"}, {"kind": "move", "person": "p", "from": "s", "to": None}, {"kind": "undo", "of": "aa-5"}])]
        inside = [self.js(page, "log", "return m.boxes(m.replay(arg))[0].people.length", events[:n]) for n in (3, 4, 5, 6)]
        self.assertEqual(inside, [0, 1, 0, 1])


class Keeping(AppTest):
    """Nothing that the screen called saved may be lost."""

    def test_records_survive_a_reload(self):
        page = self.open()
        self.new_operation(page)
        self.paste(page, "Ahmet Örnek - Arama")
        self.press(page, "1 kişiyi ekle")
        self.title(page, "Tatbikat")
        page.reload()
        self.title(page, "Tatbikat")
        self.assertEqual(self.roster(page), {"Arama": ["Ahmet Örnek"]})

    def test_saved_means_on_the_disk(self):
        """A record is reported only after its transaction is complete, and the disk is asked to confirm."""
        page = self.open()
        self.assertEqual(self.js(page, "db", """
          const real = IDBDatabase.prototype.transaction; const order = [];
          IDBDatabase.prototype.transaction = function (stores, mode, options) {
            const tx = real.call(this, stores, mode, options); order.push(options?.durability);
            tx.addEventListener('complete', () => order.push('complete')); return tx; };
          await m.append('x', 'aa', [{ kind: 'op.new', name: 'A' }]); order.push('reported');
          return order;"""), ["strict", "complete", "reported"])

    def test_a_failed_save_is_loud(self):
        page = self.open()
        self.new_operation(page)
        self.press(page, "Kişi ekle", "link")
        page.fill("#name", "Ahmet Örnek")
        page.get_by_role("radio", name="Arama").check()
        page.evaluate("""() => { window.real = IDBObjectStore.prototype.add;
          IDBObjectStore.prototype.add = () => { throw new DOMException('full', 'QuotaExceededError'); }; }""")
        self.press(page, "Ekle")
        expect(page.locator("#alarm")).to_have_text("KAYDEDİLEMEDİ. Bunu kâğıda yazın.")
        expect(page.locator(".added")).to_be_empty()
        self.assertEqual(page.input_value("#name"), "Ahmet Örnek")
        self.assertTrue(self.problems)
        self.problems.clear()
        self.press(page, "Geri")
        self.title(page, "Tatbikat")
        expect(page.locator("#alarm")).to_contain_text("KAYDEDİLEMEDİ")  # stays until something is saved again
        page.evaluate("() => { IDBObjectStore.prototype.add = window.real; }")
        self.press(page, "Kişi ekle", "link")
        self.add(page, "Ahmet Örnek", "Arama")
        expect(page.locator("#alarm")).to_be_empty()

    def test_a_browser_without_storage_says_so(self):
        context = self.device()
        context.add_init_script("IDBFactory.prototype.open = () => { throw new DOMException('no', 'SecurityError'); }")
        page = context.new_page()
        page.goto(self.server.url)
        expect(page.locator("#alarm")).to_contain_text("kayıt tutmaya izin vermiyor")
        expect(page.locator("#view")).to_be_empty()
        self.problems.clear()

    def test_a_list_is_added_whole_or_not_at_all(self):
        page = self.open()
        self.new_operation(page)
        self.paste(page, "Ahmet Örnek - Arama\nBerk Örnek - Arama\nCem Örnek - Arama")
        page.evaluate("""() => { const real = IDBObjectStore.prototype.add; let n = 0;
          IDBObjectStore.prototype.add = function (value) { if (++n === 3) throw new Error('disk full'); return real.call(this, value); }; }""")
        self.press(page, "3 kişiyi ekle")
        expect(page.locator("#alarm")).to_contain_text("KAYDEDİLEMEDİ")
        self.assertEqual(len(self.stored(page)), 2)
        self.assertTrue(self.problems)
        self.problems.clear()

    def test_two_windows(self):
        context = self.device()
        one, two = self.show(context), self.show(context)
        self.new_operation(one)
        expect(two.locator(".op .name")).to_have_text("Tatbikat")
        two.locator(".op").click()
        self.press(two, "Kişi ekle", "link")
        self.add(two, "Ahmet Örnek")
        expect(one.locator(".chip")).to_have_count(1)
        # both write at the same time
        many = """async () => { const s = await import('./js/store.js'); const id = s.operations()[0].id;
          await Promise.all(Array.from({ length: 20 }, () => s.write(id, { kind: 'note' }))); }"""
        one.evaluate(f"() => {{ window.work = ({many})(); }}")
        two.evaluate(many)
        one.evaluate("window.work")
        self.assertEqual([e["seq"] for e in self.stored(one)], list(range(1, 44)))

    def test_a_slow_disk_is_not_called_a_failure(self):
        """The first screen waits for the records. Until then the app says that it is opening, and shows no empty list."""
        context = self.device()
        other = context.new_page()
        other.goto(self.server.url + "icons/icon.svg")
        other.evaluate("""() => { // still creating the database, for as long as the test wants
            const request = indexedDB.open('site-tally', 1);
            request.onupgradeneeded = () => {
                request.result.createObjectStore('events', { keyPath: ['op', 'dev', 'seq'] });
                const meta = request.result.createObjectStore('meta', { keyPath: 'key' });
                const wait = () => { if (!window.finished) meta.count().onsuccess = wait; };
                wait();
            };
            request.onsuccess = () => request.result.close();
        }""")
        page = context.new_page()
        page.goto(self.server.url)
        expect(page.locator("#opening")).to_be_visible()
        expect(page.locator("#stuck")).to_be_hidden()
        self.assertEqual(page.locator("h1").count(), 0)
        other.evaluate("window.finished = true")
        self.title(page, "Site Tally")
        expect(page.locator("#opening")).to_have_count(0)

    def test_nothing_is_drawn_under_a_finger(self):
        """A button that is replaced while it is held down never hears the tap."""
        context = self.device()
        one, two = self.show(context), self.show(context)
        box = one.get_by_role("link", name="Yeni operasyon").bounding_box()
        one.mouse.move(box["x"] + 20, box["y"] + 20)
        one.mouse.down()
        self.new_operation(two, "Birinci")
        one.wait_for_timeout(300)
        self.assertEqual(one.locator(".op").count(), 0)
        one.mouse.up()
        self.title(one, "Yeni operasyon")
        self.press(one, "Geri")
        expect(one.locator(".op")).to_have_count(1)
        # held somewhere else: the change shows as soon as the finger is gone
        one.mouse.move(3, 300)
        one.mouse.down()
        self.press(two, "Geri")
        self.new_operation(two, "İkinci")
        one.wait_for_timeout(300)
        self.assertEqual(one.locator(".op").count(), 1)
        one.mouse.up()
        expect(one.locator(".op")).to_have_count(2)

    @only_chromium
    @unittest.skipUnless(Path("/proc/self/cmdline").exists(), "finds the browser through /proc")
    def test_records_survive_the_app_being_killed(self):
        """Writes without a pause and kills the browser: everything reported as saved must be there."""
        def start(profile):
            context = self.playwright.chromium.launch_persistent_context(profile, **PHONE)
            return context, self.show(context)

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            before = 0
            for _ in range(3):
                context, page = start(profile)
                reported = []
                page.on("console", lambda m: reported.append(int(m.text)))
                page.evaluate("""() => { (async () => { const db = await import('./js/db.js');
                  for (;;) { const [event] = await db.append('x', 'aa', [{ kind: 'op.new', name: 'A' }]); console.log(event.seq); } })(); }""")
                page.wait_for_timeout(600)
                for _ in range(400):  # a slow disk needs longer for a handful of records
                    if len(reported) > 5:
                        break
                    page.wait_for_timeout(50)
                for entry in Path("/proc").glob("[0-9]*/cmdline"):
                    try:
                        if profile.encode() in entry.read_bytes():
                            os.kill(int(entry.parent.name), signal.SIGKILL)
                    except OSError:
                        pass  # it has ended by itself
                self.assertRaises(Error, page.wait_for_timeout, 5000)
                context, page = start(profile)
                numbers = [event["seq"] for event in self.stored(page)]
                context.close()
                self.assertGreater(len(reported), 5)
                self.assertEqual(numbers, list(range(1, len(numbers) + 1)))
                self.assertGreaterEqual(numbers[-1], reported[-1])
                self.assertGreater(numbers[-1], before)
                before = numbers[-1]


class WebTest(AppTest):
    """Each test has a web server of its own, which can go away or publish a new version."""

    def setUp(self):
        super().setUp()
        self.web = Server()
        self.addCleanup(lambda: self.web.stop())
        self.phone = self.device()

    def visit(self, address=""):
        return self.show(self.phone, address, self.web.url)

    def ready(self, page, build="test-1"):
        """Waits until this build is downloaded and its worker is at work. It only looks: a worker
        that is asked again and again stays busy and never makes room for the next one."""
        page.evaluate("""async (build) => { for (;;) {
          const registration = await navigator.serviceWorker.getRegistration();
          if (await caches.has(`site-tally-files-${build}`) && !registration.installing && !registration.waiting) return;
          await new Promise((r) => setTimeout(r, 20)); } }""", build)

    def build(self, page):
        return self.js(page, "config", "return m.BUILD")

    def caches(self, page):
        return sorted(page.evaluate("caches.keys()"))

    def reload_into(self, page, build):
        """Opens the app again and expects it to move to this build, which takes one more loading."""
        page.reload()
        for _ in range(100):
            try:
                if self.build(page) == build:
                    return
            except Error:
                pass  # it was in the middle of loading
            page.wait_for_timeout(50)
        self.fail(f"still {self.build(page)}")


class Offline(WebTest):
    @only_chromium
    def test_can_be_installed(self):
        page = self.visit()
        found = self.phone.new_cdp_session(page).send("Page.getInstallabilityErrors")["installabilityErrors"]
        # a private window, which this is, cannot install anything; nothing else may stand in the way
        self.assertEqual([e["errorId"] for e in found if e["errorId"] != "in-incognito"], [])

    def test_opens_without_a_connection(self):
        page = self.visit()
        self.new_operation(page)
        self.ready(page)
        self.web.stop()
        page.reload()
        self.title(page, "Tatbikat")
        address = "#" + page.url.split("#")[1]
        page.close()
        page = self.visit(address)
        self.title(page, "Tatbikat")
        self.press(page, "Kişi ekle", "link")
        self.add(page, "Ahmet Örnek")
        self.press(page, "Geri")
        self.press(page, "Geri")
        self.press(page, "Uygulama durumu", "link", exact=False)
        expect(page.locator("dl")).to_contain_text("İnternetsiz açılışHazır")
        self.problems.clear()  # the browser says that it could not look for a new version

    def test_the_offline_list_is_complete(self):
        listed = re.findall(r"^  '(.+)',$", (APP / "sw.js").read_text(), re.M)
        files = [f.relative_to(APP).as_posix() for f in APP.rglob("*") if f.is_file()]
        self.assertEqual(sorted(listed), sorted(["./", *(f for f in files if f != "sw.js")]))


class Updates(WebTest):
    def test_a_new_version_waits_for_the_end_of_the_operation(self):
        page = self.visit()
        self.new_operation(page)
        self.ready(page)
        self.web.build = "test-2"
        page.reload()
        self.ready(page, "test-2")
        page.close()
        page = self.visit()  # closed and opened again: still the version the operation began with
        self.assertEqual(self.build(page), "test-1")
        expect(page.locator("#view")).to_contain_text("Operasyon sürerken kendiliğinden geçilmez")
        self.web.stop()
        page.reload()
        self.title(page, "Site Tally")
        self.assertEqual(self.build(page), "test-1")
        page.locator(".op").click()
        self.press(page, "Operasyonu bitir")
        self.answer(page, "Bitir")
        expect(page.locator(".state")).to_have_text("Bitti")
        self.reload_into(page, "test-2")
        self.title(page, "Tatbikat")
        self.assertEqual(self.caches(page), ["site-tally-files-test-2", "site-tally-state"])
        self.problems.clear()

    def test_a_new_version_can_be_taken_by_hand(self):
        page = self.visit()
        self.new_operation(page)
        self.ready(page)
        self.web.build = "test-2"
        page.reload()
        self.press(page, "Geri")
        with page.expect_navigation():
            self.press(page, "Şimdi geç")
        self.title(page, "Site Tally")
        self.assertEqual(self.build(page), "test-2")
        expect(page.get_by_role("button", name="Şimdi geç")).to_have_count(0)
        expect(page.locator(".op .name")).to_have_text("Tatbikat")

    def test_a_forgotten_operation_does_not_hold_back_new_versions(self):
        page = self.visit()
        self.js(page, "db", "await m.append('x', 'aa', [{ kind: 'op.new', name: 'A' }], new Date(Date.now() - 25 * 3600 * 1000))")
        self.ready(page)
        self.web.build = "test-2"
        page.reload()
        self.ready(page, "test-2")
        self.reload_into(page, "test-2")
        expect(page.locator(".op .name")).to_have_text("A")

    def test_half_a_version_is_not_taken(self):
        page = self.visit()
        self.ready(page)
        old = (APP / "js/config.js").read_bytes().replace(b"__BUILD__", b"test-1")
        for number, changed in enumerate([{"js/roster.js": None}, {"js/config.js": old}]):  # a file is missing, a file is the old one
            with self.subTest(changed):
                self.web.build, self.web.changed = f"half-{number}", changed
                end = page.evaluate("""async () => { const registration = await navigator.serviceWorker.getRegistration();
                  await registration.update(); const worker = registration.installing;
                  return new Promise((done) => { worker.onstatechange = () => done(worker.state); }); }""")
                self.assertEqual(end, "redundant")
                self.assertEqual(self.caches(page), ["site-tally-files-test-1", "site-tally-state"])
                page.reload()
                self.title(page, "Site Tally")
                self.assertEqual(self.build(page), "test-1")
        self.web.build, self.web.changed = "test-2", {}
        page.reload()
        self.ready(page, "test-2")
        self.problems.clear()

    def test_a_version_that_cannot_start_is_replaced(self):
        page = self.visit()
        self.js(page, "db", "await m.append('x', 'aa', [{ kind: 'op.new', name: 'A' }], new Date(0))")
        self.ready(page)
        self.web.build, self.web.changed = "test-2", {"js/main.js": b"throw new Error('broken');"}
        page.reload()
        self.ready(page, "test-2")
        self.reload_into(page, "test-2")  # nobody is at a gate, so it moves on to the broken version
        page.wait_for_load_state()
        expect(page.locator("#stuck")).to_be_hidden()
        page.evaluate("document.getAnimations().forEach((a) => a.finish())")  # after ten seconds
        expect(page.locator("#stuck")).to_be_visible()
        expect(page.locator("#opening")).to_be_hidden()
        self.web.build, self.web.changed = "test-3", {}
        page.reload()
        self.ready(page, "test-3")
        for _ in range(4):
            page.reload()
        self.title(page, "Site Tally")
        self.assertEqual(self.build(page), "test-3")
        expect(page.locator(".op .name")).to_have_text("A")
        self.assertTrue(any("broken" in p for p in self.problems))
        self.problems.clear()


class Install(AppTest):
    OFFER = """(answer) => { const e = new Event('beforeinstallprompt', { cancelable: true });
      e.prompt = async () => { window.prompted = (window.prompted ?? 0) + 1; }; e.userChoice = Promise.resolve({ outcome: answer });
      window.dispatchEvent(e); return e.defaultPrevented; }"""

    def tab(self, agent, **options):
        return self.open(tab=True, user_agent=agent, **options)

    def test_an_app_for_each_device(self):
        for agent, file, steps in ((ANDROID, "site-tally.apk", 3), (WINDOWS, "site-tally-setup.exe", 3), (LINUX, "site-tally.flatpak", 2)):
            with self.subTest(file):
                page = self.tab(agent)
                self.assertEqual(page.get_by_role("link", name="Uygulamayı indir").get_attribute("href"),
                                 f"https://github.com/site-tally/site-tally.github.io/releases/latest/download/{file}")
                expect(page.locator(".steps li")).to_have_count(steps)
                expect(page.locator("#view")).to_contain_text("Bu sayfada açtığınız kayıtlar kurulan uygulamaya geçmez")
                expect(page.get_by_role("link", name="Yeni operasyon")).to_have_count(0)  # installing comes first
                self.press(page, "Kurmadan dene")
                self.new_operation(page)

    def test_mac(self):
        page = self.tab(MAC)
        expect(page.locator(".steps li")).to_have_count(2)
        expect(page.locator(".install")).to_contain_text("Dock'a Ekle")
        expect(page.locator("#view")).to_contain_text("Bu sayfada açtığınız kayıtlar kurulan uygulamaya geçmez")
        expect(page.get_by_role("link", name="Uygulamayı indir")).to_have_count(0)

    def test_one_button(self):
        page = self.tab(CHROMEBOOK)
        self.assertTrue(page.evaluate(self.OFFER, "dismissed"))
        self.press(page, "Yükle")
        page.wait_for_function("window.prompted === 1")
        expect(page.get_by_role("button", name="Yükle")).to_be_enabled()
        expect(page.locator(".steps")).to_have_count(0)
        page.evaluate(self.OFFER, "accepted")
        self.press(page, "Yükle")
        page.wait_for_function("window.prompted === 2")
        page.evaluate("window.dispatchEvent(new Event('appinstalled'))")
        expect(page.locator(".install")).to_have_text("Kuruldu. Artık kendi penceresinde açılır.")

    def test_the_offer_may_come_late(self):
        page = self.tab(CHROMEBOOK)
        self.press(page, "Yükle")
        expect(page.get_by_role("button", name="Hazırlanıyor…")).to_be_disabled()
        page.evaluate(self.OFFER, "accepted")
        page.wait_for_function("window.prompted === 1")

    def test_steps_where_there_is_no_dialog(self):
        page = self.tab(CHROMEBOOK)
        self.press(page, "Yükle")
        expect(page.locator(".steps li")).to_have_count(2)
        expect(page.locator(".install")).to_contain_text("Zaten kurduysanız")

    def test_an_answer_is_not_lost_when_the_screen_is_drawn_again(self):
        page = self.tab(CHROMEBOOK)
        self.press(page, "Yükle")
        self.js(page, "db", "await m.append('x', 'aa', [{ kind: 'op.new', name: 'A' }]); new BroadcastChannel('site-tally').postMessage('changed');")
        expect(page.locator(".op .name")).to_have_text("A")
        expect(page.locator(".steps li")).to_have_count(2)

    def test_iphone(self):
        page = self.tab(IPHONE)
        expect(page.locator(".steps li")).to_have_count(3)
        expect(page.locator(".steps .picture")).to_have_count(3)
        expect(page.get_by_role("button", name="Yükle")).to_have_count(0)
        expect(page.locator("#view")).to_contain_text("Bu sayfada açtığınız kayıtlar kurulan uygulamaya geçmez")
        expect(page.get_by_role("link", name="Yeni operasyon")).to_have_count(0)  # installing comes first
        self.press(page, "Kurmadan dene")
        self.new_operation(page)

    def test_opened_inside_another_app(self):
        page = self.tab(ANDROID.replace("; K)", "; K; wv)"))
        expect(page.locator(".steps")).to_contain_text("başka bir uygulamanın içinde açıldı")
        expect(page.get_by_role("link", name="Yeni operasyon")).to_have_count(0)

    def test_nothing_to_install_once_installed(self):
        page = self.open(user_agent=ANDROID)
        expect(page.get_by_role("link", name="Yeni operasyon")).to_be_visible()
        expect(page.locator(".install")).to_have_count(0)
        self.press(page, "Uygulama durumu", "link", exact=False)
        expect(page.locator("dl")).to_contain_text("KurulumKurulu")

    @only_chromium
    def test_the_report_holds_no_names(self):
        page = self.open(user_agent=ANDROID, permissions=["clipboard-read", "clipboard-write"])
        self.new_operation(page, "Gizli Ad")
        self.paste(page, "Ahmet Örnek - Arama")
        self.press(page, "1 kişiyi ekle")
        self.title(page, "Gizli Ad")
        self.press(page, "Geri")
        self.press(page, "Uygulama durumu", "link", exact=False)
        expect(page.locator("dl")).to_contain_text("1 operasyon, 3 satır")
        self.press(page, "Bu bilgileri kopyala")
        expect(page.locator("#toast")).to_contain_text("Kopyalandı")
        report = page.evaluate("navigator.clipboard.readText()")
        self.assertIn("Tarayıcı: Chrome 151 · Android", report)
        self.assertNotRegex(report, "Ahmet|Örnek|Gizli")

    def test_sending_the_address(self):
        page = self.open()
        page.evaluate("() => { navigator.share = async (data) => { window.sent = data; }; }")
        self.press(page, "Uygulamayı paylaş")
        self.assertEqual(page.evaluate("window.sent.url"), self.server.url)


class Packaged(AppTest):
    """The same files inside an app of their own. android/ and desktop/ have tests of the real ones."""

    def phone(self):
        context = self.device(tab=True, user_agent=ANDROID.replace("; K)", "; K; wv)"))
        context.add_init_script("""window.phone = {
            copy(text) { this.held = text; }, copied() { return this.held; }, share(text) { this.sent = text; },
            read() { return localStorage.file ?? ''; }, replace(text) { localStorage.file = text; },
            append(text) { if (localStorage.full) throw new Error('full'); localStorage.file = this.read() + text; } };""")
        return context

    def packaged(self):
        return self.show(self.phone())

    def with_one_person(self):
        page = self.packaged()
        self.new_operation(page)
        self.paste(page, "Ahmet Örnek - Arama")
        self.press(page, "1 kişiyi ekle")
        self.title(page, "Tatbikat")
        return page

    def status(self, page):
        page.evaluate("location.hash = '#/about'")
        self.title(page, "Uygulama durumu")
        return page.locator("dl")

    def test_what_the_database_loses_comes_back(self):
        page = self.with_one_person()
        before = self.stored(page)
        page.evaluate("""() => new Promise((resolve, reject) => {
            const request = indexedDB.deleteDatabase('site-tally'); request.onsuccess = resolve; request.onerror = reject; })""")
        page.reload()
        self.title(page, "Tatbikat")
        self.assertEqual(self.roster(page), {"Arama": ["Ahmet Örnek"]})
        self.assertEqual(self.stored(page), before)

    def test_what_the_file_loses_comes_back(self):
        page = self.with_one_person()
        whole = page.evaluate("localStorage.file")
        page.evaluate("localStorage.file = localStorage.file.slice(0, -9)")  # the power went while it was written
        self.press(page, "Kişi ekle", "link")
        self.add(page, "Berk Örnek", "Arama")
        lines = """localStorage.file.split('\\n').flatMap((l) => { try { return [JSON.parse(l).seq]; } catch { return []; } }).sort()"""
        page.wait_for_function(f"{lines}.join() === '1,2,4'")  # what comes after the broken line is whole
        page.reload()
        expect(self.status(page)).to_contain_text("Her satır iki ayrı yere yazılır")
        self.assertEqual(page.evaluate(lines), [1, 2, 3, 4])
        self.assertIn(whole.splitlines()[-1], page.evaluate("localStorage.file"))

    def test_a_deleted_operation_leaves_no_names(self):
        page = self.with_one_person()
        self.press(page, "Geri")
        self.new_operation(page, "Kalan")
        self.press(page, "Geri")
        page.locator(".op", has_text="Tatbikat").click()
        self.press(page, "Operasyonu bitir")
        self.press(page, "Bitir")
        self.press(page, "Sil")
        self.press(page, "Kalıcı olarak sil")
        expect(page.locator(".op .name")).to_have_text("Kalan")
        self.assertNotRegex(page.evaluate("localStorage.file"), "Ahmet|Tatbikat")
        self.assertIn("Kalan", page.evaluate("localStorage.file"))
        page.reload()
        expect(page.locator(".op .name")).to_have_text("Kalan")

    def test_no_room_for_the_second_copy(self):
        """It never stands in the way of the record itself, but the status says so."""
        page = self.packaged()
        page.evaluate("localStorage.full = 'yes'")
        self.new_operation(page)
        expect(page.locator("#alarm")).to_be_empty()
        expect(self.status(page)).to_contain_text("İkinci kopya yazılamıyor")
        page.evaluate("localStorage.removeItem('full')")
        page.reload()
        expect(self.status(page)).to_contain_text("1 operasyon, 2 satır")
        expect(self.status(page)).to_contain_text("Her satır iki ayrı yere yazılır")
        self.assertTrue(self.problems)
        self.problems.clear()

    def test_records_that_cannot_be_opened(self):
        context = self.phone()
        context.add_init_script("IDBFactory.prototype.open = () => { throw new DOMException('no', 'UnknownError'); };")
        page = context.new_page()
        page.goto(self.server.url)
        expect(page.locator("#alarm")).to_contain_text("Uygulamayı kaldırmayın")
        expect(page.locator("#view")).to_be_empty()
        self.problems.clear()

    def test_in_the_android_app(self):
        page = self.packaged()
        expect(page.locator(".install")).to_have_count(0)
        self.new_operation(page)
        page.evaluate("phone.copy('Ahmet Örnek - Arama')")
        self.press(page, "Mesajdan yapıştır", "link")
        self.press(page, "Kopyaladığım mesajı yapıştır")
        self.press(page, "1 kişiyi ekle")
        self.press(page, "Geri")
        self.press(page, "Uygulamayı paylaş")
        self.assertRegex(page.evaluate("phone.sent"), r" https://site-tally\.github\.io/$")
        self.press(page, "Uygulama durumu", "link", exact=False)
        expect(page.locator("dl")).to_contain_text("Android uygulaması")
        expect(page.locator("dl")).to_contain_text("İnternetsiz açılışHazır")
        self.press(page, "Bu bilgileri kopyala")
        self.assertIn("1 operasyon, 3 satır", page.evaluate("phone.held"))
        self.assertEqual(page.evaluate("navigator.serviceWorker.getRegistrations().then((r) => r.length)"), 0)


class Rules(AppTest):
    def test_nothing_leaves_the_device(self):
        """No request goes anywhere else, and names are not in addresses or titles, which browsers keep and may copy."""
        page = self.open()
        seen = []
        page.on("framenavigated", lambda f: seen.append(f.url))
        self.new_operation(page, "Gizli Ad")
        self.paste(page, "Ahmet Örnek - Arama")
        self.press(page, "1 kişiyi ekle")
        self.to_team(page)
        self.press(page, "Ahmet Örnek", "link")
        self.title(page, "Kişiyi düzenle")
        self.press(page, "Geri")
        self.press(page, "Geri")
        self.title(page, "Gizli Ad")
        for screen in ("Kayıtlar", "Alanlar"):
            self.press(page, screen, "link")
            self.title(page, screen)
            self.press(page, "Geri")
        self.assertEqual([r for r in self.requests if not r.startswith(self.server.url)], [])
        self.assertGreater(len(seen), 4)
        self.assertNotRegex(" ".join([*seen, page.title(), page.evaluate("JSON.stringify(history.state)")]).lower(), "ahmet|gizli|%")
        self.assertEqual(self.problems, [])
        # Refused by the policy of the page, not just by a network that happens to be missing
        self.assertEqual(page.evaluate("""() => new Promise((done) => {
            addEventListener('securitypolicyviolation', (e) => done(`refused: ${new URL(e.blockedURI).host}`));
            fetch('https://example.org/').then(() => done('sent'), () => setTimeout(done, 1000, 'failed for another reason'));
        })"""), "refused: example.org")
        self.problems.clear()  # each browser words this in its own way, or says nothing

    def test_every_text_is_used_and_every_text_exists(self):
        page = self.open()
        texts = set(page.evaluate("async () => Object.keys((await import('./locales/tr.js')).default)"))
        code = "\n".join(f.read_text() for f in (APP / "js").rglob("*.js"))
        used = set(re.findall(r"'([a-z]+(?:\.[a-z0-9]+)*)'", code))
        self.assertEqual(set(re.findall(r"\bt\('([^']+)'", code)) - texts, set())
        for start, ends in {"role": "search rescue medical logistics management guest", "gear": "helmet goggles ears mask gloves boots",
                            "install.ios": "1 2 3 note", "install.android": "1 2 3 note",
                            "install.inapp": "1 2 note", "install.mac": "1 2 note", "install.windows": "1 2 3 note",
                            "install.linux": "1 2 note", "install.browser": "1 2",
                            "about.installed": "android computer"}.items():
            parts = {f"{start}.{end}" for end in ends.split()}
            self.assertEqual(parts - texts, set())
            used |= parts
        self.assertEqual(texts - used, set())

    def test_one_name(self):
        page = self.open()
        name = self.js(page, "config", "return m.NAME")
        manifest = json.loads((APP / "manifest.webmanifest").read_text())
        self.assertEqual({manifest["name"], manifest["short_name"], page.title()}, {name})
        self.assertLessEqual(len(name), 12)  # longer names are cut under the icon

    def test_colours_can_be_read_in_sunlight(self):
        """Text at 7:1 or better, in both themes."""
        def shine(colour):
            parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            r, g, b = (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in parts)
            return .2126 * r + .7152 * g + .0722 * b
        light, dark = (dict(re.findall(r"--([\w-]+): (#\w{6})", block))
                       for block in re.findall(r":root \{(.*?)\}", (APP / "css/style.css").read_text(), re.S))
        for theme in (light, {**light, **dark}):
            for text, ground in [("ink", "ground"), ("ink", "card"), ("quiet", "ground"), ("quiet", "card"), ("bad", "ground"), ("bad", "card"),
                                 ("on-amber", "amber"), ("on-bad", "bad"), ("on-bar", "bar"), ("ground", "ink")]:
                with self.subTest(f"{text} on {ground}", theme=theme["ground"]):
                    high, low = sorted((shine(theme[text]), shine(theme[ground])), reverse=True)
                    self.assertGreaterEqual((high + .05) / (low + .05), 7)


if __name__ == "__main__":
    unittest.main()
