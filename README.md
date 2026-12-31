# NerfArena Vita Edition

A native PlayStation Vita port of **Nerf Arena Blast (1999)** by [João Pedro / CangaçoDev](https://github.com/joaopedr00000), based on SurrealEngine and Flipendo Vita.

The port runs at **960 × 544** on PlayStation Vita. In a B73 hardware test, 55,080 frames averaged **44.16 FPS** including map changes. Performance varied by map: Plaza averaged 29.25 FPS and PM-Amateur averaged 48.48 FPS outside loading windows.

**[B75 experimental source](https://github.com/joaopedr00000/NerfArena-VitaEdition/tree/experimental/b75-cpu)** targets lighting stalls, repeated rendering work and file reads. The 60 FPS target still needs verification on a physical Vita.

[Guia de teste da B75](https://github.com/joaopedr00000/NerfArena-VitaEdition/blob/experimental/b75-cpu/docs/B75-Guia.md) · [Medições e otimizações](https://github.com/joaopedr00000/NerfArena-VitaEdition/blob/experimental/b75-cpu/DESEMPENHO-B75.md)

[Support development on Ko-fi](https://ko-fi.com/joaopedr00000)

## Hosting multiplayer

- [Dedicated game server for PC clients](docs/PC-DEDICATED-SERVER.md) — Windows setup, an experimental Wine option on Linux, maps, game modes and internet access.
- [Private connection service for B77–B79 Vita clients](server/README.md) — Windows or Linux, optional systemd service, UDP peer discovery, host election, map rotation and relay. B79 adds a shared Plaza and automatic discovery of ongoing matches. B78 and later support PC-assisted WarBot tactics and automatic bot replacement. Each Vita still simulates its own game.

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
