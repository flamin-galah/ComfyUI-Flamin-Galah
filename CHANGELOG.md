# Changelog

All notable changes to ComfyUI-Flamin-Galah are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
The version in `pyproject.toml` is the source of truth; see
[docs/RELEASING.md](docs/RELEASING.md) for how a release is cut.

## [Unreleased]

## [2.4.2] - 2026-12-26

### Changed

- The `extra_description` history moved from a full-width dropdown row under the field to a small History button in the run-info row; clicking it opens a popup list (with Clear history at the bottom). No extra node height.

## [2.4.1] - 2026-12-26

### Fixed

- The History row now reserves its layout height and grows a restored node that was saved before the row existed, instead of overlapping the widget below it.

## [2.4.0] - 2026-12-26

### Added

- Shared `extra_description` history on all three nodes: the last 30 entries are kept in the browser's local storage (recorded when a node runs or the field loses focus), with a History dropdown under the field to reuse one and a Clear button to wipe the list. Nothing is stored in the workflow file.

## [2.3.3] - 2026-12-21

### Security

- The Grok node now refuses any `grok_url` that is not `https://api.x.ai` (no userinfo, no non-443 port) before sending the API key, so a shared workflow cannot redirect the operator's xAI key to another host. Raised by ltdrdata reviewing ComfyUI-Manager PR #3762.

## [2.3.2] - 2026-12-21

### Fixed

- The run-info stamp reserves its space from node creation (faint "Not run yet" placeholder), so the node no longer grows when the first run finishes.

## [2.3.1] - 2026-12-21

### Added

- The run-info stamp now ends with the pack version (read from `pyproject.toml`), so the version that actually executed is visible on the node even when Manager's display lags the registry.

## [2.3.0] - 2026-12-21

### Added

- IMAGE batch splitting on both builders: a batch of stills on one socket becomes separate Ref2VA subjects in order, followed by the next socket's images, capped at eight subjects. Single images behave as before.

## [2.2.1] - 2026-12-21

### Changed

- Actionable error messages: missing Ollama models name the exact `ollama pull` command, unreachable Ollama names the URL tried, empty replies explain the likely cause, and Grok 401/429 say what to check.
- Big writer calls (Ref2VA core and repair, Prompt Director) now allow up to 600 seconds instead of 180, so slow models finish rather than timing out; description calls keep 180.

## [2.2.0] - 2026-12-21

### Added

- Vision descriptions are now cached persistently across ComfyUI restarts (small JSON file in the pack, capped at 256 entries), so re-running a workflow skips re-describing unchanged stills.
- Mocked unit tests in `tests/` (14 tests, no ComfyUI/Ollama/Grok needed) covering node registration, image sockets, the `think: false` payload, Ref2VA/T2VA generation, retry and the description cache; CI runs them plus a frontend syntax check on every push.

## [2.1.2] - 2026-12-20

### Fixed

- Nodes keep the size the user sets. The frontend no longer forces a 180px directions box or recomputes node height after runs and socket changes; the run-info stamp adds room once when first shown, then leaves sizing alone.

## [2.1.1] - 2026-12-20

### Removed

- The `duration_seconds`, `avoid` and `subject_roles` fields added to both Image Prompt Builders in 2.1.0, at the maintainer's request. The builders are back to their 2.0.2 layout; the Prompt Director's duration and negative notes are unchanged.

## [2.1.0] - 2026-12-20

### Added

- Both Image Prompt Builders gain `duration_seconds` (shot length 4–15s, `0` leaves it unstated), `avoid` (writer steering that never appears in the finished H3 prompt) and `subject_roles` (one name/role per line in image order, so Ref2VA subjects carry your names). Defaults leave existing workflows unchanged; the Prompt Director already had duration and negative notes.

## [2.0.2] - 2026-12-20

### Fixed

- Ollama calls now send `think: false`, so thinking models (such as Gemma 4 26B) return their answer in `content` instead of spending the reply on reasoning and returning empty content.

### Changed

- README Ollama alternatives: added `huihui_ai/gemma-4-abliterated:26b` as the big-VRAM uncensored option and `qwen3-vl:8b` as the vision specialist; `llama3.2-vision` now flagged as not loading on current Ollama.

## [2.0.1] - 2026-12-18

### Fixed

- Builder nodes now drop the legacy plain `image` socket older pack versions left in saved workflows (connected sockets are never removed).
- Package description now mentions Ref2VA and the eight reference stills.

### Added

- README badge row (release, ComfyUI, Ollama, Grok, MIT, Built with Muse) and table of contents.

## [2.0.0] - 2026-12-17

### Added

- Release automation: a GitHub Actions workflow that publishes version
  bumps to the Comfy Registry, a workflow that creates tagged GitHub
  releases from this changelog, and maintainer release notes.

### Removed

- The Flamin Galah Shutdown node. The pack is now the three MiniMax H3
  prompt nodes only; workflows using the shutdown node will need it
  removed or replaced before updating.

### Fixed

- README installation now leads with ComfyUI-Manager / the Comfy
  Registry instead of a supplied ZIP, and the multi-image examples
  cover up to eight reference stills with official `<Picture N>` labels.

## [1.5.0] - 2026-12-17

### Added

- ComfyUI progress-bar updates on all three prompt nodes, advancing with
  each model call so a long run no longer looks like a hang.
- A run-info stamp on the finished node (mode, image count, models used,
  prompt length and elapsed time), also printed to the console.
- Retry with backoff for transient Ollama and Grok failures: connection
  errors, timeouts and HTTP 429/5xx responses are retried twice with
  2-second then 5-second pauses. Permanent errors such as a bad API key
  still fail immediately.

### Fixed

- Registry package name restored to lowercase `comfyui-flamin-galah` to
  match the existing Comfy Registry node ID; the capitalised name was
  rejected as a duplicate node for the same repository.

## [1.4.0] - 2026-12-17

### Added

- Session cache for vision image descriptions, shared by all three prompt
  nodes. Re-running after tweaking the directions reuses the descriptions
  and only re-runs the writer; changing the vision model or temperature
  describes the images again. The cache holds up to 64 descriptions and
  clears when ComfyUI restarts.

## [1.3.2] - 2026-12-17

### Fixed

- Ref2VA output now uses the official MiniMax H3 `<Picture N>` labels in
  the subject definitions and retention analysis, normalised in code if
  the model writes them without the angle brackets.

### Added

- Console warning when a generated H3 prompt exceeds MiniMax H3's
  7,000-character limit. The prompt is still returned.

## [1.3.1] - 2026-12-17

### Changed

- The Grok Image Prompt Builder and the Prompt Director now downsize
  vision images to a 1024px maximum side and send them as JPEG, matching
  the Ollama builder, instead of sending full-resolution PNGs. Uploads
  are much smaller and faster; images already under 1024px are unchanged.

## [1.3.0] - 2026-12-17

### Added

- Dynamic image sockets on both Image Prompt Builders, up to `image_8`.
  A fresh node shows `image_1` and `image_2`; connecting an image reveals
  the next socket, and disconnecting removes trailing empty sockets.
  Existing workflows using `image_1` to `image_4` keep their links.
- Ref2VA handling generalised beyond four subjects, up to eight
  reference images.

## [1.2.0] - 2026-12-17

### Added

- `unload_after_run` toggle on both Ollama nodes: when on, the models
  used are unloaded from Ollama after the run (`keep_alive: 0`), freeing
  VRAM for generation. Off by default.
- Parallel image descriptions in the Ollama Image Prompt Builder, up to
  four at a time.
- Pre-run vision-model check: the Ollama builder fails early with a clear
  message if the selected vision model has no vision capability or is not
  installed.

## [1.1.0] - 2026-12-17

### Added

- Optional `image_3` and `image_4` inputs on both Image Prompt Builders
  (added 2026-12-16, first released in this version). One image writes
  I2V/I2I (I2VA on Grok); two to four write Ref2VA, or a multi-subject
  paragraph in the Ollama builder's Image to Image mode. Connected images
  are numbered in socket order.
- Ref2VA subject validation on both builders: every connected subject
  must appear in the subject definitions and retention analysis, with no
  unexpected subjects. One repair retry is attempted before the node
  reports a clear validation error.

### Fixed

- Text-only T2VA output from the Ollama builder no longer carries the
  first-frame `<Picture 1>` line, which only belongs in I2VA prompts.

## [1.0.20] and earlier

Releases up to 1.0.20 predate this changelog. They provided the Prompt
Director (Ollama), the Image Prompt Builders (Ollama and Grok) with up to
two reference images, and the Shutdown node.
