"""Loading a link must fail with a clear message, never a server error, on bad input or odd servers."""
import email.message, http.client, socket, unittest, urllib.error
from unittest import mock

from chatify import fetch

PUBLIC = [(2, 1, 6, "", ("93.184.216.34", 80))]


class _Headers:
    def __init__(self, ctype, charset):
        self.ctype, self.charset = ctype, charset

    def get(self, key, default=None):
        return self.ctype if key == "Content-Type" else default

    def get_content_charset(self):
        return self.charset


class _Response:
    def __init__(self, body=b"hello world", ctype="text/plain", charset=None, read_error=None):
        self.headers, self.body, self.read_error = _Headers(ctype, charset), body, read_error

    def read(self, n):
        if self.read_error:
            raise self.read_error
        return self.body[:n]


class _Opener:
    def __init__(self, response=None, error=None):
        self.response, self.error = response, error

    def open(self, request, timeout=0):
        if self.error:
            raise self.error
        return self.response


class UrlLoaderBadInput(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(socket, "getaddrinfo", return_value=PUBLIC)
        patcher.start()
        self.addCleanup(patcher.stop)

    def load(self, url="http://example.com/", **kwargs):
        return fetch.load(url, opener=_Opener(_Response(**kwargs)))

    def test_unknown_charset_is_read_as_utf8(self):
        self.assertEqual(self.load(charset="no-such-charset"), ("example.com", "hello world"))

    def test_unknown_charset_keeps_non_ascii_text(self):
        name, text = self.load(body="caf\u00e9 menu".encode("utf-8"), charset="x-made-up")
        self.assertEqual(text, "caf\u00e9 menu")

    def test_known_charset_still_decodes(self):
        name, text = self.load(body="caf\u00e9".encode("latin-1"), charset="latin-1")
        self.assertEqual(text, "caf\u00e9")

    def test_plain_page_still_loads(self):
        self.assertEqual(self.load(), ("example.com", "hello world"))

    def test_space_in_link_is_a_clear_error(self):
        with self.assertRaises(ValueError) as caught:
            fetch.load("http://example.com/a b")
        self.assertIn("spaces", str(caught.exception))

    def test_newline_in_link_is_a_clear_error(self):
        with self.assertRaises(ValueError):
            fetch.load("http://example.com/a\nb")

    def test_tab_and_delete_characters_are_refused(self):
        for url in ("http://example.com/a\tb", "http://example.com/a\x7fb"):
            with self.assertRaises(ValueError, msg=repr(url)):
                fetch.load(url)

    def test_invalid_url_from_the_http_library_becomes_value_error(self):
        with self.assertRaises(ValueError) as caught:
            fetch.load("http://example.com/", opener=_Opener(error=http.client.InvalidURL("bad")))
        self.assertEqual(str(caught.exception), "Could not fetch that page")

    def test_bad_status_line_becomes_value_error(self):
        with self.assertRaises(ValueError):
            fetch.load("http://example.com/", opener=_Opener(error=http.client.BadStatusLine("junk")))

    def test_incomplete_read_becomes_value_error(self):
        response = _Response(read_error=http.client.IncompleteRead(b"par"))
        with self.assertRaises(ValueError):
            fetch.load("http://example.com/", opener=_Opener(response))

    def test_dropped_connection_while_reading_becomes_value_error(self):
        response = _Response(read_error=ConnectionResetError())
        with self.assertRaises(ValueError):
            fetch.load("http://example.com/", opener=_Opener(response))

    def test_url_error_still_becomes_value_error(self):
        with self.assertRaises(ValueError):
            fetch.load("http://example.com/", opener=_Opener(error=urllib.error.URLError("down")))

    def test_redirect_to_a_link_with_a_space_is_refused(self):
        headers = email.message.Message(); headers["Location"] = "/next page"
        redirect = urllib.error.HTTPError("http://example.com/", 302, "Found", headers, None)
        with self.assertRaises(ValueError):
            fetch.load("http://example.com/", opener=_Opener(error=redirect))

    def test_private_hosts_are_still_blocked(self):
        with mock.patch.object(socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 80))]):
            with self.assertRaises(ValueError):
                fetch.load("http://example.com/")


if __name__ == "__main__":
    unittest.main()
