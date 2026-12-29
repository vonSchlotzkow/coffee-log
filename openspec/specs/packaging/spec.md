# packaging Specification

## Purpose

Defines the reproducible Python and Flet packaging configuration, local build automation, build-time version and release-notes bundling, static web bundling, and multi-channel GitHub Pages deployment for CoffeeLog.

## Requirements

### Requirement: Reproducible build configuration and static web bundling
The repository SHALL define a reproducible Python and Flet build configuration supporting local testing, linting, Python package builds, and standalone static Flet web builds (`flet build web` with hash routing) while excluding non-runtime repository files from packaged web assets.

#### Scenario: Building the static web bundle locally
- **WHEN** a developer runs the static web build task (with optional extra build arguments such as `--base-url`)
- **THEN** fresh version and release-notes metadata are generated before `flet build web` runs, and a standalone static web bundle is produced in `build/web/` configured with hash-based routing

#### Scenario: Excluding non-runtime files from web bundles
- **WHEN** the static Flet web build packages the application
- **THEN** repository metadata, tests, OpenSpec files, release-note sources, local storage directories, and virtual environments are excluded from the packaged app assets

#### Scenario: Running the Flet app via CLI or console script
- **WHEN** a user runs the application via `flet run` or the installed console entry point
- **THEN** the CoffeeLog Flet application launches cleanly using the configured application entry point

### Requirement: Bundle app version and structured release notes at build time
The package build configuration SHALL generate and bundle both VCS-derived version metadata and structured Reno release notes JSON into source distributions, wheels, and static Flet web bundles while keeping generated files out of version control and adding zero runtime dependencies.

#### Scenario: Source distribution and wheel include bundled version and release notes
- **WHEN** a source distribution (`sdist`) or wheel (`wheel`) is built from the repository (including two-stage `sdist` to gitless `wheel` builds)
- **THEN** the built distribution contains both the generated version metadata and structured `release_notes.json` package resource, and core runtime dependencies do not include `reno` or `reno-structured-output`

#### Scenario: Generated build artifacts stay untracked in git
- **WHEN** local builds generate the version metadata and `release_notes.json`
- **THEN** both generated files are ignored by git while the package resource directory remains present in fresh checkouts

#### Scenario: Static Flet web builds bundle fresh version and release notes
- **WHEN** the static Flet web bundle is built locally or in CI (for release tags, `main` pre-releases, or pull request previews)
- **THEN** fresh version and `release_notes.json` artifacts are generated from full git history before `flet build web` runs and are packaged inside the resulting web bundle so the deployed web app resolves the real version and release notes

### Requirement: Multi-channel GitHub Pages deployment
The repository SHALL include a GitHub Pages workflow that builds the static Flet web bundle and publishes release and pre-release channels simultaneously to isolated paths on the `gh-pages` branch while preserving `.nojekyll`.

#### Scenario: Release deployment from version tags
- **WHEN** a version tag matching `v*` is pushed
- **THEN** the workflow builds the static web bundle with `--base-url <repo>` and publishes it to the site root (`/`) of the `gh-pages` branch without removing `/next/` or `/pr/`

#### Scenario: Pre-release deployment from default branch
- **WHEN** commits are pushed to `main` or `workflow_dispatch` runs on a non-tag ref
- **THEN** the workflow builds the static web bundle with `--base-url <repo>/next` and publishes it to `/next/` on the `gh-pages` branch without removing the root release site or `/pr/`

#### Scenario: Concurrent pushes do not corrupt or drop unrelated channels
- **WHEN** multiple channels deploy concurrently against `gh-pages`
- **THEN** each channel mutates only its own target directory and retries `gh-pages` pushes on remote conflict without cancelling unrelated release, `main`, or other PR workflows

### Requirement: Pull request preview deployments on GitHub Pages
The GitHub Pages workflow SHALL publish isolated static web previews for same-repository pull requests under `/pr/<pr-number>/` on `gh-pages`, surface the preview URL via a sticky pull request comment and workflow job summary, and clean up each preview when its pull request closes.

#### Scenario: Preview deployment for same-repository pull requests
- **WHEN** a pull request from the same repository is opened, synchronized, or reopened
- **THEN** the workflow builds the static web bundle with `--base-url <repo>/pr/<pr-number>`, publishes it to `/pr/<pr-number>/` on `gh-pages` without removing the root site, `/next/`, or other pull request previews, writes the preview link to the workflow job summary, and creates or updates a single sticky comment on the pull request containing the live preview URL

#### Scenario: Automatic preview cleanup when a pull request closes
- **WHEN** a pull request from the same repository is closed (merged or unmerged)
- **THEN** the workflow removes `/pr/<pr-number>/` from `gh-pages` (and removes `pr/` if no previews remain) without rebuilding the web app, preserves all other channels and active pull request previews, and updates the sticky pull request comment if one exists to state that the preview was removed

#### Scenario: Fork pull requests skip preview publishing
- **WHEN** a pull request originates from a fork repository
- **THEN** the workflow does not push to `gh-pages` or post or edit pull request comments, avoiding permission errors and untrusted write-token execution
