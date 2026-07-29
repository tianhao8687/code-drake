# Windows manual QA checklist

The automated smoke test proves that the packaged GUI can initialize and load its resources. It does not replace visible desktop testing.

## Required release checks

- [ ] `build.ps1` finishes and produces `dist\CodeDrake\CodeDrake.exe`.
- [ ] Launching the EXE shows one pet and one tray icon.
- [ ] Launching the EXE a second time does not create a second pet; the first instance is shown.
- [ ] All six stages render with real transparency and no checkerboard pixels.
- [ ] The pet can be dragged and stays inside the visible desktop.
- [ ] Hiding from the pet menu works and restoring from the tray works.
- [ ] Badge visibility and always-on-top settings persist after restart.
- [ ] Auto-scan can be disabled and set to 15, 30, or 60 minutes.
- [ ] A new small project starts as an egg.
- [ ] An existing large project shows a direct-unlock notification.
- [ ] Crossing a threshold plays exactly one growth animation.
- [ ] Deleting/refactoring code lowers the current count but does not regress the pet.
- [ ] Corrupting `state.json` recovers from `state.backup.json` and writes a log.
- [ ] 100%, 125%, and 150% display scaling do not crop or blur the pet unacceptably.
- [ ] Moving the pet to a second monitor and unplugging that monitor returns it to a visible screen.
- [ ] Full-screen apps do not permanently break show/hide or always-on-top behavior.
- [ ] The project directory is unchanged after scanning.
