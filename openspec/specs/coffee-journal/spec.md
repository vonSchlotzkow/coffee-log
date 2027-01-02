# coffee-journal Specification

## Purpose

Gives users a personal record of coffees and the distinct occasions on which they taste or prepare them, preserving impressions and context for later reflection.

## Requirements

### Requirement: A coffee can have multiple tasting entries
The journal MUST let users record distinct tasting occasions and associate each with a coffee, so repeated experiences remain individually reviewable.

#### Scenario: Log the same coffee on separate occasions
- **WHEN** a user records the same coffee after preparing it at home and tasting it at a café
- **THEN** the journal shows two distinct tasting entries associated with that coffee

### Requirement: Tasting entries preserve their own preparation context
The journal MUST let users record preparation context separately for each tasting entry.

#### Scenario: Compare different preparations
- **WHEN** a user records the same coffee with different preparation contexts
- **THEN** each tasting entry retains its own context without replacing the other entry's context

### Requirement: Personal notes capture tasting impressions
For each tasting entry, the journal MUST support a categorized flavour description, an overall rating, free-text impressions, and a photo.

#### Scenario: Add a complete personal note
- **WHEN** a user adds categorized flavour descriptors, a rating, free-text impressions, and a photo to a tasting entry
- **THEN** the journal saves those notes with that entry

#### Scenario: Record an impression without a photo
- **WHEN** a user saves a tasting entry with flavour descriptors, a rating, and free-text impressions but no photo
- **THEN** the journal saves the note without requiring a photo

### Requirement: Tasting entries use a user-selected place label
The journal MUST let users associate a place label they enter or select with a tasting entry and MUST NOT require device GPS location.

#### Scenario: Record a café or home location
- **WHEN** a user enters or selects a place label for a tasting entry
- **THEN** the journal saves that label with the entry without requesting device location permission

### Requirement: Reusable roasters with structured metadata
The journal MUST let users create, edit, browse, and reuse roaster records with a required name and optional location, logo image, website, and notes, and associate zero or one roaster with each coffee.

#### Scenario: Create and reuse a roaster across coffees
- **WHEN** a user creates a roaster with a name, location, and logo, links it to a coffee, and later selects that roaster for another coffee
- **THEN** both coffees reference the shared roaster record without requiring the user to retype its details

#### Scenario: Inline roaster creation during coffee entry
- **WHEN** a user is creating or editing a coffee and adds a new roaster inline
- **THEN** the journal saves the new roaster to the roaster library and immediately selects it for that coffee

#### Scenario: Browse roasters and view linked coffees
- **WHEN** a user opens the Roasters section and selects a roaster
- **THEN** the journal displays the roaster's details (including logo, location, website, and notes when present) alongside all coffees linked to that roaster

#### Scenario: Edit shared roaster details
- **WHEN** a user updates a roaster's name, location, logo, website, or notes
- **THEN** the updated details are reflected wherever coffees linked to that roaster are displayed

### Requirement: Reusable origins with multi-origin blend support
The journal MUST let users create, edit, browse, and reuse origin records with a required country and optional region, producer or farm, altitude, and notes, and associate zero, one, or multiple origins with each coffee.

#### Scenario: Log a coffee with an unknown origin
- **WHEN** a user saves a coffee without selecting any origin
- **THEN** the journal saves the coffee with no linked origins and without error

#### Scenario: Log a single-origin coffee and reuse the origin
- **WHEN** a user creates an origin record, links it to a coffee, and later selects that origin for another coffee
- **THEN** both coffees reference the same reusable origin record without retyping its details

#### Scenario: Log a multi-origin blend
- **WHEN** a user associates two or more origin records with a single coffee
- **THEN** the journal saves and displays all selected origins for that coffee

#### Scenario: Inline origin creation during coffee entry
- **WHEN** a user is creating or editing a coffee and adds a new origin inline
- **THEN** the journal saves the new origin to the origin library and adds it to the coffee's selected origins

#### Scenario: Browse origins and view linked coffees
- **WHEN** a user opens the Origins section and selects an origin
- **THEN** the journal displays the origin's structured details alongside all coffees that reference it

### Requirement: Structured fermentation and processing methods on coffees
The journal MUST let users record a coffee's processing or fermentation method independently of its origins by selecting a preset method (Washed, Natural, Honey, Anaerobic, Wet-hulled, Carbonic maceration, Decaf), picking a previously saved custom method, or entering a new custom method.

#### Scenario: Select a preset processing method
- **WHEN** a user chooses a preset processing method such as Anaerobic for a coffee
- **THEN** the journal saves that processing method on the coffee without altering any linked origin records

#### Scenario: Reuse a previously entered custom processing method
- **WHEN** a user saves a coffee with a custom processing method and later creates or edits another coffee
- **THEN** the journal offers that custom processing method for selection without requiring it to be retyped

### Requirement: Safe unlinking when deleting a roaster or origin
Deleting a roaster or origin MUST remove only that record (and its logo if deleting a roaster) and unlink it from referencing coffees, without deleting any coffees or tasting entries.

#### Scenario: Delete a roaster referenced by coffees
- **WHEN** a user deletes a roaster that is linked to one or more coffees
- **THEN** the roaster and its stored logo are deleted, the referencing coffees and their tasting entries remain intact, and those coffees have no roaster linked

#### Scenario: Delete an origin referenced by a blend coffee
- **WHEN** a user deletes an origin that is one of multiple origins linked to a coffee
- **THEN** the origin is removed from the coffee's linked origins while the coffee, its remaining linked origins, and all tasting entries remain intact

### Requirement: Automatic migration of legacy plain-text coffee metadata
When opening an existing journal that stores legacy plain-text roaster or origin values on coffees, the journal MUST automatically migrate non-empty values into case-insensitively deduplicated structured roaster and origin records linked to those coffees while preserving all existing records.

#### Scenario: Upgrade coffees with legacy roaster and origin strings
- **WHEN** a user opens an existing journal containing two coffees with matching legacy roaster text and distinct legacy origin texts
- **THEN** the journal creates one shared roaster record linked to both coffees, creates origin records linked to their respective coffees, and preserves all coffees, tastings, flavours, and photos
