"""Who is asking, and how often. Client address per PRD K14, and a per-address rate limit.

The app runs behind Traefik on a private Docker network, and Traefik sits behind Cloudflare. A
cf-connecting-ip header is believed only when the hop Traefik saw is a Cloudflare address; anyone else
could write that header. Ranges and limits come from config/api.json.
"""

from __future__ import annotations

import ipaddress
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from functools import cache

from starlette.requests import Request

from nyata import config


def _nets(cidrs: list[str]) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    return tuple(ipaddress.ip_network(c) for c in cidrs)


@cache
def _trusted():
    return _nets(config.load("api")["client_ip"]["trusted_proxies"])


@cache
def _cloudflare():
    cf = config.load("api")["client_ip"]["cloudflare"]
    return _nets(cf["ipv4"] + cf["ipv6"])


def _ip(text: str | None):
    try:
        return ipaddress.ip_address((text or "").strip())
    except ValueError:
        return None


def _within(ip, nets) -> bool:
    return ip is not None and any(ip.version == n.version and ip in n for n in nets)


def client_ip(request: Request) -> str:
    """The visitor's address as far as it can be trusted."""
    peer = request.client.host if request.client else ""
    hop = peer
    if _within(_ip(peer), _trusted()):
        forwarded = [p for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if forwarded:
            hop = forwarded[-1].strip()
    if _within(_ip(hop), _cloudflare()):
        visitor = _ip(request.headers.get("cf-connecting-ip"))
        if visitor is not None:
            return str(visitor)
    return hop or "unknown"


class RateLimiter:
    """Sliding window: at most `requests` per `window_s` seconds per address. One process, in memory."""

    def __init__(
        self, requests: int, window_s: float, max_tracked: int, clock: Callable[[], float] = time.monotonic
    ):
        self.requests, self.window_s, self.max_tracked, self.clock = requests, window_s, max_tracked, clock
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def hit(self, key: str) -> float:
        """Record one request. Returns 0 when allowed, else seconds until the next one is allowed."""
        now = self.clock()
        with self._lock:
            hits = self._hits.pop(key, None) or deque()
            while hits and now - hits[0] >= self.window_s:
                hits.popleft()
            self._hits[key] = hits
            while len(self._hits) > self.max_tracked:
                self._hits.popitem(last=False)
            if len(hits) >= self.requests:
                return max(self.window_s - (now - hits[0]), 0.001)
            hits.append(now)
            return 0.0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def from_config() -> RateLimiter:
    rl = config.load("api")["rate_limit"]
    return RateLimiter(rl["requests"], rl["window_s"], rl["max_tracked_ips"])


def limited_path(path: str) -> bool:
    return any(path.startswith(p) for p in config.load("api")["rate_limit"]["path_prefixes"])
