# Project status

## Verified in the build workspace

- Python syntax compilation passes.
- 34 regression tests pass; the symlink test is skipped only when the host cannot create symlinks.
- All six pet images are non-interlaced 8-bit RGBA PNGs with transparent pixels.
- All 24 animated WebP action assets decode through Qt with transparency and multiple frames.
- Random ambient scheduling, rare high-stage paw gestures, and click interruption are covered by UI tests.
- The project source scanner does not follow symlink directories in tests.
- State backup and corrupt-primary recovery pass in tests.
- Growth notification logic passes initial-unlock, one-time growth, and non-regression tests.
- Past-form selection, locked-stage rejection, persistence, and automatic selection of newly unlocked stages pass.
- The release ZIP is re-extracted and tested before handoff.

## Verification that requires Windows

Windows-native Qt rendering has been exercised for all 18 animations, including transparent corners, click-to-tap, and dragging. The remaining release checks are:

- visible transparent-window rendering
- system tray behavior
- per-monitor DPI and monitor unplug behavior
- PyInstaller Windows EXE creation
- packaged GUI smoke test

Run `build.ps1` on Windows. It does not report success unless tests, asset validation, PyInstaller output, and the packaged EXE smoke test all pass. Then complete `WINDOWS_QA.md` before a public release.
