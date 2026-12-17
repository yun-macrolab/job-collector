
import urllib.error
import urllib.request

import ssl
import socket
import errno
import time
from email.utils import parsedate_to_datetime


def _retry_delay(error, attempt, now):
    """Allowlisted transport failures only; never retry certificate failures."""
    chain, pending = [], [error]
    while pending:
        item = pending.pop()
        if not isinstance(item, BaseException) or any(item is x for x in chain):
            continue
        chain.append(item)
        pending.extend((item.__cause__, item.__context__, getattr(item, 'reason', None)))
    if any(isinstance(x, ssl.SSLError) for x in chain):
        return None
    for item in chain:
        if isinstance(item, urllib.error.HTTPError):
            if item.code not in (429, 500, 502, 503, 504):
                return None
            value = item.headers.get('Retry-After') if item.headers else None
            if value is not None:
                try:
                    delay = float(int(value)) if value.strip().isdigit() else parsedate_to_datetime(value).timestamp() - now
                    return max(0, delay, 2 ** attempt)
                except (ValueError, TypeError, OverflowError):
                    return None  # cannot safely honor an invalid server instruction
            return 2 ** attempt
    allowed = {errno.ECONNRESET, errno.ECONNREFUSED, errno.ECONNABORTED,
               errno.ETIMEDOUT, errno.ENETUNREACH, errno.EHOSTUNREACH}
    if any(isinstance(x, (TimeoutError, socket.gaierror)) or
           isinstance(x, OSError) and x.errno in allowed for x in chain):
        return 2 ** attempt
    return None


class AdapterError(Exception):

    def __init__(self, source: str, msg: str):
        super().__init__(f'[{source}] {msg}')
        self.source = source
        self.msg = msg

def get(url: str, cfg: dict, timeout: int=25, source: str='http') -> str:
    if cfg.get('enable_network') is not True:
        raise AdapterError(source, 'Network is disabled')
    req = urllib.request.Request(url, headers={'User-Agent': cfg['user_agent']})
    return _open(req, url, timeout, source)

def post(url: str, cfg: dict, data: bytes=b'', timeout: int=25, source: str='http') -> str:
    if cfg.get('enable_network') is not True:
        raise AdapterError(source, 'Network is disabled')
    req = urllib.request.Request(url, data=data, method='POST', headers={'User-Agent': cfg['user_agent'], 'Content-Type': 'application/x-www-form-urlencoded'})
    return _open(req, url, timeout, source)

def _open(req, url: str, timeout: int, source: str) -> str:
    # One retry owner, per request. The deadline includes requests and waits.
    deadline = time.monotonic() + min(30, timeout)
    for attempt in range(3):
        try:
            return _once(req, url, max(0.001, min(timeout, deadline - time.monotonic())), source)
        except AdapterError as error:
            delay = _retry_delay(error, attempt, time.time())
            if attempt == 2 or delay is None or delay >= deadline - time.monotonic():
                raise
            time.sleep(delay)
            if time.monotonic() >= deadline:
                raise


def _once(req, url: str, timeout: float, source: str) -> str:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if not 200 <= r.status < 300:
                raise AdapterError(source, f"HTTP {r.status}")
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        e.close()
        raise AdapterError(source, f"HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError) as e:
        raise AdapterError(source, type(e).__name__) from e
