# NerfArena Vita Edition

A native PlayStation Vita port of **Nerf Arena Blast (1999)** by [João Pedro / CangaçoDev](https://github.com/joaopedr00000), based on SurrealEngine and Flipendo Vita.

The game is already running natively on real PlayStation Vita hardware at **960 × 544**, achieving **near-stable 30 FPS during gameplay**, with occasional dips below 30 FPS observed in recent testing. Experimental benchmarks have approached **50 FPS**, thanks to multicore processing (Dynamic CPU Workload), GPU-assisted rendering and engine-level optimizations, including navigation and resource caching. Benchmark results do not represent sustained gameplay performance.

See the [B44–B52 measurements and B53 validation roadmap](docs/ROADMAP-VITA.md) and the [LAB08 comparison procedure](docs/B44-LAB08.md) in Portuguese. Sustained 60 FPS still needs verification on a Vita.

**B53 experimental build** preserves old logs and render profiles by default. To enable startup cleanup, back up edited profiles and set `cleanup_old_versions=1` in `ux0:data/nerfvita/render-B53.cfg`. The current run writes to `ux0:data/nerfvita/nerf-B53.log`.

[Support development on Ko-fi](https://ko-fi.com/joaopedr00000)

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
