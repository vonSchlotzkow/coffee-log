# release-notes Specification

## Purpose

Resolves the current CoffeeLog application version and loads bundled structured Reno release notes across native and static browser/WASM runtimes using only the Python standard library.

## Requirements

### Requirement: Resolve current application version across runtimes
The system SHALL resolve the current CoffeeLog application version at runtime from build-generated version metadata, falling back to installed distribution metadata and finally `"dev"` if neither is available, without requiring git at runtime.

#### Scenario: Version available from bundled build metadata
- **WHEN** the application runs in an environment with bundled build-generated version metadata (including static Flet web builds without `.dist-info`)
- **THEN** the resolved version equals the build-generated VCS version string rather than `"dev"`

#### Scenario: Fallback when build-generated version is absent
- **WHEN** build-generated version metadata is absent but distribution metadata is installed
- **THEN** the resolved version equals the installed package version

#### Scenario: Fallback in unbuilt bare source checkout
- **WHEN** neither build-generated version metadata nor installed distribution metadata is available
- **THEN** the resolved version falls back to `"dev"` without raising an error

### Requirement: Load and classify bundled structured release notes
The system SHALL load bundled structured release notes JSON using only the Python standard library, separating unreleased in-work entries (`meta.released == false`) from released version history (`meta.released == true`) in newest-first order, ordering standard Reno categories consistently, and normalizing reStructuredText formatting for display.

#### Scenario: Parsing unreleased and released versions
- **WHEN** bundled release notes contain an unreleased entry and one or more released entries
- **THEN** the loader exposes the unreleased entry separately from released history in newest-first order and preserves all present note categories

#### Scenario: Tagged release with no unreleased notes
- **WHEN** every entry in bundled release notes is marked released
- **THEN** the unreleased collection is empty and all released versions remain available in newest-first order

#### Scenario: Missing or unbuilt release notes resource
- **WHEN** the bundled release notes resource is missing or unreadable
- **THEN** the loader returns an unavailable/empty release-notes state without raising an unhandled exception

#### Scenario: Normalizing Reno note text for display
- **WHEN** release note items contain reStructuredText inline literals (double backticks) or wrapped multi-line paragraphs
- **THEN** the loader exposes clean normalized text while preserving raw structured JSON data

### Requirement: Surface app version, in-work status, and release notes in the Flet GUI
The Flet GUI SHALL surface the current application version and an unobtrusive in-work indicator (when unreleased entries exist) across wide and compact viewports without cluttering the journal header, and SHALL open a scrollable release-notes dialog displaying the current version, in-work (unreleased) entries, and full release history.

#### Scenario: Wide viewport shows clickable version and subtle in-work indicator
- **WHEN** the journal view renders on a wide viewport
- **THEN** the header displays the resolved application version (and a subtle in-work badge when unreleased entries exist) as an interactive control that opens the release-notes dialog without taking extra vertical space from the journal list

#### Scenario: Compact or mobile viewport keeps the header slim while keeping notes accessible
- **WHEN** the journal view renders on a narrow or compact viewport
- **THEN** the header displays a compact info/release-notes icon button (visually distinguished when in-work entries exist, with a tooltip showing the version) that opens the release-notes dialog without crowding the title bar

#### Scenario: Viewing version, in-work entries, and full release notes in the dialog
- **WHEN** the user activates the version or info/release-notes control
- **THEN** a scrollable dialog opens displaying the current application version, an "In Work (Unreleased)" section listing all unreleased categories when unreleased entries exist, and the full released history grouped by version and category, and closing the dialog preserves the active tab, route, and journal data

#### Scenario: Graceful dialog state when release notes are unavailable or empty
- **WHEN** the user opens the release-notes dialog in an unbuilt environment where bundled release notes are missing (or when no release-note entries exist)
- **THEN** the dialog still displays the current application version alongside a readable fallback message without crashing
