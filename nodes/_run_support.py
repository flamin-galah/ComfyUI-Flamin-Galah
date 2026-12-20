"""Shared run support: progress, run info, HTTP retry, steering.

Progress uses ComfyUI's ProgressBar when available and is a no-op
outside ComfyUI (tests, imports). Retries cover transient failures
only: connection errors, timeouts and HTTP 429/5xx responses.
"""

import json
import threading
import time
import urllib.error
import urllib.request

try:
    from comfy.utils import ProgressBar
except Exception:  # outside ComfyUI
    ProgressBar = None

_RETRY_DELAYS = (2, 5)  # seconds between attempts; 3 attempts total
_RETRY_HTTP_CODES = {429, 500, 502, 503, 504}


class NodeProgress:
    """Coarse per-call progress: each model call advances the bar."""

    def __init__(self):
        self._bar = ProgressBar(100) if ProgressBar is not None else None
        self._value = 0
        self._lock = threading.Lock()
        if self._bar is not None:
            self._bar.update_absolute(0, 100)

    def tick(self):
        with self._lock:
            self._value = min(90, self._value + 15)
            if self._bar is not None:
                self._bar.update_absolute(self._value, 100)

    def finish(self):
        with self._lock:
            self._value = 100
            if self._bar is not None:
                self._bar.update_absolute(100, 100)


def format_run_info(mode, image_count, models, prompt, elapsed):
    images = f"{image_count} image" + ("s" if image_count != 1 else "")
    model_text = " + ".join(models) if models else "no model"
    return (
        f"{mode} · {images} · {model_text} · "
        f"{len(prompt):,} chars · {elapsed:.1f}s"
    )


def post_json_with_retry(url, data, headers, timeout, label):
    """POST JSON, retrying transient failures with backoff.

    Returns the parsed JSON response. Non-transient HTTP errors raise
    immediately; exhausted transient failures raise RuntimeError.
    """
    last_error = None
    for attempt in range(len(_RETRY_DELAYS) + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in _RETRY_HTTP_CODES:
                raise
            last_error = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last_error = e
        if attempt < len(_RETRY_DELAYS):
            delay = _RETRY_DELAYS[attempt]
            print(
                f"[Flamin Galah] {label} failed ({last_error}); "
                f"retrying in {delay}s (attempt {attempt + 2} of "
                f"{len(_RETRY_DELAYS) + 1})."
            )
            time.sleep(delay)
    raise RuntimeError(
        f"{label} failed after {len(_RETRY_DELAYS) + 1} attempts: {last_error}"
    ) from last_error


def steering_block(duration_seconds=0, avoid="", subject_roles="", image_count=0):
    """Writer-steering lines for duration, avoid and subject roles.

    Returns "" when nothing is set, so default runs are unchanged.
    The avoid list and roles steer the writer only; they must never
    appear as sections in the finished H3 prompt.
    """
    lines = []
    try:
        duration = int(duration_seconds or 0)
    except (TypeError, ValueError):
        duration = 0
    if duration > 0:
        duration = max(4, min(15, duration))
        lines.append(
            f"Shot duration: about {duration} seconds. State this in the "
            f"shot description (for example, 'The shot lasts about "
            f"{duration} seconds.')."
        )
    avoid_text = (avoid or "").strip()
    if avoid_text:
        lines.append(
            f"Avoid: {avoid_text}. Do not include, describe or mention "
            "the avoided content anywhere in the output, and do not "
            "mention this avoid instruction itself."
        )
    role_lines = [
        line.strip() for line in (subject_roles or "").splitlines() if line.strip()
    ]
    if role_lines and image_count >= 2:
        for index, role in enumerate(role_lines[:image_count], start=1):
            lines.append(
                f"<Subject {index}> (from <Picture {index}>) is: {role}. "
                "Use this name and role for that subject throughout."
            )
    elif role_lines and image_count == 1:
        lines.append(
            f"The subject is: {role_lines[0]}. Use this name and role "
            "for the subject throughout."
        )
    return "\n".join(lines)
