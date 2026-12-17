import ssl
import socket
import subprocess
import unittest
from pathlib import Path
def blocked(*a, **k):
    raise AssertionError('External access forbidden in tests')
socket.socket = blocked
socket.create_connection = blocked
subprocess.Popen = blocked
import demo
import deadline
from common import load_config
from collect import http, inthiswork
from notify import send_telegram, NotifyError
from dedup import signature, same

class OfflineTests(unittest.TestCase):
    def test_demo(self):
        self.assertIn('신규 3건 → 추천 1', demo.run())
    def test_deadline(self):
        self.assertEqual(deadline.parse('마감: 2030-01-07', ref='2030-01-01'), '2030-01-07')
    def test_dedup(self):
        self.assertTrue(same(signature('가상회사','개발 신입'),signature('가상회사','개발 신입')))
        self.assertFalse(same(signature('가상회사','개발 신입'),signature('가상회사','개발 경력')))
    def test_parser(self):
        self.assertEqual(inthiswork.parse_posts('[]'), [])
    def test_network_disabled(self):
        with self.assertRaises(http.AdapterError): http.get('https://example.invalid',load_config())
    def test_notification_disabled(self):
        with self.assertRaises(NotifyError): send_telegram('synthetic',{})
    def test_local_config_ignored(self):
        p=Path(__file__).resolve().parents[1]/'config.local.json'
        self.assertFalse(p.exists())
        try:
            p.write_text('{"enable_network": true}',encoding='utf-8')
            self.assertFalse(load_config()['enable_network'])
        finally: p.unlink()
