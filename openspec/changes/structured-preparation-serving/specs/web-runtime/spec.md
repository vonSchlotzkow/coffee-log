# Spec Delta

## ADDED Requirements

### Requirement: Browser persistence for preparation profiles and serving details
When running in a static browser/WASM environment, CoffeeLog SHALL persist all preparation profiles and tasting serving details (linked preparation, brew method, serving style, temperature, and milk) across browser page reloads and automatically upgrade prior browser storage snapshots without losing existing records.

#### Scenario: Preparation profiles and serving details survive browser reload
- **WHEN** a user creates, edits, or deletes preparation profiles and logs tastings with serving styles, temperature, and milk modifiers in the static web app and reloads the browser page
- **THEN** the reloaded application restores the exact saved preparation profiles (including icon choices), linked preparations, brew methods, serving styles, temperature, and milk values

#### Scenario: Prior browser storage snapshot upgrades cleanly on load
- **WHEN** a user opens the upgraded static web app with an existing browser storage snapshot saved before preparation profiles and serving fields were added
- **THEN** the application upgrades the snapshot cleanly, preserves all existing coffees, tastings, brew methods, and flavours, and saves the upgraded snapshot without startup errors

### Requirement: Bytes-based custom preparation icon persistence and rendering
CoffeeLog SHALL support selecting, previewing, persisting, displaying, replacing, and deleting custom preparation icon images using raw image bytes with type and size validation so custom preparation icons work identically in static web builds and native runtimes.

#### Scenario: Attaching and displaying a custom preparation icon in static web
- **WHEN** a user picks a custom icon image for a preparation profile in the static web app where the file picker returns image bytes without a filesystem path
- **THEN** the editor previews the icon, persists it alongside the preparation profile, displays it in the Setups list, preparation detail view, and linked tastings, and restores it after a browser page reload

#### Scenario: Replacing or removing a custom preparation icon cleans up storage
- **WHEN** a user replaces a preparation's custom icon image, switches back to a built-in icon, or deletes the preparation profile
- **THEN** the previous custom icon payload is removed from storage and no orphaned icon data remains

#### Scenario: Rejecting unsupported or oversized custom preparation icons gracefully
- **WHEN** a user selects a custom preparation icon with an unsupported image type or a size that exceeds safe browser storage limits (or triggers a storage quota error)
- **THEN** the application keeps existing saved journal and preparation data intact and displays a clear, actionable error message instead of crashing

#### Scenario: Native filesystem custom preparation icon flow works reliably
- **WHEN** a user picks a custom preparation icon on a native platform that exposes a filesystem path or image bytes
- **THEN** the application saves the icon into app-owned local storage and renders it reliably in editor previews and preparation views
