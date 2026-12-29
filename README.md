# NerfArena Vita Edition

A native PlayStation Vita port of **Nerf Arena Blast (1999)** by [João Pedro / CangaçoDev](https://github.com/joaopedr00000), based on SurrealEngine and Flipendo Vita.

The game runs natively on real PlayStation Vita hardware at **960 × 544**, targeting a 60 FPS cap. Actual performance varies with maps, bots and hardware clocks. This is an experimental development build, not a public beta release. Offline gameplay is the current focus; the original PC server browser is experimental and joining an online game is not implemented.

## B75 — experimental

The B73 hardware log covered 55,080 frames and averaged **44.16 FPS** including map changes. B75 targets the largest stalls in Plaza and Sequoia by reusing steady lighting and reducing repeated mesh, visibility and file operations. Sustained 60 FPS still needs verification on a physical Vita.

**Teste no Vita:** [roteiro da B75](docs/B75-Guia.md) · [medições da B73 e mudanças na B75](DESEMPENHO-B75.md). Confira as miras por arma, os portais, a direção livre nas rampas e o elevador de PM-Amateur.

## Installation / Instalação

### English

1. Use a homebrew-enabled PS Vita with VitaShell and a working vitaGL-compatible shader compiler (`libshacccg.suprx`, obtained from your own console through a legitimate installation method). No Sony system files are included.
2. Install the experimental `NerfArena-Vita.vpk` with VitaShell (title ID `NERF00001`).
3. Install your legally owned PC copy of Nerf Arena Blast on a computer. Use the complete installed game, not just its EXE, an ISO or a shortcut. The tested B63 log identifies PC game version 300; compatibility with every other version is not established.
4. Create `ux0:data/nerfvita/game/` and copy the original PC installation folders into it, keeping their filenames and subdirectories:

```text
ux0:data/nerfvita/
  game/
    System/
      Nerf.exe
      *.u
      *.ini
      *.int (when present)
      ... all other original System files
    Maps/       (original .nrf maps)
    Textures/   (original texture packages)
    Sounds/     (original sound packages)
    Music/      (original music packages)
    ...         (other original folders, if present)
```

Copy any other folders from your installation as well, including Save if supplied. Do not create empty replacement packages or rename the original assets. The PC executable is used for game identification; the Vita runs its native engine, not the Windows EXE. The VPK bundles the engine resource archive `SurrealEngine.pk3` and default render profile; these are installed by the app. Do not download unrelated copies of these files.

5. Launch the game from LiveArea. If it fails, verify the folder structure, original packages and shader compiler. Send the latest log, not the game files.

### Português (Brasil)

1. Tenha um PS Vita preparado para homebrew, VitaShell e o compilador de shaders `libshacccg.suprx` instalado legitimamente a partir do seu console.
2. Instale `NerfArena-Vita.vpk` pelo VitaShell.
3. Instale no PC sua cópia original de Nerf Arena Blast. Copie as pastas completas `System`, `Maps`, `Textures`, `Sounds`, `Music` e quaisquer outras da instalação para `ux0:data/nerfvita/game/`, conforme a estrutura acima. Não coloque outra pasta de jogo entre `game` e `System`.
4. Confirme que existe `ux0:data/nerfvita/game/System/Nerf.exe` (ou `nerf.exe`) e que os pacotes originais estão presentes. O executável de Windows identifica o jogo; não é executado diretamente no Vita.
5. Abra o jogo pela LiveArea. O VPK contém os recursos da engine e cria o perfil de renderização automaticamente. Não inclui os dados comerciais do jogo.

### Diagnostics / Diagnósticos (B75)

- Single log / log único: `ux0:data/nerfvita/nerf.log`. Copy it before restarting the game. **Cada abertura reinicia o log. Copie antes de reabrir.**
- `render-B75.cfg`: `cleanup_old_logs=1` removes recognized older-build logs at startup. Back up logs before upgrading. **Salve os logs antigos antes da primeira abertura.** Saves and configuration profiles are preserved.
- `tick_sample_every=600` reduces detailed CPU sampling; set `120` for closer profiling. Legacy renderer summaries use 600 frames; core frame-budget and render-cost summaries retain 120-frame windows.
- `offline_bots=-1` restores original bot selection; `0`–`16` requests a count on supported offline maps. Actual count may be limited by the game scripts.
- Online PC play is not implemented yet. No P2P service or new menu has been added.

## Build B75 from source

Use a fresh Linux checkout with Git, Bash, GNU patch, a C++20 compiler, Python 3.12 with Pillow 11.3.0, and Docker. The preparation script resets the engine and Vita checkouts under `work/flipendo/`; keep local changes elsewhere.

```bash
GITHUB_SHA="$(git rev-parse HEAD)" bash tools/prepare.sh
bash tools/test_host.sh
bash tools/release75.sh
```

The package and SHA-256 file are written to `work/`. The optional `tools/build75.py` helper assumes a preconfigured incremental VitaSDK container.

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
