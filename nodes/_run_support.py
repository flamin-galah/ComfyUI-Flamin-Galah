"""Shared run support: progress display, run info and HTTP retry.

Progress uses ComfyUI's ProgressBar when available and is a no-op
outside ComfyUI (tests, imports). Retries cover transient failures
only: connection errors, timeouts and HTTP 429/5xx responses.
"""

import json
import re
from pathlib import Path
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


def pack_version():
    """Version from pyproject.toml, so the stamp cannot drift."""
    try:
        text = (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(
            encoding="utf-8"
        )
        match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
        if match:
            return match.group(1)
    except Exception:
        pass
    return "unknown"


def format_run_info(mode, image_count, models, prompt, elapsed):
    images = f"{image_count} image" + ("s" if image_count != 1 else "")
    model_text = " + ".join(models) if models else "no model"
    return (
        f"{mode} · {images} · {model_text} · "
        f"{len(prompt):,} chars · {elapsed:.1f}s · v{pack_version()}"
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


def friendly_ollama_error(error, ollama_url, model):
    """Turn an Ollama failure into an actionable message."""
    if isinstance(error, urllib.error.HTTPError):
        if error.code == 404:
            return (
                f"Ollama does not have the model '{model}' installed. "
                f"Run: ollama pull {model}"
            )
        if error.code == 400:
            return (
                f"Ollama rejected the request for model '{model}' (HTTP 400). "
                "The model may not accept images, or the prompt may exceed "
                "its context. Try a vision-capable model or fewer images."
            )
        return f"Ollama returned HTTP {error.code} for model '{model}'."
    if isinstance(error, urllib.error.URLError):
        return (
            f"Could not reach Ollama at {ollama_url}. Check Ollama is "
            f"running and the URL is right. Error: {error}"
        )
    if "empty content" in str(error):
        return (
            f"Ollama model '{model}' returned an empty reply. Thinking "
            "models can do this on very large prompts despite think:false; "
            "try fewer images, shorter directions, or a different model."
        )
    return f"Ollama call failed: {error}"


def friendly_grok_error(error):
    """Turn a Grok API failure into an actionable message."""
    if isinstance(error, urllib.error.HTTPError):
        if error.code == 401:
            return (
                "Grok rejected the API key (HTTP 401). Check the api_key "
                "widget or the XAI_API_KEY environment variable."
            )
        if error.code == 429:
            return (
                "Grok rate limit hit (HTTP 429). Wait a minute, or check "
                "your xAI credits and limits."
            )
        body = ""
        try:
            body = error.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        return f"Grok API HTTP {error.code}: {body}"
    if isinstance(error, urllib.error.URLError):
        return f"Could not reach the Grok API. Error: {error}"
    if "empty content" in str(error):
        return "Grok returned an empty reply. Try again, or shorten the directions."
    return f"Grok call failed: {error}"


def split_image_batches(images, cap=8):
    """Expand IMAGE batches into individual subject images.

    A batch of N stills on one socket becomes N subjects, in order,
    followed by the next socket's images. Capped at `cap` subjects;
    extras are dropped with a console note. Single images pass
    through unchanged.
    """
    expanded = []
    for image in images:
        if image is None:
            continue
        count = getattr(image, "shape", (1,))[0]
        if count == 0:
            continue
        if count == 1:
            expanded.append(image)
        else:
            for index in range(count):
                try:
                    expanded.append(image[index:index + 1])
                except Exception:
                    expanded.append(image)
                    break
    if len(expanded) > cap:
        print(
            f"[Flamin Galah] {len(expanded)} images supplied; "
            f"using the first {cap} subjects."
        )
        expanded = expanded[:cap]
    return expanded
