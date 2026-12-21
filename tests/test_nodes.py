"""Mocked unit tests for the Flamin Galah nodes.

No ComfyUI, Ollama or Grok needed: torch/numpy/PIL are stubbed and
every model call is faked. Run with: python -m unittest discover tests
"""

import importlib.util
import json
import pathlib
import sys
import types
import unittest
import urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent

for _name in ("torch", "numpy", "PIL", "PIL.Image"):
    if _name not in sys.modules:
        try:
            __import__(_name)
        except Exception:
            sys.modules[_name] = types.ModuleType(_name)


def load(module_name, relative_path):
    spec = importlib.util.spec_from_file_location(module_name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ollama = load("fg_ollama", "nodes/node_image_prompt_builder_ollama.py")
grok = load("fg_grok", "nodes/node_image_prompt_builder_grok.py")
director = load("fg_director", "nodes/node_prompt_director_ollama.py")
run_support = load("fg_run_support", "nodes/_run_support.py")
cache = load("fg_cache", "nodes/_description_cache.py")


class FakeImage:
    shape = (1, 8, 8, 3)


REF2VA_CORE = (
    "subject_definitions:\n"
    "<Subject 1> is Julie in <Picture 1>. <Subject 2> is Ron in <Picture 2>.\n\n"
    "summary:\n[reference generation] <Subject 1> and <Subject 2> meet.\n\n"
    "retention_analysis:\n"
    "<Subject 1> (appears in [Shot 1]): fully_preserved - retained.\n"
    "<Subject 2> (appears in [Shot 1]): fully_preserved - retained.\n\n"
    "detailed_description:\nWarm light. [Shot 1] They smile."
)


class RegistrationTests(unittest.TestCase):
    def test_three_nodes_registered(self):
        for module, class_name in (
            (ollama, "FlaminGalahImageDescriber"),
            (grok, "FlaminGalahGrokImageDescriber"),
            (director, "FlaminGalahNSFWPromptGenerator"),
        ):
            self.assertIn(class_name, module.NODE_CLASS_MAPPINGS)

    def test_builders_have_eight_image_sockets(self):
        for cls in (ollama.FlaminGalahImageDescriber,
                    grok.FlaminGalahGrokImageDescriber):
            optional = cls.INPUT_TYPES()["optional"]
            for index in range(1, 9):
                self.assertIn(f"image_{index}", optional)

    def test_no_removed_fields(self):
        # duration/avoid/subject_roles were removed in 2.1.1 at the
        # maintainer's request; guard against them creeping back.
        for cls in (ollama.FlaminGalahImageDescriber,
                    grok.FlaminGalahGrokImageDescriber):
            optional = cls.INPUT_TYPES()["optional"]
            for field in ("duration_seconds", "avoid", "subject_roles"):
                self.assertNotIn(field, optional)


class ThinkFlagTests(unittest.TestCase):
    """Thinking models must get think:false or they return empty content."""

    def _capture(self, module, node):
        captured = {}

        def fake_post(url, data, headers, timeout, label):
            captured.update(json.loads(data))
            return {"message": {"content": "ok"}}

        original = module._run_support.post_json_with_retry
        module._run_support.post_json_with_retry = fake_post
        try:
            result = node._call_ollama(
                "hi", "http://localhost:11434", "test-model", 0.2, "sys"
            )
        finally:
            module._run_support.post_json_with_retry = original
        self.assertEqual(result, "ok")
        self.assertIs(captured.get("think"), False)

    def test_builder_sends_think_false(self):
        self._capture(ollama, ollama.FlaminGalahImageDescriber())

    def test_director_sends_think_false(self):
        self._capture(director, director.FlaminGalahNSFWPromptGenerator())


class OllamaBuilderTests(unittest.TestCase):
    def setUp(self):
        self.node = ollama.FlaminGalahImageDescriber()
        self.calls = []
        ollama._check_vision_model = lambda *args: None
        ollama._tensor_to_base64_png = lambda image: "AAAA"

        def fake_call(user_content, url, model, temperature, system,
                      images_b64=None, cache_description=False, timeout=180):
            self.calls.append(user_content)
            if cache_description:
                return "A person in a garden."
            if "four visual sections" in user_content:
                return REF2VA_CORE
            return "Soft birdsong."

        self.node._call_ollama = fake_call

    def test_ref2va_two_images(self):
        out = self.node.generate(
            extra_description="They meet",
            image_1=FakeImage(), image_2=FakeImage(),
            vision_model="v", prompt_model="p",
        )
        prompt = out["result"][0]
        for section in ("subject_definitions:", "summary:",
                        "retention_analysis:", "detailed_description:",
                        "overall_soundscape:", "non_diegetic_music:"):
            self.assertIn(section, prompt)
        self.assertIn("<Subject 1>", prompt)
        self.assertIn("<Subject 2>", prompt)

    def test_t2va_has_no_picture_reference(self):
        out = self.node.generate(
            extra_description="A lighthouse at dawn",
            vision_model="v", prompt_model="p",
        )
        self.assertNotIn("<Picture 1>", out["result"][0])

    def test_no_input_raises(self):
        with self.assertRaises(RuntimeError):
            self.node.generate(vision_model="v", prompt_model="p")


class GrokBuilderTests(unittest.TestCase):
    def setUp(self):
        self.node = grok.FlaminGalahGrokImageDescriber()
        grok._tensor_to_data_url = lambda image: "data:image/jpeg;base64,AAAA"
        self.node._call_grok = lambda *args, **kwargs: (
            REF2VA_CORE
            + "\n\noverall_soundscape:\nBirdsong.\n\nnon_diegetic_music:\nN/A"
        )

    def test_ref2va_two_images(self):
        out = self.node.generate(
            extra_description="They meet",
            image_1=FakeImage(), image_2=FakeImage(), api_key="test",
        )
        self.assertIn("subject_definitions:", out["result"][0])

    def test_grok_url_is_locked_to_xai_host(self):
        self.assertEqual(
            grok._validated_grok_url("https://api.x.ai/v1"),
            "https://api.x.ai/v1/chat/completions",
        )
        for bad in (
            "https://evil.example/v1/chat/completions",
            "http://api.x.ai/v1/chat/completions",
            "https://api.x.ai@evil.example/v1/chat/completions",
            "https://api.x.ai:8443/v1/chat/completions",
        ):
            with self.assertRaises(RuntimeError):
                grok._validated_grok_url(bad)

    def test_missing_key_raises(self):
        import os
        saved = {k: os.environ.pop(k, None)
                 for k in ("XAI_API_KEY", "GROK_API_KEY")}
        try:
            with self.assertRaises(RuntimeError):
                self.node.generate(extra_description="A scene")
        finally:
            for key, value in saved.items():
                if value is not None:
                    os.environ[key] = value


class SupportTests(unittest.TestCase):
    def test_run_info_format(self):
        info = run_support.format_run_info("Ref2VA", 2, ["m1"], "x" * 100, 1.5)
        self.assertTrue(info.startswith("Ref2VA · 2 images · m1 · 100 chars · 1.5s · v"))

    def test_retry_recovers_from_transient_failure(self):
        attempts = []

        def flaky(request, timeout=None):
            attempts.append(1)
            if len(attempts) < 3:
                raise urllib.error.URLError("down")

            class Response:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self):
                    return b'{"ok": true}'

            return Response()

        original_open = run_support.urllib.request.urlopen
        original_delays = run_support._RETRY_DELAYS
        run_support.urllib.request.urlopen = flaky
        run_support._RETRY_DELAYS = (0, 0)
        try:
            result = run_support.post_json_with_retry(
                "http://example.invalid", b"{}", {}, 5, "Test call"
            )
        finally:
            run_support.urllib.request.urlopen = original_open
            run_support._RETRY_DELAYS = original_delays
        self.assertEqual(result, {"ok": True})
        self.assertEqual(len(attempts), 3)

    def test_description_cache_round_trip(self):
        key = cache.cache_key("ollama", "m", 0.2, "sys", "text", "img")
        cache.put(key, "a description")
        self.assertEqual(cache.get(key), "a description")
        other = cache.cache_key("ollama", "other", 0.2, "sys", "text", "img")
        self.assertIsNone(cache.get(other))


    def test_description_cache_persists_to_disk(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cache.json")
            os.environ["FLAMIN_GALAH_CACHE_FILE"] = path
            try:
                fresh = load("fg_cache_disk", "nodes/_description_cache.py")
                key = fresh.cache_key("ollama", "m", 0.2, "sys", "text", "img")
                fresh.put(key, "persisted description")
                # A brand-new module instance simulates a ComfyUI restart.
                restarted = load("fg_cache_disk2", "nodes/_description_cache.py")
                self.assertEqual(restarted.get(key), "persisted description")
            finally:
                os.environ.pop("FLAMIN_GALAH_CACHE_FILE", None)

    def test_description_cache_survives_corrupt_file(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cache.json")
            pathlib.Path(path).write_text("not json", encoding="utf-8")
            os.environ["FLAMIN_GALAH_CACHE_FILE"] = path
            try:
                fresh = load("fg_cache_corrupt", "nodes/_description_cache.py")
                self.assertIsNone(fresh.get("missing"))
                fresh.put("k", "v")
                self.assertEqual(fresh.get("k"), "v")
            finally:
                os.environ.pop("FLAMIN_GALAH_CACHE_FILE", None)


    def test_friendly_ollama_errors(self):
        import io
        not_found = urllib.error.HTTPError(
            "http://x", 404, "Not Found", {}, io.BytesIO(b""))
        message = run_support.friendly_ollama_error(
            not_found, "http://localhost:11434", "gemma4:e4b")
        self.assertIn("ollama pull gemma4:e4b", message)
        unreachable = urllib.error.URLError("refused")
        self.assertIn("Could not reach Ollama at http://localhost:11434",
                      run_support.friendly_ollama_error(
                          unreachable, "http://localhost:11434", "m"))
        empty = ValueError("Ollama returned empty content")
        self.assertIn("empty reply", run_support.friendly_ollama_error(
            empty, "http://localhost:11434", "m"))

    def test_friendly_grok_errors(self):
        import io
        unauthorised = urllib.error.HTTPError(
            "http://x", 401, "Unauthorized", {}, io.BytesIO(b""))
        self.assertIn("rejected the API key",
                      run_support.friendly_grok_error(unauthorised))
        limited = urllib.error.HTTPError(
            "http://x", 429, "Too Many", {}, io.BytesIO(b""))
        self.assertIn("rate limit", run_support.friendly_grok_error(limited))


    def test_split_image_batches(self):
        class Batch:
            def __init__(self, count):
                self.shape = (count, 8, 8, 3)

            def __getitem__(self, item):
                single = Batch(1)
                single.index = item.start
                return single

        single = Batch(1)
        expanded = run_support.split_image_batches([Batch(3), single, None])
        self.assertEqual(len(expanded), 4)
        self.assertEqual([getattr(i, "index", None) for i in expanded[:3]],
                         [0, 1, 2])
        self.assertIs(expanded[3], single)
        capped = run_support.split_image_batches([Batch(12)])
        self.assertEqual(len(capped), 8)


    def test_pack_version_matches_pyproject(self):
        import re
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        expected = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE).group(1)
        self.assertEqual(run_support.pack_version(), expected)

    def test_prompt_length_guard(self):
        # Warns but does not raise, even past MiniMax's 7,000 limit.
        ollama._check_prompt_length("x" * 7001)


if __name__ == "__main__":
    unittest.main()
