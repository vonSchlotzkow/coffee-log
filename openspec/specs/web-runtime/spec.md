# web-runtime Specification

## Purpose

Enables the CoffeeLog Flet application to run as a fully functional standalone static web (Pyodide/WASM) app with browser-persistent journal storage and bytes-based photo handling across page reloads.

## Requirements

### Requirement: Browser-persistent journal storage in static web builds
When running in a static browser/WASM environment, CoffeeLog SHALL persist all coffee records, tasting entries, and flavour selections across browser page reloads using client-side browser storage without requiring a backend server, while preserving existing local SQLite filesystem storage on native desktop and mobile runtimes.

#### Scenario: Journal records survive browser reload
- **WHEN** a user creates, edits, or deletes coffees and tasting entries in the static web app and reloads the browser page
- **THEN** the reloaded application restores the exact saved coffees, tasting entries, preparation contexts, place labels, ratings, impressions, and flavour selections

#### Scenario: First visit with empty browser storage
- **WHEN** a user opens the static web app in a browser with no previously saved CoffeeLog data
- **THEN** the application initializes an empty journal cleanly without startup errors

#### Scenario: Corrupted or incompatible browser storage payload
- **WHEN** previously persisted browser storage data cannot be decoded or restored
- **THEN** the application recovers gracefully to a usable state and informs the user rather than crashing on startup

#### Scenario: Native runtime storage behavior remains unchanged
- **WHEN** the application runs on a native desktop or mobile platform
- **THEN** it continues storing its SQLite database and photos directly in the local app data directory without depending on browser storage

### Requirement: Bytes-based photo selection, persistence, and rendering
CoffeeLog SHALL support selecting, previewing, persisting, displaying, replacing, and deleting tasting photos using raw image bytes so photo attachments work in static web builds and on any platform where the file picker does not return a local filesystem path.

#### Scenario: Attaching and displaying a photo in static web
- **WHEN** a user picks an image file in the static web app where the file picker returns image bytes without a filesystem path
- **THEN** the editor previews the selected image, saves the photo alongside the tasting entry, displays it in the tasting detail view, and restores the photo after a browser page reload

#### Scenario: Replacing or removing a persisted web photo
- **WHEN** a user replaces an existing tasting photo with a new image or removes the photo and saves (or deletes the tasting or its parent coffee)
- **THEN** the old photo data is removed from browser storage and no orphaned photo payload remains

#### Scenario: Rejecting unsupported or oversized photo uploads gracefully
- **WHEN** a user selects a file with an unsupported image type or a photo that exceeds safe browser storage limits (or triggers a storage quota error)
- **THEN** the application keeps existing saved journal data intact and displays a clear, actionable error message instead of crashing or losing the tasting record

#### Scenario: Native filesystem photo flow continues working
- **WHEN** a user picks a photo on a native platform that exposes a filesystem path (or bytes)
- **THEN** the application saves the photo into app-owned local storage and renders it reliably in editor preview and tasting detail views
