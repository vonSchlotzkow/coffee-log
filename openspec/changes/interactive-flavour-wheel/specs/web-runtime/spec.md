# Spec Delta

## ADDED Requirements

### Requirement: Browser persistence for three-level flavours, intensity, and custom descriptors
When running in a static browser/WASM environment, CoffeeLog SHALL persist extended tasting flavour selections (including optional Level 3 sub-descriptors, intensity levels, and custom flavour descriptors) across browser page reloads and upgrade prior browser snapshots cleanly with default Medium intensity.

#### Scenario: Extended flavour selections survive browser reload
- **WHEN** a user logs a tasting in the static web app with Level 2 flavours, Level 3 sub-descriptors, custom flavour descriptors, and varied intensities (Subtle, Medium, Strong) and reloads the browser page
- **THEN** the reloaded application restores the exact saved flavour hierarchy, custom descriptors, and intensity values and renders them on the flavour wheel

#### Scenario: Prior browser snapshot flavour entries upgrade cleanly
- **WHEN** a user opens the upgraded static web app with a previously saved browser snapshot whose tasting flavours do not include sub-descriptor, intensity, or custom fields
- **THEN** the application upgrades those flavour entries with Medium intensity and preserves all existing tastings and flavour labels without startup errors
