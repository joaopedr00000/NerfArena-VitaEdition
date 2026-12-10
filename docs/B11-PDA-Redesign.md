# B11 — Vita PDA redesign (approved concept)

Status: approved visual direction; implementation pending B10 hardware validation. This is a design specification, not a shipped feature. Do not change B10 source, configuration or build workflow as part of this documentation commit.

## Visual reference

Use the **second concept approved by the maintainer**: the dark cobalt/navy PDA with brushed steel/gunmetal shell, yellow selection highlights, red Nerf accents, chamfered panels, left navigation, options in the center, help panel on the right, and console button hints along the bottom. Do not use the rejected orange-shell concept. The approved rendered reference remains in the design conversation; it is not included as a binary asset here. It is a layout and style reference, not a texture to stretch over the screen or a verified reproduction of the 1999 game's assets.

Use original game logo, sound and PDA assets from the user's installed game when available. Create lightweight original 2D UI elements as needed; do not package commercial resources in the VPK or copy PS Vita system art. Do not render an extra 3D arena or a live blur behind the menu; use a frozen scene or static low-cost background. Retain the late-1990s sci-fi shooter character rather than the appearance of a generic mobile app.

## 960 x 544 design coordinates

Coordinates below are implementation approximations of the approved image, not pixel-extracted asset coordinates. Maintain panel proportions and legibility on the physical device.

| Element | x | y | w | h |
| --- | ---: | ---: | ---: | ---: |
| Title/logo | 48 | 6 | 322 | 94 |
| Outer PDA shell | 40 | 92 | 880 | 401 |
| Left navigation | 88 | 144 | 192 | 285 |
| Content heading | 300 | 139 | 565 | 38 |
| Options rows | 300 | 186 | 394 | 224 |
| Contextual help | 704 | 176 | 161 | 250 |
| Footer command strip | 0 | 502 | 960 | 42 |

Palette targets (approximate): navy #09163F, cobalt #133D99, gunmetal #384351, steel #929BA6, highlight #FFE000, red #D71920, text #E8EDF5. White/yellow legible lettering and bold italic headings. Use compact angled edges, restrained bevels, rivets and texture accents baked into small atlases. No excessive glow, animation, translucent layers or per-frame procedural effects. Battery/time in concept are optional; implement only using actual system values.

## Navigation and behavior

| Page | Content |
| --- | --- |
| Play | Resume when a game is running, original single-player progression, arena selection and start game |
| Multiplayer | Preserve original host/join/search pages and data; show experimental/unavailable status when the corresponding network functionality is not implemented |
| Profile | Existing player name, character, appearance and profile choices |
| Weapons | Original weapons page and relevant preferences |
| Stats | Existing scores and player statistics |
| Options | Brightness, music volume, sound effects volume, aim sensitivity, invert aim Y, button layout, touch cursor |
| Extras | Existing applicable extras/credits only; do not invent unavailable content |

Remove PC-only controls: resolution, video driver/renderer, texture/skin detail, graphical presets, fullscreen/windowed mode, advanced desktop settings, keyboard remapping and Windows joystick toggles. Keep internal tuning in versioned render profile. Resolution 960 x 544, 60 FPS target, no MSAA or FXAA. Preserve original bot counts, gameplay and the micro aim assist. Graphics settings are not exposed to players.

Focus navigation is primary: D-pad or left analog moves between rows; left/right adjust sliders or toggles; X activates; O returns to parent; START closes/resumes; touch remains optional. No mandatory virtual mouse. Avoid double input from native and SDL events, implement repeat delay and clear held state on menu transitions. Use actual platform button glyphs or original drawn equivalents. Keep a visible focus highlight, contextual help and footer instructions on all pages.

All controls must be wired to actual engine settings; especially native right-stick gain, inversion, layout and touch behavior. Persist user preferences separately from the internal graphics profile. Preserve existing game saves and profiles. Do not show nonfunctional controls as working. Do not enable network code in B11 merely to expose multiplayer menus.

## Implementation plan

1. Inspect actual Nerf PDA widget tree and event flow at runtime; identify the script state and active page. The B08 runtime hide/reposition adapter alone did not deliver the intended visual redesign.
2. Implement a dedicated Vita menu presentation layer with texture atlas and fixed-size layout, forwarding original game actions to existing UWindow/UnrealScript functions. Preserve game scripts/resources and leave fallback original menu accessible to developers.
3. Connect controller focus, touch and page transitions; implement the Options preferences through native input and existing audio/brightness settings. Verify every visible control.
4. Map Play, Multiplayer, Profile, Weapons, Stats and Extras to the real original functions. Preserve multiplayer UI even when network transport is unavailable.
5. Integrate the B10 stable performance baseline only after its results are known. Render static UI with batched quads, cache text and layout, avoid allocations and file I/O per frame, pause unnecessary game rendering where safe. Keep version-specific logs and automatic cleanup.
6. Compare screenshots at native resolution against the approved concept and original menus. Verify on Vita3K where available, then on physical Vita. No public release or claim of functionality until evidence supports it.

## Acceptance criteria

- Actual screenshot is recognizably the approved blue/steel/yellow/red PDA; no orange shell and no generic PC window.
- All seven navigation destinations remain present, with no desktop graphics settings.
- Native focus works without touching the screen; X/O/START and touch perform their advertised actions without duplicate events.
- Options persist after restart and apply to actual game settings.
- All original progression, save/profile and multiplayer entry points are preserved; unavailable network actions are identified honestly.
- Menu is readable at 960 x 544 and does not materially regress gameplay frame times, memory or stability; target 60 Hz menu updates, not a guarantee of 60 FPS gameplay.
- Test repeated open/close, map transitions, new/resumed games, settings save, and multiplayer page without claiming network functionality.
- B11 package and diagnostics carry B11 version markers, and CI succeeds before a VPK is offered.
- Capture real screenshots and performance logs, including engine/render times and heap, to support comparison with B10.

The approved concept is a design target. No B11 source or VPK has been produced by this specification.
