# Vita3K integration laboratory

The Linux harness runs a VPK inside an isolated virtual display and a fresh Vita filesystem. It does not use or modify a normal Vita3K user profile. Requires a working x86-64 Vita3K installation, initialized firmware filesystem, original Nerf installation, and Xvfb, xdotool, ImageMagick and Python 3. Run on a machine with a suitable graphics backend.

```sh
python3 lab/vita3k_lab.py --emulator /path/to/Vita3K --firmware-fs /path/to/vita_fs --game /path/to/Nerf --vpk /path/to/nerfvita.vpk --out ./lab-run-001 --backend OpenGL
```

Repeat with Vulkan and another new output directory. The harness waits for the first frame, sends left-stick up, right-stick right and R trigger via emulator keyboard mapping, captures before/after images, checks the guest input trace for press/release and look events, and checks process survival. It returns nonzero unless all three checks pass. The images still require visual inspection, and guest input dispatch does not prove gameplay behavior. Neither the original game nor firmware is checked into this repository. Do not publish the lab's copied filesystem.

B03: Start menu, left stick movement, right stick camera, R fire, L alt-fire, cross jump/confirm, circle duck/back, triangle next weapon, square grab, D-pad left/right weapon cycling, Select scoreboard. Legacy menus are detected via PlayerPawn.bShowMenu. The diagnostic profile retains B02's conservative renderer until actual hardware measurements justify changes.

Output: report.json, emulator.log, before.png, after.png, input.log, nerf.log, frame-trace.log and vita-main.log. In-game input traces record native sceCtrl initialization, raw samples and dispatched key transitions. No test success is claimed until results are collected.
