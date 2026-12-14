"""Smoke tests: buttons are collected, the page is served and foreign requests are refused.
Windows only, like the server. Nothing is pasted anywhere."""
import http.client, pathlib, sys, threading, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import server  # noqa: E402

server.PORT = 8799  # do not collide with a running remote


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", server.PORT), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def call(self, method, path, headers=None, body=None):
        con = http.client.HTTPConnection("127.0.0.1", server.PORT, timeout=10)
        con.request(method, path, body=body, headers=headers or {})
        res = con.getresponse()
        data = res.read()
        con.close()
        return res.status, data

    def test_page_and_buttons(self):
        status, page = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b'id="grid"', page)
        status, items = self.call("GET", "/items")
        self.assertEqual(status, 200)
        self.assertIn(b'"a:Plan"', items)

    def test_foreign_host_is_refused(self):
        self.assertEqual(self.call("GET", "/", {"Host": "evil.example"})[0], 403)

    def test_post_needs_the_dashboard_header(self):
        self.assertEqual(self.call("POST", "/insert", body="compact")[0], 403)

    def test_unknown_button(self):
        self.assertEqual(self.call("POST", "/insert", {"X-Dashboard": "1"}, "no-such-button")[0], 404)

    def test_inserted_words_follow_language(self):
        connector = {"id": "c:Figma", "kind": "connector", "label": "Figma"}
        self.assertEqual(server.insert_text(connector, "en"), "Use Figma: ")
        self.assertEqual(server.insert_text(connector, None), "Use Figma: ")
        self.assertEqual(server.insert_text({"id": "compact", "kind": "command", "label": "compact"}, "tr"), "/compact ")


if __name__ == "__main__":
    unittest.main()
