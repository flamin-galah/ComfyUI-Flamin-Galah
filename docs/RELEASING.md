# Releasing Flamin Galah

A release is three things kept in step: the version in `pyproject.toml`,
an entry in `CHANGELOG.md`, and publication. Two GitHub Actions workflows
do the publishing:

- `.github/workflows/publish_action.yml` publishes to the
  [Comfy Registry](https://registry.comfy.org) (which powers
  ComfyUI-Manager) whenever `pyproject.toml` changes on `main`, and can
  also be run manually from the Actions tab.
- `.github/workflows/release.yml` creates a tagged GitHub release using
  the matching `CHANGELOG.md` section as the release notes. Run it from
  the Actions tab with the version number, or push a `vX.Y.Z` tag.

## One-time setup

The registry workflow needs an API key, stored as a repository secret —
never committed to the repo:

1. Sign in at [registry.comfy.org](https://registry.comfy.org) and open
   your publisher (`flamin-galah`, matching `PublisherId` in
   `pyproject.toml`).
2. Create an API key for publishing and copy it. It cannot be recovered
   later; if it is lost, create a new one.
3. In GitHub, go to this repository's **Settings → Secrets and variables
   → Actions → New repository secret**, name it
   `REGISTRY_ACCESS_TOKEN`, and paste the key.

Until that secret exists, the publish workflow will fail if it runs; the
rest of the repository is unaffected.

## Cutting a release

1. Make the changes and test them in a real ComfyUI install.
2. Bump `version` in `pyproject.toml`:
   - patch (`1.5.1`) for fixes,
   - minor (`1.6.0`) for new features that keep existing workflows working,
   - major (`2.0.0`) for changes that break saved workflows.
3. Move the `## [Unreleased]` notes in `CHANGELOG.md` into a new
   `## [X.Y.Z] - YYYY-MM-DD` section, keeping an empty Unreleased section
   at the top.
4. Commit and push to `main`. The `pyproject.toml` change triggers the
   registry publish automatically.
5. Create the GitHub release: Actions tab → **Create GitHub release** →
   **Run workflow** → enter the version without the leading `v`. The
   workflow checks it against `pyproject.toml` and `CHANGELOG.md`, then
   tags `vX.Y.Z` and publishes the release notes.
6. Check the result: the new version on
   [registry.comfy.org](https://registry.comfy.org), installable through
   ComfyUI-Manager, and the release on GitHub.

## Notes

- Publishing the same version twice is rejected by the registry, so every
  publish needs a fresh version bump. If a publish run fails before
  uploading, fix the cause and re-run it from the Actions tab rather than
  bumping again.
- The registry archive excludes `.github/` via `.comfyignore`; everything
  else in the repository ships, so keep secrets and test artefacts out of
  the tree.
