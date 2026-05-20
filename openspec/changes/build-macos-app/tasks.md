## 1. Environment Setup

- [ ] 1.1 Install PyInstaller to the conda environment: `conda run -n phototidy pip install pyinstaller`
- [ ] 1.2 Verify PyInstaller installation: `conda run -n phototidy pyinstaller --version`

## 2. PyInstaller Configuration

- [ ] 2.1 Create `PhotoTidy.spec` with PyInstaller configuration for macOS app bundle
- [ ] 2.2 Configure `datas` to include `photo_tool/gui/static/` assets in the bundle
- [ ] 2.3 Set app metadata: name "PhotoTidy", bundle identifier, version
- [ ] 2.4 Add app icon configuration (create or reference an icon file)

## 3. Code Adaptation for Bundled Environment

- [ ] 3.1 Update `photo_tool/gui/server.py` static file path to support PyInstaller `_MEIPASS`
- [ ] 3.2 Verify `photo_tool/__main__.py` entry point works correctly in bundled mode
- [ ] 3.3 Test that Flask can serve static files from the bundled location

## 4. Local Build and Test

- [ ] 4.1 Run `conda run -n phototidy pyinstaller PhotoTidy.spec --clean`
- [ ] 4.2 Verify `dist/PhotoTidy.app` is created
- [ ] 4.3 Launch the .app by double-clicking and confirm GUI opens
- [ ] 4.4 Test core features: time fix, rename, verify, blur, similar detection
- [ ] 4.5 Check that no terminal window appears during launch

## 5. GitHub Actions Release Workflow

- [ ] 5.1 Create `.github/workflows/release.yml`
- [ ] 5.2 Configure workflow to: checkout, setup Python, install deps, build .app, zip, create Release
- [ ] 5.3 Use `workflow_dispatch` trigger with version input
- [ ] 5.4 Test workflow manually on GitHub Actions

## 6. Documentation Update

- [ ] 6.1 Update README.md with download/install instructions for the .app
- [ ] 6.2 Add note about macOS Gatekeeper and how to allow unsigned apps
- [ ] 6.3 Document build process for developers who want to build from source
