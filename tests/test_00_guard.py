import unittest.mock
"""Block networking and child processes before loading project tests."""
import ssl
import socket
import subprocess
def blocked(*args, **kwargs):
    raise AssertionError('Offline tests forbid external operations')
socket.socket = blocked
socket.create_connection = blocked
subprocess.Popen = blocked
