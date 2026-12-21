"""Persistent cache for vision-model image descriptions.

Describing the same still again is the slowest part of re-running a
workflow after tweaking directions, so descriptions are reused across
runs and ComfyUI restarts. The cache key covers the encoded image,
model, temperature and instruction text, so changing any of them
re-describes. Shared by all Flamin Galah vision nodes.

Entries live in memory and in a small JSON file beside this module
(override with FLAMIN_GALAH_CACHE_FILE). Disk problems never break a
run: they just fall back to the in-memory cache.
"""

import hashlib
import json
import os
import threading
from collections import OrderedDict
from pathlib import Path

_MAX_ENTRIES = 256
_cache = OrderedDict()
_lock = threading.Lock()
_loaded = False


def _cache_path():
    override = os.environ.get("FLAMIN_GALAH_CACHE_FILE")
    if override:
        return Path(override)
    return Path(__file__).resolve().parent / ".description_cache.json"


def _load_locked():
    global _loaded
    if _loaded:
        return
    _loaded = True
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
    except Exception:
        return
    if isinstance(data, dict):
        for key, value in list(data.items())[-_MAX_ENTRIES:]:
            if isinstance(key, str) and isinstance(value, str):
                _cache[key] = value


def _save_locked():
    try:
        path = _cache_path()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(_cache)), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        pass  # in-memory cache still works


def cache_key(*parts):
    digest = hashlib.sha256()
    for part in parts:
        digest.update(str(part).encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()


def get(key):
    with _lock:
        _load_locked()
        value = _cache.get(key)
        if value is not None:
            _cache.move_to_end(key)
        return value


def put(key, value):
    with _lock:
        _load_locked()
        _cache[key] = value
        _cache.move_to_end(key)
        while len(_cache) > _MAX_ENTRIES:
            _cache.popitem(last=False)
        _save_locked()
