# Spec Delta

## ADDED Requirements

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
