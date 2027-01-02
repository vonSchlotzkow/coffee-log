# Spec Delta

## ADDED Requirements

### Requirement: Reusable preparation profiles with icons
The journal MUST let users create, edit, browse, and reuse preparation profiles with a required name, a required brew method (preset or custom), optional equipment, grinder, and notes, and an icon chosen from a curated set (defaulting by brew method) or an optional custom image.

#### Scenario: Create and reuse a preparation profile across tastings
- **WHEN** a user creates a preparation profile with a name, brew method, equipment, grinder, and icon, links it to a tasting entry, and later selects it for another tasting
- **THEN** both tasting entries reference the shared preparation profile without requiring the user to retype its equipment or setup details

#### Scenario: Inline preparation creation during tasting entry
- **WHEN** a user is creating or editing a tasting entry and adds a new preparation profile inline
- **THEN** the journal saves the preparation profile to the setups library, selects it for the tasting entry, and applies its brew method

#### Scenario: Browse saved preparations from the Setups shortcut
- **WHEN** a user opens the Setups section from the home screen and selects a preparation profile
- **THEN** the journal displays the preparation's icon, brew method, equipment, grinder, and notes alongside the tasting entries linked to that preparation

#### Scenario: Customize a preparation icon
- **WHEN** a user selects a built-in icon or uploads a custom icon image for a preparation profile
- **THEN** the journal displays that icon in the Setups list, preparation detail view, and linked tasting views

### Requirement: Direct brew method selection alongside optional preparation profiles
Each tasting entry MUST allow linking an optional preparation profile (which automatically supplies its brew method) or selecting a brew method directly from presets, previously saved custom methods, or a new custom value without requiring a saved preparation profile.

#### Scenario: Log a café tasting without a saved preparation profile
- **WHEN** a user logs a tasting with no preparation profile selected and picks a brew method directly
- **THEN** the journal saves the tasting entry with the selected brew method and no linked preparation profile

#### Scenario: Log a home tasting with a saved preparation profile
- **WHEN** a user selects a saved preparation profile whose brew method is Espresso
- **THEN** the tasting entry links that preparation profile and adopts Espresso as its brew method automatically

#### Scenario: Reuse a previously entered custom brew method
- **WHEN** a user saves a tasting or preparation with a custom brew method and later logs another tasting
- **THEN** the journal offers that custom brew method for selection without requiring it to be retyped

### Requirement: Structured serving style and optional modifiers on tasting entries
Each tasting entry MUST let users record how the coffee was served independently of its brewing method using a structured serving style (presets prioritizing styles relevant to the active brew method, plus reusable custom values) and optional temperature (Hot or Iced) and milk (preset or reusable custom) modifiers.

#### Scenario: Brew espresso and serve in different styles
- **WHEN** a user logs two tastings of the same coffee brewed as Espresso, one served as Espresso and the other served as Cappuccino or Latte macchiato
- **THEN** each tasting preserves both its brewing method and its distinct serving style

#### Scenario: Prioritize relevant serving styles without restricting selection
- **WHEN** a user selects Espresso as the active brew method in the tasting editor
- **THEN** espresso-based serving styles are surfaced first while still allowing the user to pick any other preset or enter a custom serving style

#### Scenario: Record optional temperature and milk modifiers
- **WHEN** a user logs a tasting with serving style Latte, temperature Iced, and milk Oat
- **THEN** the journal saves and displays the serving style along with the temperature and milk modifiers, and saves cleanly when either modifier is omitted

#### Scenario: Reuse custom serving styles and milk options
- **WHEN** a user saves a tasting with a custom serving style or custom milk option and later logs another tasting
- **THEN** those previously saved custom values are offered for quick selection without retyping

### Requirement: Safe unlinking when deleting a preparation profile
Deleting a preparation profile MUST remove only that profile (and any custom uploaded icon image) and unlink it from referencing tasting entries while preserving every tasting entry and its recorded brew method.

#### Scenario: Delete a preparation profile referenced by tastings
- **WHEN** a user deletes a preparation profile that is linked to one or more tasting entries
- **THEN** the preparation profile and any custom icon image are deleted, the referencing tasting entries remain intact with no preparation linked, and each tasting keeps its recorded brew method
