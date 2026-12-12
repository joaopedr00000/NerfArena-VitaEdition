# NerfArena Vita Edition

An experimental **native PlayStation Vita port of Nerf Arena Blast (1999)**, developed by [João Pedro / CangaçoDev](https://github.com/joaopedr00000), built on SurrealEngine and the Flipendo Vita platform work.

[![Support on Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20development-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/joaopedr00000)
[![GitHub Actions](https://img.shields.io/github/actions/workflow/status/joaopedr00000/NerfArena-VitaEdition/vita.yml?branch=main&label=Vita%20build)](https://github.com/joaopedr00000/NerfArena-VitaEdition/actions)
[![Status](https://img.shields.io/badge/status-experimental-orange)](#current-status)

## Support the project

If you enjoy this work and would like to help, you can support development on **[Ko-fi](https://ko-fi.com/joaopedr00000)**. Voluntary contributions help fund my studies, research, hosting and the time spent developing and testing PS Vita homebrew. Even a small contribution is appreciated. Donations are entirely optional and do not unlock features or builds.

## Current status

The port has progressed from its initial boot experiments to playable offline matches on real Vita hardware. The latest game build is **B28 (00.28)**; the separate performance research branch contains **LAB04 (01.03)**. Both have passed the VitaSDK compilation and VPK packaging checks. B28-derived gameplay and LAB03 have been exercised on real hardware; LAB04 still requires an on-device validation run.

This is an ongoing experimental project, **not a stable public release**. The target is a consistent 30 FPS at native resolution, with further improvements toward 60 FPS where practical, without deliberately reducing bot intelligence or removing original visual features. A 60 FPS cap is not a guarantee of 60 FPS gameplay.

## Features and engineering work

- Native ARMv7 execution through VitaSDK, SurrealEngine and the vitaGL renderer; no PC streaming or emulator required.
- Native 960 × 544 framebuffer, Vita controller and touch/menu support, original UnrealScript gameplay and offline bots.
- Shared multicore job scheduling (Dynamic CPU Workload), with engine/worker affinity and optional detection of the fourth CPU core through CapUnlocker. A compatible plugin is optional; fallback paths remain available.
- Extended-memory configuration with a 256 MiB newlib heap limit; bounded package, texture and geometry caches, asynchronous read-ahead and asset prewarming.
- GPU-assisted interpolation, transformation and lighting for eligible classic meshes using Cg shaders, with original CPU fallback paths; guarded programmable VBO caching, surface buffers, batching and lightmap atlases.
- Exact static navigation geometry caches, reusable scratch storage and a shared directed inventory-path solver, reducing repeated work performed by bots.
- ARM NEON light accumulation, worker jobs for eligible lighting calculations, exact per-light caching and separable shadow filtering.
- Font, text-measurement and HUD resource caches, original PDA/menu adaptation and detailed frame, memory, navigation and rendering diagnostics.
- Version-specific logs, build identification, recovery markers for experimental rendering paths and reproducible CI builds.

## Recent development milestones

| Build | Main improvements |
| --- | --- |
| B19–B21 | Multicore scheduling and instrumentation; CPU affinity, frame-time and I/O attribution, bounded HUD caches, recovery safeguards. |
| B22 | GPU-assisted classic mesh rendering and shader prewarming. |
| B23 | Extended-memory request and 256 MiB heap configuration. |
| B24 | Adaptive resource budgets, package retention and asset prefetching. |
| B25–B26 | Scoped static collision/navigation caches, exact BSP bevel reuse, NEON lighting, bot-class prewarming and experimental VBOs. |
| B27 | Shared inventory path search, bounded exact-key route cache, original/verification modes, HUD asset learning and independent VBO recovery. |
| B28 | Exact illumination cache, optional persistence for eligible static light results, separable shadow blur validated against the reference implementation, disconnected-route shortcut and larger bounded HUD/vertex caches. |

Full GPU lightmap generation, further draw-call reduction, deeper UnrealScript optimizations and long-session resource cleanup remain research tasks, not completed features.

## Real-hardware performance research

These are observations from development tests, not guaranteed performance specifications. Different camera paths, bot activity, cache state and session lengths affect the results.

| Test | Observed average FPS | Conditions |
| --- | ---: | --- |
| B26 | 24.83 | Recorded gameplay sample |
| B27 | 28.89 | Recorded gameplay sample with four bots |
| LAB02 baseline | 53.77 | Stationary-player benchmark |
| LAB03 baseline, first phase | 36.08 | Four bots; player moving in about 91% of frames |
| LAB03, lighting cache disabled | 49.51 | One motion-valid phase; not a reproducible recommendation |

LAB03 completed all 28 phases. Six phases failed the motion-validity threshold. Average FPS across the first and second sets of phases was 34.09 and 23.56 respectively. These are not controlled proof of an optimization gain: the logs indicate a substantial increase in HUD text workload and retained heap over repeated map reloads. The project is investigating those effects before selecting final settings. Low GL queue wait is not a direct GPU utilization measurement.

## Performance laboratories

The [performance-lab branch](https://github.com/joaopedr00000/NerfArena-VitaEdition/tree/performance-lab) contains a separate diagnostic application, **NERFLAB01**. It does not replace the normal game (**NERF00001**) or share its save directory.

| Lab | Purpose |
| --- | --- |
| LAB01 / LAB02 | 14 optimization profiles, two counterbalanced rounds, 28 phases. LAB02 improves startup checks and private asset staging. |
| LAB03 | Same profile comparison with automated player movement, camera steering, obstacle recovery, firing/jump/respawn attempts and motion-quality telemetry. |
| LAB04 | Seven repeated map-reload controls, fresh-process reference phases, sampled UnrealScript and HUD-source profiling, and a 35-minute endurance phase. Memory, clock frequencies and battery temperature are sampled. |

LAB04 is designed for about 85 minutes of measurement, plus warmup and loading. Its process-relaunch path is experimental: if automatic relaunch is unavailable, reopen the lab from LiveArea to resume from the saved completed phase. Do not mix results from different lab versions.

## Installation and testing

1. Use a homebrew-enabled PS Vita and a successful experimental VPK artifact from the corresponding GitHub Actions run.
2. Install the VPK with VitaShell.
3. Supply your own original PC game files (version 300). For the normal port, copy the complete game directory to `ux0:data/nerfvita/game/`.
4. For the performance lab, use `ux0:data/nerflab/game/`. LAB02 and later attempt to stage missing assets from the normal installation, but a manual copy is recommended if startup stalls. Keep the original installation intact.
5. The directory must contain the original `System/`, `Maps/`, `Textures/` and `Sounds/` folders, plus the remaining game assets. Do not introduce an extra nested `game/` directory.

Examples:

```text
ux0:data/nerfvita/game/System/Nerf.exe
ux0:data/nerfvita/game/Maps/PM-Amateur.nrf
ux0:data/nerflab/game/System/Engine.u
ux0:data/nerflab/game/Maps/PM-Amateur.nrf
```

Commercial game packages are not included. A legitimate copy of the original game is required.

### Experimental build artifacts

- [B28 game build — successful CI run](https://github.com/joaopedr00000/NerfArena-VitaEdition/actions/runs/48879674959)
- [LAB04 — successful CI run](https://github.com/joaopedr00000/NerfArena-VitaEdition/actions/runs/48943358162)

GitHub Actions artifacts may require sign-in and expire. These are experimental test builds, not public stable releases.

### Reporting issues and benchmark results

Please include the build number, hardware model, relevant plugins/clock settings, map, reproduction steps and logs. For the normal B28 build, collect `ux0:data/nerfvita/nerf-B28.log`. For LAB04, collect **both**:

- `ux0:data/nerflab/nerf-lab04.log`
- `ux0:data/nerflab/lab04-results.csv`

For LAB03 use `nerf-lab03.log` and `lab03-results.csv`. If the game crashes, attach the relevant crash dump when available. Reports and real-hardware testing are especially valuable.

## Building from source

The integration is maintained in this repository's `tools/prepare.sh` and `tools/adapt.py`. The script checks out pinned upstream revisions and applies the port-specific changes without submitting them upstream.

- Flipendo: `3c73840f2ef80a65c541e94c69f7b86c1b652447`
- SurrealEngine: `e679ce6f9f914eef3209b484971aa56bceb4d54b`
- Flipendo Vita: `413f1faa4cdf45f2e8481398abcd1f7e2455f619`
- vitaGL: `ee075319f1a3220db2fd12f67ff69591e7db2ccc`

The [Vita build workflow](.github/workflows/vita.yml) documents the complete toolchain, dependency installation, host tests, CMake options and VPK validation. It uses VitaSDK, a Release build and an extended-memory SFO configuration; package validation includes archive integrity, Title ID, version, LiveArea assets and configuration. A SHA-256 checksum is generated alongside each VPK. Successful compilation does not replace real-hardware testing.

## Known limitations and roadmap

- Frame pacing is not yet consistently within the 33.33 ms budget for 30 FPS.
- HUD and rendering cost can increase during long sessions or repeated map reloads; profiling and resource-lifetime investigation are ongoing.
- Further draw batching, visibility culling, reuse of geometry and full GPU lightmap generation are planned.
- CPU/worker scheduling and optional fourth-core usage require further validation.
- Multiplayer networking is not implemented in this port. Offline matches are the current focus.
- Original gameplay and graphics compatibility are prioritized over artificially high benchmark numbers.

## Credits and acknowledgements

This port would not be possible without the work of the original developers and the open-source PS Vita community.

- **João Pedro / CangaçoDev** — Vita integration, performance research, diagnostics, optimization and hardware testing of this project.
- **[dpjudas and SurrealEngine contributors](https://github.com/dpjudas/SurrealEngine)** — the open-source Unreal Engine 1 reimplementation underlying the port (zlib).
- **[kroplabeskidu and Flipendo contributors](https://github.com/kroplabeskidu/flipendo)** — engine integration and upstream development (GPLv3).
- **[31zzard and Flipendo Vita contributors](https://github.com/31zzard/flipendo-vita)** — native Vita platform work and optimizations that made this adaptation possible (GPLv3).
- **[Rinnegatamante and vitaGL contributors](https://github.com/Rinnegatamante/vitaGL)** — graphics compatibility layer and GPU support.
- **[VitaSDK contributors](https://github.com/vitasdk)** and the developers of the project's supporting libraries — the homebrew toolchain and runtime ecosystem.
- The CapUnlocker developers and the wider PS Vita homebrew community — additional hardware access and technical research.
- The original Nerf Arena Blast developers, artists and rights holders — the original game.

Special thanks to everyone who tests experimental builds, shares crash reports and performance logs, offers feedback, or supports my projects. Your contributions help make the port better. Thank you also to the open-source developers who make projects like this possible.

## Licensing

The combined port is intended for distribution under GPLv3, preserving applicable upstream notices and corresponding source obligations. SurrealEngine and other dependencies retain their respective licenses. This is an independent, unofficial fan project, not affiliated with the original publisher or rights holders. Nerf, Nerf Arena Blast and the original game assets belong to their respective owners. No commercial game data is distributed.

---

## Resumo em português (Brasil)

Port nativo experimental de Nerf Arena Blast para PS Vita, desenvolvido por João Pedro / CangaçoDev com base no SurrealEngine e no trabalho do Flipendo Vita. A B28 implementa melhorias de navegação dos bots, caches, iluminação, sombras, renderização pela GPU, uso multicore e memória estendida. Já existem partidas offline jogáveis em hardware real, mas a estabilidade de 30 FPS ainda é uma meta, não uma garantia.

O laboratório separado LAB04 investiga a perda de desempenho ao longo das partidas, o custo do HUD e do UnrealScript e o gerenciamento de memória. Os arquivos originais do jogo de PC (v300) são necessários e não estão incluídos.

Se quiser contribuir voluntariamente com meus estudos, pesquisas, hospedagem e tempo de desenvolvimento, acesse **[meu Ko-fi](https://ko-fi.com/joaopedr00000)**. Muito obrigado a todos os desenvolvedores, testadores e apoiadores!
