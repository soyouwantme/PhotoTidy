## ADDED Requirements

### Requirement: PyInstaller configuration exists
The project SHALL contain a PyInstaller `.spec` file that defines the macOS app bundle build.

#### Scenario: Spec file is present
- **WHEN** developer runs `pyinstaller PhotoTidy.spec`
- **THEN** the build process completes without errors
- **AND** a `.app` bundle is generated in the `dist/` directory

### Requirement: Static assets are included in the bundle
The built `.app` SHALL include all frontend static assets required by the Flask backend.

#### Scenario: Static files accessible in bundled app
- **WHEN** user launches the PhotoTidy.app
- **THEN** the GUI renders correctly with all CSS, JS, and image assets loaded
- **AND** no 404 errors occur for static resources

### Requirement: App bundle has correct metadata
The generated `.app` SHALL display the correct application name, icon, and version information.

#### Scenario: App info is correct
- **WHEN** user views PhotoTidy.app in Finder
- **THEN** the app name shows as "PhotoTidy"
- **AND** the custom app icon is displayed (if provided)
- **AND** the app version matches the project version

### Requirement: Single executable entry point
The app bundle SHALL launch the PyWebView window directly without requiring a terminal.

#### Scenario: Double-click to launch
- **WHEN** user double-clicks PhotoTidy.app
- **THEN** the desktop application window opens
- **AND** no terminal window appears
