"""Session cache for vision-model image descriptions.

Describing the same still again is the slowest part of re-running a
workflow after tweaking directions, so descriptions are reused within
the ComfyUI session. The cache key covers the encoded image, model,
temperature and instruction text, so changing any of them re-describes.
Shared by all Flamin Galah vision nodes; cleared when ComfyUI restarts.
"""

import hashlib
import threading
from collections import OrderedDict

_MAX_ENTRIES = 64
_cache = OrderedDict()
_lock = threading.Lock()


def cache_key(*parts):
    digest = hashlib.sha256()
    for part in parts:
        digest.update(str(part).encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()


def get(key):
    with _lock:
        value = _cache.get(key)
        if value is not None:
            _cache.move_to_end(key)
        return value


def put(key, value):
    with _lock:
        _cache[key] = value
        _cache.move_to_end(key)
        while len(_cache) > _MAX_ENTRIES:
            _cache.popitem(last=False)
