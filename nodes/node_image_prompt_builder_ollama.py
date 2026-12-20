"""
ComfyUI custom node: Flamin Galah Image Prompt Builder (Ollama)
Uses local Ollama only. A vision model describes the image;
a second local Ollama model writes either an H3 I2V prompt or a I2I paragraph.
"""

import json
import urllib.request
import urllib.error
import base64
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor

try:
    from . import _description_cache, _run_support
except ImportError:  # loaded as a top-level module: load the sibling files
    import importlib.util as _ilu
    import os as _os
    import sys as _sys
    for _name in ("_description_cache", "_run_support"):
        _spec = _ilu.spec_from_file_location(
            _name, _os.path.join(_os.path.dirname(__file__), _name + ".py")
        )
        _module = _ilu.module_from_spec(_spec)
        _sys.modules.setdefault(_name, _module)
        _spec.loader.exec_module(_module)
        globals()[_name] = _module

try:
    import torch
    import numpy as np
    from PIL import Image
except ImportError:
    torch = None
    np = None
    Image = None


I2V_FIRST_FRAME_LINE = (
    "For the target video, at 0.00 seconds into the target video, "
    "<Picture 1> (from [Shot 1]) is fully referenced."
)

SINGLE_IMAGE_RULES = """There is exactly one supplied source image; only the first image in the input batch is used.
Do not invent or refer to additional reference images, comparison images, or an end-frame image.
Describe all action as a continuation of that one image, not a transition to another picture.
Use "the source image" if a reference is needed in prose; do not write numbered Picture or Image labels.
The formatter alone adds the required first-frame reference marker for video output.
Preserve quoted text actually visible in the image verbatim."""

OLLAMA_VISION_SYSTEM = """You are a precise visual describer for image-to-video generation.
Describe the supplied image in rich, objective detail suitable as a first-frame anchor.
Include: overall style, lighting, composition, camera angle, subject appearance (body, face, hair, expression), clothing or lack of clothing, pose, body language, environment, key objects, textures (skin, fabric, etc.), and atmosphere.
Be explicit and specific. Do not invent a different person, outfit, or setting. Do not add sound. Output only the description paragraph, nothing else.
""" + SINGLE_IMAGE_RULES


def _get_ollama_models(base_url="http://localhost:11434", timeout=2.0):
    fallback = [
        "(Ollama not running – start it and refresh)",
        "gemma4:e4b",
        "goonsai/qwen2.5-3B-goonsai-nsfw-100k",
        "llava",
        "llava:13b",
        "qwen2.5vl",
        "llama3.2-vision",
        "llama3.2",
        "llama3.1",
        "qwen2.5",
        "mistral",
        "gemma2",
        "phi3",
    ]

    url = base_url.rstrip("/") + "/api/tags"

    try:
        req = urllib.request.Request(url, method="GET")

        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = data.get("models", [])
            names = sorted(
                {
                    m.get("name", "").strip()
                    for m in models
                    if m.get("name")
                },
                key=str.lower,
            )

            if names:
                return names

            return ["(no models found – run: ollama pull gemma4:e4b)"]

    except Exception:
        return fallback


def _resolve_ollama_model(base_url, model):
    """Resolve a placeholder/empty model selection to the first installed model."""
    model = (model or "").strip()
    if model and not model.startswith("("):
        return model
    names = [n for n in _get_ollama_models(base_url) if n and not n.startswith("(")]
    return names[0] if names else ""


def _check_vision_model(base_url, model):
    """Fail early if the selected model cannot see images.

    Only blocks when Ollama positively reports the model's capabilities and
    vision is not among them; older Ollama versions that do not report
    capabilities, and connection problems, are left for the main call to
    surface.
    """
    model = _resolve_ollama_model(base_url, model)
    if not model:
        return
    url = base_url.rstrip("/") + "/api/show"
    req = urllib.request.Request(
        url,
        data=json.dumps({"model": model}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RuntimeError(
                f"Ollama model '{model}' is not installed. "
                f"Run: ollama pull {model}"
            ) from e
        return
    except Exception:
        return
    capabilities = data.get("capabilities")
    if capabilities and "vision" not in capabilities:
        raise RuntimeError(
            f"Ollama model '{model}' does not report vision capability "
            f"(capabilities: {', '.join(capabilities)}). Choose a vision-capable "
            "model for vision_model, e.g. gemma4:e4b, qwen2.5vl or llava."
        )


def _unload_ollama_model(base_url, model):
    """Ask Ollama to unload a model so its VRAM is freed for generation."""
    if not model:
        return
    url = base_url.rstrip("/") + "/api/generate"
    req = urllib.request.Request(
        url,
        data=json.dumps({"model": model, "prompt": "", "stream": False, "keep_alive": 0}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
        print(f"[Flamin Galah] Unloaded Ollama model '{model}'.")
    except Exception as e:
        print(f"[Flamin Galah] Could not unload Ollama model '{model}': {e}")


def _pil_to_base64_png(pil, max_side=1024):
    if pil.mode == "RGBA":
        pil = pil.convert("RGB")
    elif pil.mode not in ("RGB", "L"):
        pil = pil.convert("RGB")
    # Huge frames make Ollama vision calls fail or time out.
    if max(pil.size) > max_side:
        pil = pil.copy()
        pil.thumbnail((max_side, max_side))
    buffer = io.BytesIO()
    pil.save(buffer, format="JPEG", quality=90)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def _array_to_pil(img):
    if torch is not None and hasattr(img, "cpu"):
        img = img.cpu().numpy()

    if img.dtype != np.uint8:
        img = (np.clip(img, 0.0, 1.0) * 255).astype(np.uint8)

    if img.ndim == 3 and img.shape[-1] == 4:
        img = img[..., :3]

    return Image.fromarray(img)


def _tensor_to_base64_png(image_tensor):
    """Convert ComfyUI IMAGE tensor (B,H,W,C) float 0-1 to base64 PNG string."""
    if torch is None or np is None or Image is None:
        raise RuntimeError(
            "torch / numpy / Pillow required for image input. "
            "They are normally present in a ComfyUI environment."
        )

    return _pil_to_base64_png(_array_to_pil(image_tensor[0]))


def _strip_redundant_style_prefix(text):
    """Avoid doubling the shot opener if the vision model already starts that way."""
    lowered = text.lstrip().lower()
    prefixes = (
        "[shot 1] live-action, cinematic,",
        "live-action, cinematic,",
        "live-action cinematic,",
        "cinematic, live-action,",
    )
    for prefix in prefixes:
        if lowered.startswith(prefix):
            return text.lstrip()[len(prefix):].lstrip(" ,")
    return text


# Numbered labels can leak out of either model even with single-image instructions.
# Keep literal visible text in double quotes untouched, and leave the official
# video header to the formatter rather than rewriting it as scene prose.
_QUOTED_TEXT_RE = re.compile(r'("(?:\\.|[^"\\])*"|“[^”]*”)')
_IMAGE_LABEL = (
    r"(?:reference[ \t]+)?(?:picture|image)[ \t]*#?[ \t]*"
    r"(?:[0-9]+|one|two|three|four|five|six|seven|eight|nine|ten)(?!\w)"
)
_NUMBERED_IMAGE_REFERENCE_RE = re.compile(
    r"(?<!\w)(?:(?:the|this|that|an?)[ \t]+)?(?:"
    r"<[ \t]*" + _IMAGE_LABEL + r"[ \t]*>|"
    r"\[[ \t]*" + _IMAGE_LABEL + r"[ \t]*\]|" + _IMAGE_LABEL + r")",
    re.IGNORECASE,
)


def _normalize_single_image_references(text, replacement="the source image"):
    """Remove invented image numbering from prose, preserving quoted visible text."""
    parts = _QUOTED_TEXT_RE.split(text or "")
    for index in range(0, len(parts), 2):
        parts[index] = _NUMBERED_IMAGE_REFERENCE_RE.sub(replacement, parts[index])
    return "".join(parts)


PROMPT_WRITER_SYSTEM = """You write MiniMax H3 shot descriptions from a source image description.
Keep identity, clothing, body, setting, lighting, and composition from the source description.
If the user provided an enhancement prompt, incorporate every request as action, camera movement, and continuation after the first frame.
If there is no enhancement prompt, keep the first-frame state and add only a natural slight continuation.
Write one continuous paragraph. No lists, no field labels, no sound, no preamble.
""" + SINGLE_IMAGE_RULES


ENHANCE_SYSTEM = """You rewrite first-frame image descriptions into stronger image-to-video shot descriptions.
Keep identity, clothing, body, setting, lighting, composition, and visual style from the source description. Do not turn an illustration, animation, logo, or other stylized image into live-action or photorealism.
Incorporate every request from the user enhancement prompt as action, camera movement, and continuation after the first frame.
If the user supplies spoken lines or lyrics, include them. Do not invent dialogue or singing. On the first vocalization assign a stable speaker id such as (S1). Put identity, delivery, and the id outside the tag. Inside the tag put only the language label and the verbatim line, for example: The woman with a low voice (S1) says: <d>[English] exact user line.</d>
Diegetic music the characters can hear also belongs in this paragraph. Do not write overall_soundscape or non_diegetic_music.
Write one continuous paragraph beginning with [Shot 1]. No lists, no field labels, no preamble.
""" + SINGLE_IMAGE_RULES


I2V_PROMPT_WRITER_SYSTEM = """You write MiniMax H3 first-frame image-to-video shot descriptions.
Write one continuous English paragraph beginning with [Shot 1]. Derive the visual style from the source image description; do not turn a 2D illustration, animation, logo, or other stylized image into live-action or photorealism.
First anchor the opening at 0.00 seconds to the one supplied source image: establish the source style, camera angle, composition, subject identity, appearance, clothing, colors, pose, lighting, setting, key objects, and spatial relationships.
Then develop forward: first-frame anchor -> action onset -> continuous development -> result or reaction. The user enhancement specifies what happens after the unchanged first frame, not a replacement opening state.
Preserve the source details at frame 0 even when later requested motion changes pose, viewpoint, or framing. Describe camera movement naturally, including amplitude and speed when meaningful.
If no enhancement is supplied, retain the image's opening state and add only a slight, plausible continuation. Do not invent a different person, outfit, setting, or visual style.
Keep any visible text verbatim in English double quotes.
If the user supplies spoken lines or lyrics, include them in this paragraph. Do not invent dialogue or singing. On the first vocalization assign a stable speaker id such as (S1). Put identity, delivery, and the id outside the tag. Inside the tag put only the language label and the verbatim line, for example: The woman with a low voice (S1) says: <d>[English] exact user line.</d>
Diegetic music the characters can hear also belongs in this paragraph. Do not write the overall_soundscape or non_diegetic_music fields.
No lists, field labels, or preamble. Do not write the image-alignment instruction; the formatter adds it separately.
""" + SINGLE_IMAGE_RULES


SOUNDSCAPE_SYSTEM = """You write the H3 overall_soundscape field from a shot description.
Write 1–4 English sentences in one continuous paragraph covering only:
ambient sound; physical action sounds implied by the shot; non-verbal human sounds such as breathing, laughter, or panting.
Do not include dialogue, singing, diegetic music, or non-diegetic music.
Do not use field labels or bullet lists.
Use N/A only when the user explicitly requests complete silence throughout the video. A still or quiet scene alone is not a request for silence. Otherwise describe restrained ambient or physical sounds consistent with the setting and action; do not invent unrelated sound sources.
""" + SINGLE_IMAGE_RULES


MUSIC_SYSTEM = """You write the H3 non_diegetic_music field.
Write 1-3 English sentences describing background music the characters cannot hear. Cover instrumentation, tempo, rhythm, and dynamic change. Do not use abstract mood words or explain the emotional purpose of the score.
If the user names a score, follow that. If the user explicitly requests no music, output N/A. Otherwise write a concrete score that fits the shot's pace and setting.
Do not repeat dialogue, singing, or diegetic music. No field label, no bullet list.
"""


def _strip_i2v_header(description):
    """Remove an exact model-written copy of the official or previous header."""
    vision = (description or "").strip()
    legacy_header = I2V_FIRST_FRAME_LINE.replace("<Picture 1> ", "")
    lines = vision.splitlines()
    if lines and lines[0].strip() in (I2V_FIRST_FRAME_LINE, legacy_header):
        vision = "\n".join(lines[1:]).strip()
    return vision


def _format_shot_output(description, soundscape="", music="", first_frame=False):
    replacement = "the source image" if first_frame else "the scene"
    vision = _normalize_single_image_references(_strip_i2v_header(description), replacement)
    if not vision:
        raise RuntimeError("Ollama returned no shot description.")
    if vision.lower().startswith("[shot 1]"):
        body = "[Shot 1]" + vision[len("[Shot 1]"):]
    else:
        body = f"[Shot 1] {vision}"
    sound = _normalize_single_image_references((soundscape or "").strip(), replacement)
    if not sound:
        raise RuntimeError("Ollama returned no soundscape. Use N/A only for explicitly requested complete silence.")
    score = (music or "").strip() or "N/A"
    fields = (
        f"integrated_multimodal_description: {body}\n\n"
        f"overall_soundscape: {sound}\n\n"
        f"non_diegetic_music: {score}"
    )
    if first_frame:
        return f"{I2V_FIRST_FRAME_LINE}\n\n{fields}"
    return fields


def _format_i2v_output(description, soundscape="", music=""):
    """H3 image-to-video block: first-frame reference line and three fields."""
    return _format_shot_output(description, soundscape, music, first_frame=True)


def _format_t2va_output(description, soundscape="", music=""):
    """H3 text-to-video block: three fields, no image-alignment instruction."""
    return _format_shot_output(description, soundscape, music, first_frame=False)


def _format_i2i_output(description):
    """Plain text paragraph, no H3 field labels."""
    return _normalize_single_image_references(
        _strip_redundant_style_prefix((description or "").strip())
    )



TEXT_TO_VIDEO_SYSTEM = """You write a MiniMax H3 text-to-video shot description from the user's scene directions.
No reference image is supplied. Build the scene from the user's text; do not refer to an uploaded image, a first-frame reference, or <Picture 1>.
Write one continuous English paragraph beginning with [Shot 1]. Establish the requested visual style, subject appearance, composition, setting, and lighting before developing the action, camera motion, and result or reaction.
Follow all supplied scene directions. Preserve the requested style, including animation or illustration; if no style is specified, choose a suitable cinematic style.
If the user supplies spoken lines or lyrics, include them. Do not invent dialogue. Use (S1) and <d>[English] verbatim line.</d>.
Output only the shot paragraph. No field labels, alignment instruction, lists, soundscape, music, or preamble."""


REF2VA_SYSTEM = """You write a MiniMax H3 full-reference (Ref2VA) prompt from multiple reference images. The exact number of attached images is given in the user message.
The images are character or subject references, not first and last frames.
<Picture 1>, the first attached image, is the source of <Subject 1>, the primary subject.
<Picture 2>, the second attached image, is the source of <Subject 2>, the secondary subject.
Each further attached image continues the same pattern in order: <Picture N> is the source of <Subject N>, up to the final attached image.
Do not create standalone <Picture N> lines. Cite each image only inside its subject definition.
Output exactly these six sections, in this order, with these headers and no other preamble:

subject_definitions:
<Subject 1> is the primary subject shown in <Picture 1>, with the visible identity, face, hair, body, clothing, and distinctive features.
<Subject 2> is the secondary subject shown in <Picture 2>, with the visible identity, face, hair, body, clothing, and distinctive features.
Continue the same pattern with one line for every remaining attached image, up to the final <Subject N> shown in <Picture N>. Include exactly one definition per attached image and no others.

summary:
[reference generation] One English paragraph describing the target video and how the subjects are used.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - identity, facial features, clothing, and visual characteristics from <Picture 1> are retained.
<Subject 2> (appears in [Shot 1]): fully_preserved - identity, facial features, clothing, and visual characteristics from <Picture 2> are retained.
Continue the same pattern with one line for every remaining attached image, up to the final <Subject N> from <Picture N>. Include exactly one retention line per attached image and no others.

detailed_description:
One detailed English playback description. Begin with the visual style. Then write [Shot 1]. On first appearance, restate each subject's referenced appearance, position, and action. Include user-supplied dialogue only, using (S1), (S2) and so on, one speaker id per subject, as needed and <d>[English] verbatim line.</d>. Do not invent dialogue.

overall_soundscape:
1-4 English sentences of ambient sound, physical action sounds, and non-verbal human sounds. No dialogue or music. Use N/A only if the user explicitly requests complete silence.

non_diegetic_music:
1-3 English sentences of audience-only score, covering instrumentation, tempo, rhythm, and dynamics. Use N/A only if the user requests no music.

Preserve every identity. Do not merge the subjects into one person. Write in English except for verbatim dialogue and visible text.
"""


_REF2VA_HEADERS = (
    "subject_definitions",
    "summary",
    "retention_analysis",
    "detailed_description",
    "overall_soundscape",
    "non_diegetic_music",
)


def _present_image(image):
    if image is None:
        return None
    if getattr(image, "shape", (1,))[0] == 0:
        return None
    return image


def _clean_ref2va_raw(text):
    """Normalize common local-model Ref2VA mistakes before strict parsing.
    Do not strip official H3 tags (<Subject N>, <Picture N>, <d>, etc.).
    """
    if not text:
        return text
    # Strip only simple HTML line breaks and a few common HTML tags.
    # Leave <Subject 1>, <Subject 2>, <Picture N>, <d>, <Video N>, <Audio N> intact.
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(?:div|span|p|b|i|strong|em|html|body)(?:\s[^>]*)?>", "", text, flags=re.IGNORECASE)
    # Normalize short subject tags to the official form
    text = re.sub(r"<Sub\s*(\d+)>", r"<Subject \1>", text, flags=re.IGNORECASE)
    text = re.sub(r"<Subject(\d+)>", r"<Subject \1>", text, flags=re.IGNORECASE)
    # Collapse repeated headers inside music/soundscape content
    text = re.sub(r"(overall_soundscape:\s*)+", "overall_soundscape:\n", text, flags=re.IGNORECASE)
    text = re.sub(r"(non_diegetic_music:\s*)+", "non_diegetic_music:\n", text, flags=re.IGNORECASE)
    return text


def _format_ref2va_output(raw, expected_subjects=0):
    text = _clean_ref2va_raw((raw or "").strip())
    if not text:
        raise RuntimeError("Ollama returned an empty reference-to-video prompt.")
    lowered = text.lower()
    positions = []
    for header in _REF2VA_HEADERS:
        index = lowered.find(header + ":")
        if index < 0:
            raise RuntimeError(f"Ollama reference prompt is missing {header}:")
        positions.append((index, header))
    positions.sort()
    chunks = {}
    for pos, (index, header) in enumerate(positions):
        start = index + len(header) + 1
        end = positions[pos + 1][0] if pos + 1 < len(positions) else len(text)
        chunks[header] = text[start:end].strip()
    # Light cleanup on individual sections
    for header in list(chunks.keys()):
        value = chunks[header]
        value = re.sub(r"\n{3,}", "\n\n", value).strip()
        chunks[header] = value
    # Official H3 labels use angle brackets: plain "Picture 1" in the label
    # sections becomes <Picture 1>.
    for section in ("subject_definitions", "retention_analysis"):
        chunks[section] = re.sub(
            r"(?<!<)\bPicture (\d+)\b(?!>)",
            r"<Picture \1>",
            chunks[section],
        )
    missing = [header for header in _REF2VA_HEADERS if not chunks.get(header)]
    if missing:
        raise RuntimeError("Ollama reference prompt has empty sections: " + ", ".join(missing))
    if expected_subjects:
        problems = []
        for section in ("subject_definitions", "retention_analysis"):
            found = {int(n) for n in re.findall(r"<Subject\s+(\d+)>", chunks[section])}
            missing_subjects = [
                f"<Subject {index}>"
                for index in range(1, expected_subjects + 1)
                if index not in found
            ]
            unexpected = [
                f"<Subject {index}>" for index in sorted(found) if index > expected_subjects
            ]
            if missing_subjects:
                problems.append(f"{section} is missing {', '.join(missing_subjects)}")
            if unexpected:
                problems.append(f"{section} has unexpected {', '.join(unexpected)}")
        if problems:
            raise RuntimeError(
                "Ollama reference prompt failed subject validation: "
                + "; ".join(problems)
                + f" ({expected_subjects} connected image(s) require <Subject 1> to "
                f"<Subject {expected_subjects}> in both sections)."
            )
    return "\n\n".join(f"{header}:\n{chunks[header]}" for header in _REF2VA_HEADERS)


MAX_H3_PROMPT_CHARS = 7000


def _check_prompt_length(prompt):
    """Warn if a prompt exceeds MiniMax H3's 7,000-character limit.

    The prompt is still returned so the work is not lost; trimming a
    structured prompt automatically would break its sections.
    """
    if prompt and len(prompt) > MAX_H3_PROMPT_CHARS:
        print(
            f"[Flamin Galah] WARNING: prompt is {len(prompt)} characters, "
            f"over MiniMax H3's {MAX_H3_PROMPT_CHARS}-character limit. "
            "Trim it before submitting or H3 may reject or truncate it."
        )
    return prompt


class FlaminGalahImageDescriber:

    @classmethod
    def INPUT_TYPES(cls):
        model_list = _get_ollama_models()

        return {
            "required": {
                "output_mode": (["Image to Video", "Image to Image"], {
                    "default": "Image to Video"
                }),
                "extra_description": ("STRING", {
                    "default": "",
                    "multiline": True
                }),
            },
            "optional": {
                "image_1": ("IMAGE",),
                "image_2": ("IMAGE",),
                "image_3": ("IMAGE",),
                "image_4": ("IMAGE",),
                "image_5": ("IMAGE",),
                "image_6": ("IMAGE",),
                "image_7": ("IMAGE",),
                "image_8": ("IMAGE",),
                "ollama_url": ("STRING", {
                    "default": "http://localhost:11434"
                }),
                "vision_model": (model_list, {
                    "default": model_list[0]
                }),
                "prompt_model": (model_list, {
                    "default": model_list[0]
                }),
                "temperature": ("FLOAT", {
                    "default": 0.2,
                    "min": 0.0,
                    "max": 1.5,
                    "step": 0.05
                }),
                "lora_tag": ("STRING", {
                    "default": "",
                    "multiline": False
                }),
                "unload_after_run": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Unload the Ollama model(s) after the run to free VRAM for generation."
                }),
                "duration_seconds": ("INT", {
                    "default": 0,
                    "min": 0,
                    "max": 15,
                    "tooltip": "Shot length in seconds (4-15). 0 leaves duration unstated."
                }),
                "avoid": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": "Content to steer away from. Guides the writer only; never appears in the prompt."
                }),
                "subject_roles": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": "One name/role per line, in image order, e.g. 'Julie, the bride' then 'Ron, the groom'."
                }),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("h3_prompt",)

    FUNCTION = "generate"

    CATEGORY = "prompt/Flamin Galah"

    DESCRIPTION = (
        "Flamin Galah Image Prompt Builder (Ollama) – "
        "local Ollama only. Image sockets appear as you connect them, up to image_8; any combination, or none. "
        "One image writes I2V or I2I. Two or more images write Ref2VA, or a multi-subject I2I paragraph. "
        "No image writes T2VA, or a plain paragraph, from extra_description."
    )

    def _call_ollama(
        self,
        user_content,
        ollama_url,
        ollama_model,
        temperature,
        system_prompt,
        images_b64=None,
        cache_description=False,
    ):
        model = (ollama_model or "").strip()
        if model.startswith("(") or not model:
            names = [
                n for n in _get_ollama_models(ollama_url)
                if n and not n.startswith("(")
            ]
            if not names:
                raise RuntimeError(
                    "No Ollama model selected, and none are installed. "
                    "Start Ollama and run: ollama pull gemma4:e4b   (or: ollama pull qwen2.5vl / llava)"
                )
            model = names[0]

        used = getattr(self, "_used_ollama_models", None)
        if used is not None:
            used.add(model)

        cache_key = None
        if cache_description and images_b64:
            cache_key = _description_cache.cache_key(
                "ollama", model, temperature, system_prompt, user_content, *images_b64
            )
            cached = _description_cache.get(cache_key)
            if cached is not None:
                print("[Flamin Galah] Reused cached image description.")
                return cached

        url = ollama_url.rstrip("/") + "/api/chat"

        user_msg = {
            "role": "user",
            "content": user_content,
        }
        if images_b64:
            user_msg["images"] = images_b64

        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                user_msg,
            ],
            "stream": False,
            # Thinking models (e.g. Gemma 4 26B) can spend the whole
            # reply in message.thinking and return empty content;
            # these nodes want the answer, not the reasoning.
            "think": False,
            "options": {
                "temperature": temperature
            }
        }

        data = json.dumps(payload).encode("utf-8")

        progress = getattr(self, "_progress", None)
        if progress is not None:
            progress.tick()
        try:
            result = _run_support.post_json_with_retry(
                url, data, {"Content-Type": "application/json"}, 180, "Ollama call"
            )
            content = (
                result
                .get("message", {})
                .get("content", "")
                .strip()
            )
            if not content:
                raise ValueError("Ollama returned empty content")
            if cache_key is not None:
                _description_cache.put(cache_key, content)
            return content
        except RuntimeError:
            raise
        except urllib.error.URLError as e:
            raise RuntimeError(
                f"Could not reach Ollama at {ollama_url}. Is Ollama running? Error: {e}"
            ) from e
        except Exception as e:
            raise RuntimeError(f"Ollama call failed: {e}") from e

    def generate(
        self,
        output_mode="Image to Video",
        extra_description="",
        image_1=None,
        image_2=None,
        image_3=None,
        image_4=None,
        image_5=None,
        image_6=None,
        image_7=None,
        image_8=None,
        ollama_url="http://localhost:11434",
        vision_model="",
        prompt_model="",
        enhance_model="",
        temperature=0.2,
        lora_tag="",
        unload_after_run=False,
        duration_seconds=0,
        avoid="",
        subject_roles="",
    ):
        self._used_ollama_models = set()
        self._progress = _run_support.NodeProgress()
        started = time.monotonic()
        try:
            result = self._generate(
                output_mode, extra_description, image_1, image_2, image_3, image_4,
                image_5, image_6, image_7, image_8,
                ollama_url, vision_model, prompt_model, enhance_model, temperature, lora_tag,
                duration_seconds=duration_seconds, avoid=avoid, subject_roles=subject_roles,
            )
            is_i2i = (output_mode or "").strip().lower() in ("i2i", "image to image", "t2i", "t2t")
            if not is_i2i:
                _check_prompt_length(result[0])
            self._progress.finish()
            image_count = sum(
                1 for image in (image_1, image_2, image_3, image_4,
                                image_5, image_6, image_7, image_8)
                if _present_image(image) is not None
            )
            if is_i2i:
                mode = "I2I" if image_count else "T2I"
            elif image_count == 0:
                mode = "T2VA"
            elif image_count == 1:
                mode = "I2VA"
            else:
                mode = "Ref2VA"
            info = _run_support.format_run_info(
                mode, image_count, sorted(self._used_ollama_models),
                result[0], time.monotonic() - started,
            )
            print(f"[Flamin Galah] {info}")
            return {"ui": {"fg_run_info": [info]}, "result": result}
        finally:
            if unload_after_run:
                for model in sorted(self._used_ollama_models):
                    _unload_ollama_model(ollama_url, model)

    def _generate(
        self,
        output_mode="Image to Video",
        extra_description="",
        image_1=None,
        image_2=None,
        image_3=None,
        image_4=None,
        image_5=None,
        image_6=None,
        image_7=None,
        image_8=None,
        ollama_url="http://localhost:11434",
        vision_model="",
        prompt_model="",
        enhance_model="",
        temperature=0.2,
        lora_tag="",
        duration_seconds=0,
        avoid="",
        subject_roles="",
    ):
        if not prompt_model and enhance_model:
            prompt_model = enhance_model
        if not vision_model or not prompt_model:
            models = _get_ollama_models(ollama_url)
            fallback = models[0] if models else ""
            if not vision_model:
                vision_model = fallback
            if not prompt_model:
                prompt_model = vision_model or fallback

        raw = (output_mode or "Image to Video").strip().lower()
        mode = "I2I" if raw in ("i2i", "image to image", "t2i", "t2t") else "I2V"
        extra = (extra_description or "").strip()
        extra_block = extra if extra else "(none)"
        images = [
            image
            for image in (
                _present_image(image_1),
                _present_image(image_2),
                _present_image(image_3),
                _present_image(image_4),
                _present_image(image_5),
                _present_image(image_6),
                _present_image(image_7),
                _present_image(image_8),
            )
            if image is not None
        ]

        steering = _run_support.steering_block(
            duration_seconds, avoid, subject_roles, len(images)
        )
        if steering:
            extra_block = (
                steering if extra_block == "(none)"
                else f"{extra_block}\n\n{steering}"
            )

        if images:
            _check_vision_model(ollama_url, vision_model)

        if not images:
            if not extra:
                raise RuntimeError(
                    "Connect one or more of image_1 to image_8, "
                    "or enter scene directions in extra_description."
                )
            output = self._generate_text_only(
                mode, extra, extra_block, ollama_url, prompt_model, temperature
            )
            return (self._append_lora(output, lora_tag),)
        if len(images) >= 2:
            output = self._generate_multiple_images(
                mode, images, extra, extra_block, ollama_url, vision_model, prompt_model, temperature
            )
            return (self._append_lora(output, lora_tag),)

        image = images[0]
        frames_b64 = [_tensor_to_base64_png(image)]

        source_description = self._call_ollama(
            (
                "Describe this image in rich visual detail. "
                "Focus on style, lighting, composition, subject appearance, "
                "pose, clothing, environment, textures and atmosphere. "
                "Be explicit. Output only the description."
            ),
            ollama_url,
            vision_model,
            temperature,
            OLLAMA_VISION_SYSTEM,
            images_b64=frames_b64,
            cache_description=True,
        )
        source_description = _normalize_single_image_references(source_description)

        if mode == "I2I":
            rewrite_prompt = (
                "Write a single text prompt paragraph from this source image description.\n\n"
                f"Source image description:\n{source_description}\n\n"
                f"User enhancement prompt:\n{extra_block}\n\n"
                "Keep the visible people, bodies, clothes, and setting from the source. "
                "If the user enhancement prompt is not none, add that action and camera. "
                "Output only the paragraph. No field labels, no sound."
            )
            system = PROMPT_WRITER_SYSTEM
        else:
            # Grok-style enhance pass: focused rewrite that locks frame 0 and develops after it.
            rewrite_prompt = (
                "Rewrite this first-frame description into a stronger image-to-video shot.\n\n"
                f"Source image description:\n{source_description}\n\n"
                f"User enhancement prompt:\n{extra_block}\n\n"
                "Keep the source identity, clothing, style, lighting, and composition at 0.00 seconds. "
                "Apply every user request only as action and camera that develops after the first frame. "
                "If the enhancement prompt is none, keep the opening and add only a slight natural continuation. "
                "Output only the [Shot 1] paragraph."
            )
            system = ENHANCE_SYSTEM if extra_block != "(none)" else I2V_PROMPT_WRITER_SYSTEM

        description = self._call_ollama(
            rewrite_prompt,
            ollama_url,
            prompt_model,
            temperature,
            system,
        )
        if mode == "I2V":
            description = _strip_i2v_header(description)
        description = _normalize_single_image_references(description)

        if mode == "I2I":
            output = _format_i2i_output(description)
        else:
            soundscape = self._call_ollama(
                (
                    "From this shot description, write overall_soundscape as 1–4 English sentences "
                    "in one paragraph. Include only ambient sound, physical action sounds implied "
                    "by the shot, and non-verbal human sounds. No dialogue, singing, or music.\n\n"
                    f"Shot description:\n{description}\n\n"
                    f"User directions:\n{extra_block}\n\n"
                    "Use N/A only if these user directions explicitly request complete silence "
                    "throughout the video; a static or quiet image alone does not imply silence. "
                    "Output only the paragraph."
                ),
                ollama_url,
                prompt_model,
                temperature,
                SOUNDSCAPE_SYSTEM,
            )
            music = self._call_ollama(
                (
                    "From this shot description, write non_diegetic_music as 1-3 English sentences. "
                    "Describe instrumentation, tempo, rhythm, and dynamic change. "
                    "No mood words. Output N/A only if the user directions explicitly request no music.\n\n"
                    f"Shot description:\n{description}\n\n"
                    f"User directions:\n{extra_block}\n\n"
                    "Output only the music paragraph or N/A."
                ),
                ollama_url,
                prompt_model,
                temperature,
                MUSIC_SYSTEM,
            )
            output = _format_i2v_output(description, soundscape, music)

        return (self._append_lora(output, lora_tag),)

    def _append_lora(self, output, lora_tag):
        lora = (lora_tag or "").strip()
        if lora:
            return f"{output}\n\nLoRA tag: {lora}"
        return output

    def _generate_text_only(self, mode, extra, extra_block, ollama_url, prompt_model, temperature):
        if mode == "I2I":
            return self._call_ollama(
                (
                    "Write a single image-prompt paragraph from these directions. "
                    "No reference image is supplied. Do not mention an uploaded image.\n\n"
                    f"Directions:\n{extra}\n\n"
                    "Output only the paragraph."
                ),
                ollama_url,
                prompt_model,
                temperature,
                "You write a plain image prompt paragraph. No field labels or preamble.",
            )
        description = self._call_ollama(
            (
                "Write one H3 text-to-video shot paragraph from these scene directions. "
                "No image is supplied.\n\n"
                f"Scene directions:\n{extra}\n\n"
                "Output only the shot paragraph."
            ),
            ollama_url,
            prompt_model,
            temperature,
            TEXT_TO_VIDEO_SYSTEM,
        )
        soundscape = self._call_ollama(
            (
                "From this shot description, write overall_soundscape as 1-4 English sentences. "
                "No dialogue, singing, or music. Use N/A only for explicitly requested complete silence.\n\n"
                f"Shot description:\n{description}\n\nUser directions:\n{extra_block}\n\n"
                "Output only the paragraph."
            ),
            ollama_url,
            prompt_model,
            temperature,
            SOUNDSCAPE_SYSTEM,
        )
        music = self._call_ollama(
            (
                "From this shot description, write non_diegetic_music as 1-3 English sentences. "
                "Output N/A only if the user directions explicitly request no music.\n\n"
                f"Shot description:\n{description}\n\nUser directions:\n{extra_block}\n\n"
                "Output only the music paragraph or N/A."
            ),
            ollama_url,
            prompt_model,
            temperature,
            MUSIC_SYSTEM,
        )
        return _format_t2va_output(description, soundscape, music) if mode == "I2V" else description

    def _generate_two_images(self, mode, primary, secondary, extra, extra_block, ollama_url, vision_model, prompt_model, temperature):
        return self._generate_multiple_images(
            mode, [primary, secondary], extra, extra_block, ollama_url, vision_model, prompt_model, temperature
        )

    def _generate_multiple_images(self, mode, images, extra, extra_block, ollama_url, vision_model, prompt_model, temperature):
        # Describe each image with the vision model, then write with the (text-only) prompt model.
        # Sending images directly to a non-vision prompt model causes Ollama HTTP 400.
        # Connected images are numbered in socket order: the first connected image is
        # Picture 1 / <Subject 1>, the second Picture 2 / <Subject 2>, and so on
        # up to Picture 8 / <Subject 8>.
        roles = ("primary", "secondary", "third", "fourth",
                 "fifth", "sixth", "seventh", "eighth")
        count_word = {2: "two", 3: "three", 4: "four", 5: "five",
                      6: "six", 7: "seven", 8: "eight"}[len(images)]

        def describe(image):
            description = self._call_ollama(
                (
                    "Describe this image in rich visual detail. "
                    "Focus on style, lighting, composition, subject appearance, "
                    "pose, clothing, environment, textures and atmosphere. "
                    "Be explicit. Output only the description."
                ),
                ollama_url,
                vision_model,
                temperature,
                OLLAMA_VISION_SYSTEM,
                images_b64=[_tensor_to_base64_png(image)],
                cache_description=True,
            )
            return _normalize_single_image_references(description)

        # Describe concurrently; Ollama may still serialise server-side
        # depending on its parallel-request settings. Order is preserved.
        with ThreadPoolExecutor(max_workers=min(len(images), 4)) as pool:
            descriptions = list(pool.map(describe, images))

        description_block = "\n\n".join(
            f"Picture {index} ({roles[index - 1]}) description:\n{description}"
            for index, description in enumerate(descriptions, start=1)
        )
        subject_tags = [f"<Subject {index}>" for index in range(1, len(images) + 1)]
        subject_list = ", ".join(subject_tags[:-1]) + " and " + subject_tags[-1]

        if mode == "I2I":
            subject_intro = ", ".join(
                f"Picture {index} is the {roles[index - 1]} subject"
                for index in range(1, len(images) + 1)
            )
            raw = self._call_ollama(
                (
                    f"The descriptions are subject references in order: {subject_intro}. "
                    "Write a single image-prompt paragraph that uses all of them. "
                    "Do not merge them into one person.\n\n"
                    f"{description_block}\n\n"
                    f"User directions:\n{extra_block}\n\n"
                    "Output only the paragraph."
                ),
                ollama_url,
                prompt_model,
                temperature,
                f"You write a plain {count_word}-subject image prompt from text descriptions. No field labels or preamble.",
            )
            return _format_i2i_output(raw)

        # Core visual sections only; soundscape and music are written in separate focused calls
        # so smaller local models are less likely to drop required headers.
        subject_definitions = "\n".join(
            f"<Subject {index}> is the {roles[index - 1]} subject shown in <Picture {index}>: "
            f"[detailed identity, face, hair, body, clothing or nudity, tattoos, jewelry, and "
            f"distinctive features from description {index}]."
            for index in range(1, len(images) + 1)
        )
        retention_lines = "\n".join(
            f"<Subject {index}> (appears in [Shot 1]): fully_preserved - identity, facial features, "
            f"clothing, and visual characteristics from <Picture {index}> are retained."
            for index in range(1, len(images) + 1)
        )
        speaker_ids = "/".join(f"(S{index})" for index in range(1, len(images) + 1))
        short_tags = ", ".join(f"<Sub{index}>" for index in range(1, len(images) + 1))

        core_system = (
            f"You write the visual sections of a MiniMax H3 Ref2VA prompt from {count_word} subject descriptions.\n"
            "Match the style of a high-quality reference-generation prompt: specific, concrete, and identity-preserving.\n"
            "Output exactly these four sections, in this order, with these headers and no other preamble or HTML:\n\n"
            "subject_definitions:\n"
            f"{subject_definitions}\n\n"
            "summary:\n"
            "[reference generation] One clear English paragraph describing the target action and how "
            f"{subject_list} interact while every identity stays fully preserved.\n\n"
            "retention_analysis:\n"
            f"{retention_lines}\n\n"
            "detailed_description:\n"
            "Begin with the visual style and lighting. Then write [Shot 1]. "
            "Restate each subject's key appearance on first mention. Describe continuous action, camera, and clothing state in concrete detail. "
            f"Keep all subjects separate. Do not invent dialogue. If the user supplied spoken lines, include them with {speaker_ids} and <d>[English] verbatim "
            "line.</d>.\n\n"
            "Do not write overall_soundscape or non_diegetic_music. Use the exact tags "
            f"{subject_list}. "
            f"Do not use {short_tags}, or HTML tags."
        )
        core = self._call_ollama(
            (
                "Write the four visual sections of an H3 Ref2VA prompt from these descriptions.\n\n"
                f"{description_block}\n\n"
                f"User directions:\n{extra_block}\n\n"
                "Output only the four sections: subject_definitions, summary, retention_analysis, detailed_description."
            ),
            ollama_url,
            prompt_model,
            temperature,
            core_system,
        )

        soundscape = self._call_ollama(
            (
                "From these subject descriptions and directions, write overall_soundscape as 1-4 English sentences. "
                "Ambient sound, physical action sounds, and non-verbal human sounds only. No dialogue, singing, or music. "
                "Use N/A only if the user explicitly requests complete silence.\n\n"
                f"{description_block}\n\n"
                f"User directions:\n{extra_block}\n\n"
                "Output only the paragraph."
            ),
            ollama_url,
            prompt_model,
            temperature,
            SOUNDSCAPE_SYSTEM,
        )
        music = self._call_ollama(
            (
                "From these subject descriptions and directions, write non_diegetic_music as 1-3 English sentences. "
                "Instrumentation, tempo, rhythm, and dynamics. Use N/A only if the user explicitly requests no music.\n\n"
                f"{description_block}\n\n"
                f"User directions:\n{extra_block}\n\n"
                "Output only the music paragraph or N/A."
            ),
            ollama_url,
            prompt_model,
            temperature,
            MUSIC_SYSTEM,
        )

        assembled = (
            (core or "").strip() + "\n\n"
            f"overall_soundscape:\n{(soundscape or '').strip()}\n\n"
            f"non_diegetic_music:\n{(music or 'N/A').strip()}"
        )
        try:
            return _format_ref2va_output(assembled, len(images))
        except RuntimeError as error:
            if "subject validation" not in str(error):
                raise
            repaired = self._call_ollama(
                (
                    f"Repair this MiniMax H3 Ref2VA prompt. It failed validation: {error}\n\n"
                    f"Subject descriptions:\n{description_block}\n\n"
                    f"User directions:\n{extra_block}\n\n"
                    f"Prompt to repair:\n{assembled}\n\n"
                    "Rewrite the complete prompt with exactly the six sections in order: "
                    "subject_definitions, summary, retention_analysis, detailed_description, "
                    "overall_soundscape, non_diegetic_music. "
                    f"Define and retain every subject from <Subject 1> to <Subject {len(images)}> "
                    "in both subject_definitions and retention_analysis, using the descriptions above. "
                    "Keep the overall_soundscape and non_diegetic_music content unchanged. "
                    "Output only the six sections."
                ),
                ollama_url,
                prompt_model,
                temperature,
                "You repair MiniMax H3 Ref2VA prompts so every connected subject is defined "
                "and retained. Output only the six sections, with no preamble or HTML.",
            )
            return _format_ref2va_output(repaired, len(images))


NODE_CLASS_MAPPINGS = {
    "FlaminGalahImageDescriber": FlaminGalahImageDescriber,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "FlaminGalahImageDescriber": "Flamin Galah Image Prompt Builder (Ollama)",
}
