## ADDED Requirements

### Requirement: GitHub Actions workflow for release
The repository SHALL contain a GitHub Actions workflow that builds the macOS app and creates a GitHub Release.

#### Scenario: Manual workflow trigger
- **WHEN** maintainer triggers the Release workflow via `workflow_dispatch`
- **THEN** the workflow builds the macOS .app bundle
- **AND** creates a new GitHub Release with the .app as an asset

### Requirement: Release assets are versioned
Each GitHub Release SHALL be tagged with a semantic version and include the built .app bundle as a downloadable asset.

#### Scenario: Download from Release page
- **WHEN** user visits the GitHub Release page
- **THEN** they see a versioned release (e.g., v1.0.0)
- **AND** they can download `PhotoTidy-macOS.zip` containing the .app

### Requirement: Release notes are included
Each release SHALL include notes describing the changes in that version.

#### Scenario: Release has description
- **WHEN** user views a release on GitHub
- **THEN** they see a description of what changed in that version
- **AND** the description includes at minimum the version number and date
