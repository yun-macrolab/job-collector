import io
import socket
import ssl
import unittest
import urllib.error
from unittest.mock import patch

from collect import http


class Response(io.BytesIO):
    status = 200


class RetryTests(unittest.TestCase):
    def run_request(self, effects):
        clock = [0.0]
        def sleep(seconds):
            clock[0] += seconds
        with patch.object(http.urllib.request, 'urlopen', side_effect=effects) as opened, \
             patch.object(http.time, 'sleep', side_effect=sleep), \
             patch.object(http.time, 'monotonic', side_effect=lambda: clock[0]):
            try:
                value = http.get('https://example.invalid', {'user_agent': 'test', 'enable_network': True})
            except http.AdapterError:
                value = None
        return value, opened.call_count, clock[0]

    def test_transient_then_success(self):
        self.assertEqual(self.run_request([urllib.error.URLError(socket.gaierror()), Response(b'ok')]), ('ok', 2, 1))

    def test_final_failure(self):
        self.assertEqual(self.run_request([TimeoutError()] * 3), (None, 3, 3))

    def test_empty_success(self):
        self.assertEqual(self.run_request([Response(b'')]), ('', 1, 0))

    def test_permanent(self):
        errors = [urllib.error.URLError(ssl.SSLCertVerificationError()),
                  urllib.error.HTTPError('secret', 403, 'secret', {}, None),
                  UnicodeDecodeError('utf8', b'x', 0, 1, 'bad')]
        for error in errors:
            with self.subTest(error=type(error)):
                self.assertEqual(self.run_request([error]), (None, 1, 0))

    def test_retry_after_budget(self):
        error = urllib.error.HTTPError('secret', 429, 'secret', {'Retry-After': '60'}, None)
        self.assertEqual(self.run_request([error]), (None, 1, 0))

    def test_retry_after_respected(self):
        error = urllib.error.HTTPError('secret', 503, 'secret', {'Retry-After': '4'}, None)
        self.assertEqual(self.run_request([error, Response(b'ok')]), ('ok', 2, 4))

    def test_wait_overshoot_does_not_request_again(self):
        with patch.object(http.urllib.request, 'urlopen', side_effect=TimeoutError()) as opened, \
             patch.object(http.time, 'sleep'), \
             patch.object(http.time, 'monotonic', side_effect=[0, 0, 1, 26]):
            with self.assertRaises(http.AdapterError):
                http.get('https://example.invalid', {'user_agent': 'test', 'enable_network': True})
        self.assertEqual(opened.call_count, 1)
