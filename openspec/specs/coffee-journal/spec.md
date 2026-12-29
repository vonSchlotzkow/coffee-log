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
