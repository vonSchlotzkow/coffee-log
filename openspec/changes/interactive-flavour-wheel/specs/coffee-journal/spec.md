# Spec Delta

## ADDED Requirements

### Requirement: Three-level flavour taxonomy with optional deeper refinement
The journal MUST provide a versioned 3-level flavour taxonomy (Level 1 categories, Level 2 descriptors, and optional Level 3 sub-descriptors) so users can select a Level 2 descriptor directly or optionally refine to one or more Level 3 sub-descriptors while remaining backwards-compatible with legacy v1 flavour selections.

#### Scenario: Log a flavour at Level 2 without drilling deeper
- **WHEN** a user selects a Level 2 descriptor such as Fruity > Citrus and saves the tasting entry without picking any Level 3 sub-descriptor
- **THEN** the journal saves and displays the Level 2 flavour selection cleanly

#### Scenario: Refine a flavour to an optional Level 3 sub-descriptor
- **WHEN** a user focuses a Level 2 descriptor such as Fruity > Citrus and selects one or more Level 3 sub-descriptors such as Bergamot or Lemon
- **THEN** the journal saves the Level 3 flavour selections linked to their Level 1 and Level 2 hierarchy

#### Scenario: Preserve legacy v1 flavour selections
- **WHEN** a user opens a tasting entry saved under the v1 two-level taxonomy
- **THEN** all existing flavour selections remain readable, editable, and properly mapped to their Level 1 categories and Level 2 descriptors

### Requirement: Per-flavour perceived intensity
Each flavour selected on a tasting entry MUST carry a perceived intensity level of Subtle, Medium, or Strong, defaulting to Medium on initial selection and for migrated legacy flavour notes.

#### Scenario: Default intensity on single-tap selection
- **WHEN** a user selects a flavour descriptor for the first time on a tasting entry
- **THEN** the journal assigns Medium intensity automatically without requiring an extra step

#### Scenario: Adjust flavour intensity to Subtle or Strong
- **WHEN** a user changes a selected flavour's intensity to Subtle or Strong and saves the tasting entry
- **THEN** the journal persists and displays that intensity alongside the flavour note

#### Scenario: Migrated legacy flavour notes default to Medium
- **WHEN** an existing journal containing tasting flavour notes without recorded intensities is opened after upgrading
- **THEN** each existing flavour note defaults to Medium intensity with no data loss

### Requirement: Reusable custom flavour descriptors
The journal MUST let users add custom flavour descriptors associated with a Level 1 category or Level 2 descriptor and offer previously saved custom descriptors for reuse in future tasting entries.

#### Scenario: Add a custom flavour descriptor
- **WHEN** a user enters a custom flavour descriptor such as Cardamom under Spices (or under a Level 2 descriptor) and saves the tasting entry
- **THEN** the journal saves the custom flavour with its parent category, label, and intensity

#### Scenario: Reuse a previously entered custom flavour descriptor
- **WHEN** a user searches or adds flavours on a later tasting entry after saving a custom descriptor
- **THEN** the previously saved custom descriptor appears in search results and can be selected without retyping

### Requirement: Interactive radial flavour wheel picker and instant search
The tasting editor MUST provide an interactive, category-colored radial flavour wheel (displaying Level 1 and Level 2 rings shaded by intensity) paired with a contextual Level 3 refinement strip and instant search across all three taxonomy levels and saved custom descriptors.

#### Scenario: Select and refine flavours from the radial wheel
- **WHEN** a user taps a Level 1 category wedge and then a Level 2 descriptor wedge on the radial flavour wheel
- **THEN** the wheel selects the Level 2 descriptor at Medium intensity, shades the wedge according to intensity, and reveals its optional Level 3 sub-descriptors and intensity selector underneath

#### Scenario: Search across all three levels and custom descriptors
- **WHEN** a user types a query such as "berg" into the flavour search input
- **THEN** matching Level 1, Level 2, Level 3, and saved custom descriptors appear immediately and can be added to the tasting entry in one tap

### Requirement: Visual flavour wheel summary on tasting details
When a tasting entry includes one or more flavour selections, the tasting detail view MUST render a compact read-only radial flavour wheel colored by category and shaded by intensity alongside category-colored flavour badges indicating each note's intensity.

#### Scenario: Display flavour wheel fingerprint on tasting detail
- **WHEN** a user opens a tasting entry that has selected flavours with varying intensities
- **THEN** the tasting detail view displays a read-only radial flavour wheel highlighting the selected categories and descriptors shaded by intensity along with their labeled badges

#### Scenario: Omit flavour wheel when no flavours are recorded
- **WHEN** a user opens a tasting entry with no flavour notes selected
- **THEN** the tasting detail view omits the flavour wheel section cleanly
