<p align="center">
  <img src="docs/banner.png" alt="Flamin Galah">
</p>

<p align="center">
  <a href="https://github.com/flamin-galah/ComfyUI-Flamin-Galah/releases"><img src="https://img.shields.io/github/v/release/flamin-galah/ComfyUI-Flamin-Galah?style=for-the-badge&label=Release" alt="Latest release"></a>
  <a href="https://www.comfy.org/"><img src="https://img.shields.io/badge/ComfyUI-Custom%20Nodes-purple?style=for-the-badge" alt="ComfyUI custom nodes"></a>
  <a href="https://ollama.com/"><img src="https://img.shields.io/badge/Ollama-Local%20Models-black?style=for-the-badge" alt="Ollama local models"></a>
  <a href="https://grok.x.ai"><img src="https://img.shields.io/badge/Grok-xAI%20API-black?style=for-the-badge&logo=x&logoColor=white" alt="xAI Grok API"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Open%20Source-MIT-green?style=for-the-badge" alt="Open Source MIT"></a>
  <a href="https://muse.ai"><img src="https://img.shields.io/badge/Built%20with-Muse-0082FB?style=for-the-badge&logo=meta&logoColor=white" alt="Built with Muse"></a>
</p>

# ComfyUI Flamin Galah

**Director-style prompt building for MiniMax H3, powered by local Ollama models or the xAI Grok API.**

Turn scene directions or reference images into structured video prompts, including visual descriptions, soundscapes, and music guidance. One image writes an I2VA first-frame prompt; two to eight images write a full-reference Ref2VA prompt with a validated `<Subject N>` per still. All three nodes are geared towards **MiniMax H3**.

Every node returns one `STRING` output named **`h3_prompt`**. This pack builds prompts; it does **not** generate images or videos, install MiniMax models, or submit video-generation jobs.

[Repository](https://github.com/flamin-galah/ComfyUI-Flamin-Galah) · [Ollama](https://ollama.com/) · [xAI API documentation](https://docs.x.ai/)

## Contents

- [Nodes at a glance](#nodes-at-a-glance)
- [Installation](#installation)
- [Ollama setup](#ollama-setup)
- [Grok setup](#grok-setup)
- [Node reference](#node-reference)
- [Prompt structure and examples](#prompt-structure-and-examples)
- [Example workflows](#example-workflows)
- [Licence and support](#licence-and-support)
- [Changelog](#changelog)

## Nodes at a glance

The nodes appear under **Add Node → prompt → Flamin Galah**.

| Node | Input workflow | Provider | Output |
| --- | --- | --- | --- |
| **Flamin Galah Prompt Director (Ollama)** | Scene fields; optional first-frame image | Ollama | H3-style T2VA or I2VA prompt |
| **Flamin Galah Image Prompt Builder (Ollama)** | Dynamic image sockets up to `image_8`, plus scene directions | Ollama | I2V or I2I from one image, Ref2VA from two or more, or T2VA with no image |
| **Flamin Galah Image Prompt Builder (Grok)** | Dynamic image sockets up to `image_8`, plus scene directions | xAI Grok API | I2VA from one image, Ref2VA from two or more, or T2VA with no image |

**T2VA** means the pack's text-to-video-with-audio prompt mode. **I2VA** means its image-to-video-with-audio prompt mode. These labels describe prompt text, not generation performed by the nodes.

## Installation

### ComfyUI-Manager / Comfy Registry (recommended)

Search for **Flamin Galah** in ComfyUI-Manager and install, or from a
terminal:

```bash
comfy node install comfyui-flamin-galah
```

(the `comfy` command comes from
[comfy-cli](https://docs.comfy.org/comfy-cli/getting-started); Manager
users don't need it.)

Then fully restart ComfyUI and add the nodes from **prompt → Flamin
Galah**. Updates arrive through
Manager as new versions are published to the
[Comfy Registry](https://registry.comfy.org).

### Clone the repository

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/flamin-galah/ComfyUI-Flamin-Galah.git
```

Fully restart ComfyUI, then reload its browser interface. Update later
with `git pull` inside the cloned folder.

### Manual ZIP

Download the source ZIP from the
[releases page](https://github.com/flamin-galah/ComfyUI-Flamin-Galah/releases)
(or **Code → Download ZIP**), extract it, and place the folder inside
`ComfyUI/custom_nodes/`, renamed to `ComfyUI-Flamin-Galah` if needed.

Whichever route you use, the resulting layout should be:

```text
ComfyUI/
└── custom_nodes/
    └── ComfyUI-Flamin-Galah/
        ├── __init__.py
        ├── nodes/
        └── web/
```

**Do not keep two active copies of this pack in `custom_nodes`**, and
avoid an extra nested `ComfyUI-Flamin-Galah/ComfyUI-Flamin-Galah/`
folder.

### Requirements

- A working ComfyUI installation.
- `torch`, `numpy`, and `Pillow`, normally included with ComfyUI.
- Ollama with installed models for the two local nodes, or an xAI API key for the Grok node.

There are no additional Python dependencies declared by the pack.

## Ollama setup

The **Prompt Director** and **Image Prompt Builder (Ollama)** call Ollama's `/api/chat` endpoint. The default server is `http://localhost:11434`.

1. Install and start [Ollama](https://ollama.com/download).
2. Pull the ideal model for both vision and writing:

   ```bash
   ollama pull s1gnature/gemma4-uncensored-mtp:e4b-q4_k_m
   ```

   - **`s1gnature/gemma4-uncensored-mtp:e4b-q4_k_m`** is the recommended ideal model. It is uncensored, accepts image input (so it works as both the **vision model** and the **writer model**), and is a strong fit for adult-oriented prompt writing. It needs a recent Ollama and roughly 10 GB of VRAM or 16 GB of unified memory.

3. Optional alternatives if you prefer other models:

   ```bash
   ollama pull huihui_ai/gemma-4-abliterated:26b
   ollama pull gemma4:e4b
   ollama pull qwen3-vl:8b
   ollama pull goonsai/qwen2.5-3B-goonsai-nsfw-100k
   ```

   - **`huihui_ai/gemma-4-abliterated:26b`** is a big-VRAM option: an uncensored (abliterated) Gemma 4 26B that accepts image input, so it covers both vision and writing like the recommended model. About 18 GB to download; allow roughly 24 GB of VRAM or unified memory. Capable, but slow in this multi-call pipeline — the recommended e4b is much quicker per run.
   - **`gemma4:e4b`** is the official general-purpose model that also accepts image input.
   - **`qwen3-vl:8b`** is the official Qwen vision specialist (about 6 GB) and a strong `vision_model` choice; pair it with an uncensored writer if adult-oriented output matters.
   - **`goonsai/qwen2.5-3B-goonsai-nsfw-100k`** is a small (about 6 GB), **text-only** writer model. Use it for `ollama_model` or `prompt_model`, not for `vision_model`.
   - Other vision alternatives include `qwen2.5vl` and `llava`. Avoid `llama3.2-vision` for now: it reportedly no longer loads on current Ollama versions. A text-writing alternative is `llama3.2`.

4. Start or restart ComfyUI after the models are available.
5. Explicitly select **`s1gnature/gemma4-uncensored-mtp:e4b-q4_k_m`** (or another vision-capable model) for both `vision_model` and the writer (`ollama_model` / `prompt_model`).

The correct official Qwen vision tag is **`qwen2.5vl`**, not `qwen2.5-vl`. See the [huihui_ai Gemma 4 abliterated page](https://ollama.com/huihui_ai/gemma-4-abliterated), the [Qwen3-VL library page](https://ollama.com/library/qwen3-vl), the [Gemma 4 library page](https://ollama.com/library/gemma4), and the [goonsai model page](https://ollama.com/goonsai/qwen2.5-3B-goonsai-nsfw-100k).

Model suitability, resource requirements, and response quality depend on the model you select. The `goonsai` model is a community fine-tune intended for adult-oriented prompt writing. For adult-themed creative requests, follow each model's applicable terms and your local laws; support is not guaranteed by this pack.

### Model dropdowns and remote servers

The dropdowns are populated from `GET /api/tags` when ComfyUI requests the node's input schema. Current discovery uses the default localhost server; it does **not** use the custom `ollama_url` widget value.

Installed model names are sorted alphabetically and are not filtered by vision capability. The first selected model may therefore be unsuitable for image input. Restarting ComfyUI is the simplest way to refresh the choices after starting Ollama or pulling a model.

Changing `ollama_url` changes the destination of generation requests. A remote URL sends prompt and image data to that server; the workflow is only local when the configured server is local.

## Grok setup

**Flamin Galah Image Prompt Builder (Grok)** uses this endpoint by default:

```text
https://api.x.ai/v1/chat/completions
```

Provide a key through an environment variable in the process that launches ComfyUI:

```bash
# Linux / macOS shell
export XAI_API_KEY="YOUR_XAI_API_KEY"
```

```powershell
# Windows PowerShell
$env:XAI_API_KEY = "YOUR_XAI_API_KEY"
```

`GROK_API_KEY` is also supported. Alternatively, enter the key in the node's `api_key` widget; a non-empty widget value takes precedence over the environment variables.

**Environment variables are preferable for shareable workflows.** The key widget is a normal visible string field. Check saved workflow files for secrets before sharing them.

The current dropdown contains `grok-4.7`, `grok-4.6`, `grok-4.5`, `grok-4`, and `grok-2-vision-1212`, with `grok-4.7` selected by default. This is a hard-coded list, not live account discovery. Model availability and image support depend on the provider and your account; consult the [current model catalog](https://docs.x.ai/developers/models).

> **Privacy:** the Grok node uploads every connected image (the first item of each batch, downsized to 1024px JPEG) and sends prompt text to the configured endpoint. A custom `grok_url` also receives the bearer API key. Use a trusted HTTPS endpoint, and inspect endpoint settings in workflows received from others. Provider usage charges may apply.

## Node reference

### Flamin Galah Prompt Director (Ollama)

![Flamin Galah Prompt Director (Ollama) — example workflow](docs/prompt_director_ollama.png)

Builds a prompt from scene directions and filmmaker-style controls using Ollama.

- **Without an image:** writes a T2VA-style prompt.
- **With an image:** asks a vision model to describe frame 0, then asks a writer model to develop the requested scene as an I2VA-style prompt.
- **Output:** `h3_prompt` (`STRING`).

#### Main widgets

| Widget | Purpose |
| --- | --- |
| `extra_description` | Subject, scene, action, and continuation. Multiline editor; the frontend requests a taller editor for this node. |
| `camera` | Camera angle or motion preset, such as static wide shot, slow push-in, orbit, handheld, or pan. |
| `style` | Visual style preset, including live-action, photorealistic, glamour, anime, cyberpunk, or documentary. |
| `lighting` | Lighting preset, including candlelight, neon, golden hour, moonlight, or chiaroscuro. |
| `duration_seconds` | Desired duration written into the prompt, not a video-generator setting. Backend range: 4–15 seconds. |
| `include_dialogue` | Enables insertion of the supplied dialogue. |
| `dialogue_speaker` | Speaker label. |
| `dialogue` | Exact line to insert; leading and trailing whitespace is trimmed. |
| `dialogue_language` | Language tag. Selecting `other` inserts an unlabelled `<d>…</d>` tag. |
| `soundscape` | Desired diegetic audio, such as ambience, breathing, fabric movement, or footsteps. |
| `music` | Non-diegetic score guidance. Use `N/A` for no score. |
| `extra_details` | Additional texture, atmosphere, depth of field, or scene details. |
| `ollama_model` | Text-writing model. |

Every node keeps a shared history of recent `extra_description` entries in the browser (last 30, recorded when a node runs or the field loses focus): pick one from the History button in the run-info row to reuse it, or Clear history in that popup to wipe the list. It lives in the browser's local storage, never in the workflow file.

The duration pills offer **4, 5, 6, 7, 8, 9, 10, 12, and 15 seconds**. Any duration the model wrote (for example “lasts about 5 seconds”) is replaced with the selected value.

#### Optional inputs

| Input | Purpose |
| --- | --- |
| `image` | Connecting an `IMAGE` enables image-based prompting. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `vision_model` | Model used to describe the connected image; select a vision-capable model. |
| `ollama_url` | Server URL; defaults to `http://localhost:11434`. |
| `temperature` | Generation temperature; defaults to `0.7`. |
| `negative_notes` | Guidance supplied to the writer, not a separate output field. |
| `lora_tags` | Appends a `LoRA tag:` section after the prompt when populated. |
| `unload_after_run` | When on, unloads the Ollama model(s) used by the run (`keep_alive: 0`) so their VRAM is freed for generation. Default off. |

The writer is instructed to preserve the reference image, describe camera motion, separate visuals from audio, and avoid inventing dialogue. These are model instructions, not a guarantee that every response satisfies every rule.

If the writer fails, this node returns a structured text fallback and logs the failure. If image description fails, the node stops with an error rather than returning a prompt that never saw the image; select a vision-capable model or disconnect the image to write a text-only prompt.

### Flamin Galah Image Prompt Builder (Ollama)

![Flamin Galah Image Prompt Builder (Ollama) — example workflow](docs/image_prompt_builder_ollama.png)

Starts from still images and uses separate Ollama vision and writing passes. It does not accept video input.

1. The vision model describes each connected image (first item of each batch, downsized to a max side of 1024 px and encoded as JPEG). With one image connected, that still is the first frame. With two or more connected (sockets appear as you connect them, up to `image_8`), the stills are subject references — Picture 1 onwards in socket order — and **Image to Video** mode writes a six-section Ref2VA prompt with one `<Subject N>` per connected image; **Image to Image** mode writes a multi-subject paragraph instead. With no image connected, `extra_description` alone drives a text-only prompt.
2. **Grok-style enhance pass** (Image to Video with a non-empty `extra_description`): a dedicated writer call rewrites the description into a stronger `[Shot 1]` paragraph. It locks the source identity, clothing, style, lighting, and composition at 0.00 seconds, then develops every user request only as action and camera that continues after the first frame. It will not turn an illustration or stylized image into live-action. If `extra_description` is empty, a lighter continuation writer is used instead.
3. In **Image to Video** mode, separate calls then write the soundscape and non-diegetic music. **Image to Image** mode skips those calls and returns a plain paragraph.

| Input | Purpose |
| --- | --- |
| `image_1` | Optional `IMAGE`. Alone, the first-frame still. With other images, the Picture 1 subject source. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `image_2` | Optional `IMAGE`. Alone, the first-frame still. With other images, the next subject source in socket order. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `image_3` | Optional `IMAGE`. Alone, the first-frame still. With other images, the next subject source in socket order. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `image_4` … `image_8` | Optional `IMAGE` sockets that appear as you connect images (one spare socket is always shown, up to `image_8`). Alone, a still is the first frame; with other images, each is the next subject source in socket order. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `output_mode` | `Image to Video` or `Image to Image`. |
| `extra_description` | Additional action, camera direction, or continuation; empty by default. |
| `vision_model` | Vision-capable Ollama model. |
| `prompt_model` | Ollama writer model. |
| `temperature` | Defaults to `0.2`. |
| `ollama_url` | Defaults to `http://localhost:11434`. |
| `lora_tag` | Optional text appended as a `LoRA tag:` section. |
| `unload_after_run` | When on, unloads the Ollama model(s) used by the run (`keep_alive: 0`) so their VRAM is freed for generation. Default off. |

**Image to Video output:** starts with `For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.`, followed by one blank line and the three H3 fields. The formatter adds the reference line and a `[Shot 1]` prefix. It does not inject a live-action style. `non_diegetic_music` is written from the shot unless the user asks for no music.

**Image to Image output:** a plain prompt paragraph rather than the three video fields. It still uses the output socket named `h3_prompt`.

The enhance pass (and the lighter fallback) is instructed to establish the image's exact opening style, composition, appearance, pose, lighting, and spatial relationships before developing the requested action. Changes belong after frame 0. `overall_soundscape: N/A` is reserved for explicitly requested complete silence; a quiet or static image alone is not a silence request. Empty video descriptions or soundscapes raise an error rather than silently creating an incomplete prompt.

With two or more images connected, the vision descriptions run concurrently (up to four at a time) (Ollama may still serialise them server-side depending on its parallel-request settings). Before describing, the node checks Ollama's reported model capabilities and fails early if the selected `vision_model` cannot see images. All three vision nodes downsize images sent to the model to a maximum side of 1024 pixels and encode them as JPEG, which keeps uploads and image-token costs down without hurting descriptions. H3 prompts longer than MiniMax's 7,000-character limit print a console warning (the prompt is still returned so you can trim it yourself). Vision descriptions are cached persistently (a small JSON file in the pack's `nodes` folder, capped at 256 entries), keyed by image, model and temperature, so re-running after tweaking directions — even after restarting ComfyUI — skips re-describing unchanged stills. Delete `.description_cache.json` to clear it. Runs show progress on the node and finish with a run-info line (mode, image count, models, prompt length, elapsed time); transient Ollama/Grok failures (connection errors, timeouts, HTTP 429/5xx) retry twice with backoff before giving up.

### Flamin Galah Image Prompt Builder (Grok)

![Flamin Galah Image Prompt Builder (Grok) — example workflow](docs/image_prompt_builder_grok.png)

Uses the configured xAI-compatible API rather than Ollama.

1. With one image connected, describes that still, then rewrites it when `extra_description` is non-empty.
2. With two or more images connected (sockets appear as you connect them, up to `image_8`), writes an official H3 full-reference prompt. The stills are subject references — Picture 1 onwards in socket order, with one `<Subject N>` per image — not first and last frames.
3. With no image, writes a T2VA shot from `extra_description`. Text-only mode requires that field.
4. One-image and text-only paths generate a soundscape and a non-diegetic music line. Music is `N/A` only when the user asks for no music.
5. Returns an I2VA block for one image, a six-section Ref2VA block for two or more images, or a T2VA block when no image is connected.

| Input | Purpose |
| --- | --- |
| `image_1` | Optional `IMAGE`. Alone, an I2VA still. With other images, the Picture 1 subject source. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `image_2` | Optional `IMAGE`. Alone, an I2VA still. With other images, the next subject source in socket order. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `image_3` | Optional `IMAGE`. Alone, an I2VA still. With other images, the next subject source in socket order. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `image_4` … `image_8` | Optional `IMAGE` sockets that appear as you connect images (one spare socket is always shown, up to `image_8`). Alone, a still is an I2VA frame; with other images, each is the next subject source in socket order. A batch on one socket splits into separate subjects in order (eight subjects maximum across all sockets). |
| `extra_description` | Additional action, camera direction, or continuation; empty by default. |
| `api_key` | Optional widget key; otherwise resolved from the environment. |
| `grok_url` | API endpoint; use only a trusted destination. |
| `grok_model` | Model selected from the bundled list. |
| `temperature` | Defaults to `0.2`. |

Model calls per run, since Grok usage is billed: **Ref2VA** (two or more images) makes one call with all stills attached, plus one repair retry only if subject validation fails. **Text-only** makes three calls (shot, soundscape, music). **One image** makes three calls, or four when `extra_description` triggers the rewrite pass; the image is attached to the description call and later calls use text derived from it. API failures raise errors rather than using the Prompt Director's structured fallback.

## Prompt structure and examples

The video-oriented paths use these fields:

```text
integrated_multimodal_description: [Shot 1] ...

overall_soundscape: ...

non_diegetic_music: ...
```

### Text-based video prompt

```text
integrated_multimodal_description: [Shot 1] Live-action cinematic. A woman in a red coat stands beside a rain-streaked window and slowly turns towards the room. The camera makes a gentle push-in. Warm practical lighting contrasts with the cool blue street outside. The shot lasts about 5 seconds.

overall_soundscape: Rain taps against the glass. Fabric rustles as she turns. Quiet room tone continues underneath.

non_diegetic_music: N/A
```

### Image-based video prompt

The Prompt Director's image path and the Grok node prepend:

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] The scene begins from the supplied still, preserving the subject, clothing, composition, and lighting. The subject slowly turns towards the camera as it moves forward.

overall_soundscape: Soft fabric movement and quiet room ambience.

non_diegetic_music: Sparse piano notes at a slow tempo, joined by a soft sustained pad that fades at the end.
```

Multi-image output (two to eight stills on either Image Prompt Builder node) uses MiniMax H3 full-reference sections, not bracketed production headings. Both nodes validate that every connected subject is defined and retained, retry once with a repair prompt if one is missing or an unexpected subject appears, and fail with a clear error if the repair still does not validate. Character stills are cited inside `<Subject 1>` to `<Subject 8>` as connected; standalone `<Picture N>` lines are reserved for concrete frame anchors.

```text
subject_definitions:
<Subject 1> is the primary subject shown in <Picture 1>, with that still's face, hair, clothing, and distinctive features.
<Subject 2> is the secondary subject shown in <Picture 2>, with that still's face, hair, clothing, and distinctive features.

summary:
[reference generation] <Subject 1> and <Subject 2> meet in the requested scene while both identities stay intact.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - identity, facial features, clothing, and visual characteristics from <Picture 1> are retained.
<Subject 2> (appears in [Shot 1]): fully_preserved - identity, facial features, clothing, and visual characteristics from <Picture 2> are retained.

detailed_description:
[Shot 1] ...

overall_soundscape:
...

non_diegetic_music:
...
```

### Ollama Image Prompt Builder video output

The local Image Prompt Builder uses MiniMax's official I2VA opening line in **Image to Video** mode. The `<Picture 1>` marker identifies the actual first frame. The opening visual style and composition must come from that image, not an unconditional live-action preset.

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] 2D vector illustration. The pink cockatoo logo shown in <Picture 1> begins in the same profile, with its pale crest, magenta circular backdrop, black background, palette, and composition preserved. After the opening frame, the crest gently bobs and the bird makes a slight head tilt. The camera pushes in with small amplitude at slow speed while the graphic style remains consistent.

overall_soundscape: Soft feather rustling accompanies the crest movement over a faint airy background.

non_diegetic_music: A light mallet pattern at a moderate tempo, thinning out as the push-in ends.
```

These examples illustrate the pack's intended format. See [MiniMax's official base prompt guide](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/docs/VIDEO_PROMPT_WRITING_GUIDE_base_en.md), especially sections 2.1, 3.1, 4.1, and 4.6, and the [ComfyUI H3 prompt guide](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-prompt-guide). Image to Image mode remains a plain paragraph with no first-frame line. Populated LoRA fields append an extra section, so leave them blank if your downstream consumer expects only the reference line and three fields. Model-generated content still needs review against the actual image; correct structure alone does not guarantee visual fidelity.

## Example workflows

**Text-based video prompting**

```text
Flamin Galah Prompt Director (Ollama) → h3_prompt → your MiniMax H3 prompt consumer
```

**Image-based prompting with the director**

```text
Load Image → Flamin Galah Prompt Director (Ollama) [image input] → h3_prompt
```

**Local image-to-video prompting**

```text
Load Image → Flamin Galah Image Prompt Builder (Ollama) → h3_prompt
```

**Grok image-to-video prompting**

```text
Load Image → Flamin Galah Image Prompt Builder (Grok) → h3_prompt
```

**Multi-image reference prompting**

```text
Load Image (primary) → image_1
Load Image (secondary) → image_2
Load Image (third, optional) → image_3
Load Image (more, optional) → image_4 … image_8 (sockets appear as you connect)
Flamin Galah Image Prompt Builder (Ollama or Grok) → h3_prompt
```

## Licence and support

MIT — see [LICENSE](LICENSE). Bug reports and feature requests are
welcome in the
[issue tracker](https://github.com/flamin-galah/ComfyUI-Flamin-Galah/issues);
please include your ComfyUI version, the node involved, and the console
output or run-info line from the failed run.

## Changelog

Release history is in [CHANGELOG.md](CHANGELOG.md). Maintainers: see
[docs/RELEASING.md](docs/RELEASING.md) for how a release is cut and
published to the Comfy Registry.
