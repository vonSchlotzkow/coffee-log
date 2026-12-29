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
