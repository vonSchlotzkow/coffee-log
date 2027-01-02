# web-runtime Specification

## Purpose

Enables the CoffeeLog Flet application to run as a fully functional standalone static web (Pyodide/WASM) app with browser-persistent journal storage and bytes-based photo handling across page reloads.

## Requirements

### Requirement: Browser-persistent journal storage in static web builds
When running in a static browser/WASM environment, CoffeeLog SHALL persist all roasters, origins, coffees, coffee-origin links, tasting entries, and flavour selections across browser page reloads using client-side browser storage without requiring a backend server, migrating legacy v1 browser snapshots cleanly while preserving local SQLite storage on native runtimes.

#### Scenario: Journal records survive browser reload
- **WHEN** a user creates, edits, or deletes roasters, origins, coffees (including multi-origin blends and processing methods), and tasting entries in the static web app and reloads the browser page
- **THEN** the reloaded application restores the exact saved roasters, origins, coffees, coffee-origin links, tasting entries, preparation contexts, place labels, ratings, impressions, and flavour selections

#### Scenario: Legacy v1 browser journal payload migrates on load
- **WHEN** a user opens the upgraded static web app with an existing v1 browser storage payload containing coffees with plain-text roaster and origin values
- **THEN** the application migrates those plain-text values into deduplicated structured roaster and origin records linked to their coffees, preserves all coffees and tasting entries, and saves the migrated v2 payload cleanly

#### Scenario: First visit with empty browser storage
- **WHEN** a user opens the static web app in a browser with no previously saved CoffeeLog data
- **THEN** the application initializes an empty journal cleanly without startup errors

#### Scenario: Corrupted or incompatible browser storage payload
- **WHEN** previously persisted browser storage data cannot be decoded or restored
- **THEN** the application recovers gracefully to a usable state and informs the user rather than crashing on startup

#### Scenario: Native runtime storage behavior remains unchanged
- **WHEN** the application runs on a native desktop or mobile platform
- **THEN** it continues storing its SQLite database, photos, and logos directly in the local app data directory without depending on browser storage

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

### Requirement: Bytes-based roaster logo selection, persistence, and rendering
CoffeeLog SHALL support selecting, previewing, persisting, displaying, replacing, and deleting roaster logo images using raw image bytes so roaster logos work identically in static web builds and native runtimes without requiring a local filesystem path from the file picker.

#### Scenario: Attaching and displaying a roaster logo in static web
- **WHEN** a user picks a logo image for a roaster in the static web app where the file picker returns image bytes without a filesystem path
- **THEN** the editor previews the logo, persists it alongside the roaster record, displays it in roaster lists and detail views, and restores it after a browser page reload

#### Scenario: Replacing or removing a persisted roaster logo
- **WHEN** a user replaces an existing roaster logo, removes the logo and saves, or deletes the roaster
- **THEN** the old logo payload is removed from storage and no orphaned logo data remains

#### Scenario: Rejecting unsupported or oversized roaster logos gracefully
- **WHEN** a user selects a logo with an unsupported image type or a size that exceeds safe browser storage limits (or triggers a storage quota error)
- **THEN** the application keeps existing saved journal and roaster data intact and displays a clear, actionable error message instead of crashing

#### Scenario: Native filesystem roaster logo flow works reliably
- **WHEN** a user picks a roaster logo on a native platform that exposes a filesystem path or image bytes
- **THEN** the application saves the logo into app-owned local storage and renders it reliably in editor previews, roaster views, and coffee displays
