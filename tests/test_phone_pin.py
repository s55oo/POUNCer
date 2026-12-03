"""Phone PIN ([web] pin_key, v0.7.252): a phone enters it once, then keeps a pass."""

import json
import unittest
import urllib.error
import urllib.parse
import urllib.request
from unittest import mock

import pouncer.web as webmod
from pouncer.web import WebServer, pass_ok, phone_pass, pin_key

PHONE = "a1b2c3d4e5f6a7b8c9d0"


class PinMath(unittest.TestCase):
    def test_pass(self) -> None:
        key = pin_key("4711")
        self.assertEqual(pin_key(""), b"")
        p = phone_pass(key, PHONE)
        self.assertTrue(pass_ok(key, p))
        self.assertFalse(pass_ok(pin_key("4712"), p))         # a new PIN cancels it
        self.assertFalse(pass_ok(key, p[:-1] + ("0" if p[-1] != "0" else "1")))
        self.assertFalse(pass_ok(key, "short." + p.split(".")[1]))
        self.assertFalse(pass_ok(b"", p))


class PinServer(unittest.TestCase):
    def setUp(self) -> None:
        self.keys = []
        self.web = WebServer("127.0.0.1", 0, lambda: {"spots": []},
                             lambda *a: None, self.keys.append)
        self.web.start()
        self.url = f"http://127.0.0.1:{self.web.port}"
        self.web.set_phone_control("all")
        self.remote = mock.patch.object(webmod._Handler, "_local_client", lambda self: False)

    def tearDown(self) -> None:
        self.web.stop()

    def _token(self) -> str:
        with urllib.request.urlopen(self.url + "/api/session", timeout=30) as r:
            return json.load(r)["token"]

    def _post(self, path, body=None, phone=None):
        h = {"X-POUNCer-Token": self._token()}
        if phone:
            h["X-POUNCer-Phone"] = phone
        data = None
        if body is not None:
            data = urllib.parse.urlencode(body).encode()
            h["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(self.url + path, data=data, method="POST", headers=h)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_no_pin_as_before(self) -> None:
        with self.remote:
            self.assertEqual(self._post("/api/key?key=F2")[0], 200)
        self.assertEqual(self.keys, ["F2"])

    def test_phone_needs_pin_once(self) -> None:
        self.web.set_pin_key(pin_key("4711"))
        with self.remote:
            code, j = self._post("/api/key?key=F2")
            self.assertEqual((code, j["error_code"]), (403, "pin"))
            code, j = self._post("/api/pin", {"pin": "1234", "id": PHONE})
            self.assertEqual((code, j["error_code"]), (403, "pin_wrong"))
            code, j = self._post("/api/pin", {"pin": "4711", "id": PHONE})
            self.assertEqual(code, 200)
            ok = j["pass"]
            self.assertEqual(self._post("/api/key?key=F3", phone=ok)[0], 200)
            self.assertEqual(self._post("/api/minsnr?db=0", phone="x.y")[0], 403)
            with urllib.request.urlopen(self.url + "/api/spots", timeout=30) as r:
                self.assertTrue(json.load(r)["pin"])
            self.web.set_pin_key(pin_key("9999"))             # new PIN: asks again
            self.assertEqual(self._post("/api/key?key=F4", phone=ok)[0], 403)
        self.assertEqual(self._post("/api/key?key=F5")[0], 200)   # this PC: never a PIN
        self.assertEqual(self.keys, ["F3", "F5"])

    def test_wrong_pins_wait(self) -> None:
        self.web.set_pin_key(pin_key("4711"))
        with self.remote:
            for _ in range(webmod.PIN_TRIES):
                self.assertEqual(self._post("/api/pin", {"pin": "0000", "id": PHONE})[0], 403)
            code, j = self._post("/api/pin", {"pin": "4711", "id": PHONE})
            self.assertEqual((code, j["error_code"]), (429, "pin_wait"))

    def test_page_has_pin_prompt(self) -> None:
        with urllib.request.urlopen(self.url + "/", timeout=30) as r:
            page = r.read().decode()
        self.assertIn("X-POUNCer-Phone", page)
        self.assertIn("askPin", page)


if __name__ == "__main__":
    unittest.main()
