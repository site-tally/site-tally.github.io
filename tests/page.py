"""What the tests of the real apps (android/, desktop/) share: a list to paste, and the way into the page."""
import json
import time
import urllib.request

import websocket

MESSAGE = """Kurtarma:
1- Ahmet Örnek
2- Berk Örnek 0500 000 00 00
Arama: Ceren Örnek, Deniz Örnek
Elif Örnek - Medikal
İpek Örnek (misafir) - Örnek Belediyesi"""
HELP = """const until = async (what) => { for (let i = 0; i < 400; i++) { const v = what(); if (v) return v; await new Promise((r) => setTimeout(r, 25)); }
    throw new Error('did not happen: ' + what); };
  const $ = (q) => document.querySelector(q);
  const title = (text) => until(() => $('h1')?.textContent === text);
  const spot = (q) => { const r = $(q).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; };
  const press = (text) => [...document.querySelectorAll('button, a')].find((e) => e.textContent.trim() === text).click();
"""


def wait(what, seconds=30):
    end, last = time.time() + seconds, None
    while time.time() < end:
        try:
            last = what()
        except OSError as problem:  # not there yet
            last = problem
        if last and not isinstance(last, OSError):
            return last
        time.sleep(.3)
    raise AssertionError(f"did not happen within {seconds} s: {last!r}")


class DevTools:
    """A page of Chromium's engine, reached through a port on this computer."""

    def __init__(self, port, address):
        def page():
            pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=5))
            return next((p["webSocketDebuggerUrl"] for p in pages if p["type"] == "page" and address in p["url"]), None)

        self.socket = websocket.create_connection(wait(page), suppress_origin=True, timeout=30)
        self.number = 0

    def send(self, method, **params):
        self.number += 1
        self.socket.send(json.dumps({"id": self.number, "method": method, "params": params}))

    def call(self, method, **params):
        """Sends a command and waits for the answer."""
        self.send(method, **params)
        while (answer := json.loads(self.socket.recv())).get("id") != self.number:
            pass
        if "error" in answer:  # for one, the page was just being replaced
            raise ConnectionError(answer["error"]["message"])
        return answer["result"]

    def js(self, code):
        """Runs code in the page and gives back what it returns."""
        result = self.call("Runtime.evaluate", expression=f"(async () => {{ {HELP} {code} }})()", awaitPromise=True, returnByValue=True, userGesture=True)
        if "exceptionDetails" in result:
            raise AssertionError(result["exceptionDetails"]["exception"].get("description"))
        return result["result"].get("value")

    def close(self):
        self.socket.close()
