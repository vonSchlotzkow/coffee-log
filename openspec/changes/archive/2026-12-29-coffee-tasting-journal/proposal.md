# Proposal

## Why

Coffee tasting is shaped by both the coffee and the occasion: the same beans may taste different when brewed at home or prepared at a café. A cross-platform, mobile-first journal can preserve those experiences as they happen and build a useful personal history before asking users to share taste data or rely on recommendations.

## What Changes

- Establish a personal coffee journal as the first product capability.
- Implement the journal as a cross-platform application built with Flet (Python).
- Let a coffee have multiple linked tasting entries, each with its own preparation or café context.
- Let each tasting include flavour descriptors selected from categories, an overall rating, free-text impressions, a photo, and a user-selected place label.
- Keep the journal data useful for a later opt-in community comparison and recommendation experience, without making that experience a prerequisite for the journal.

## Capabilities

### New Capabilities
- `coffee-journal`: Record coffees and distinct home or café tasting occasions, including personal tasting notes.

### Modified Capabilities
- None.

## Impact

- Introduces a cross-platform application built with Flet (Python) and a coffee/tasting data model; target platforms, persistence, and synchronization approaches are not yet selected.
- `FlavourWheel.yaml` is an existing, sparse taxonomy that may inform structured taste notes, but its suitability and completeness need evaluation.
- Location is a user-entered or selected place label in the initial journal, not automatic GPS capture.
- Opt-in community matching and recommendations are a later product layer; their consent and comparison details remain to be designed.
