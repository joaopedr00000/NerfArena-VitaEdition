# Automatic multiplayer discovery for PS Vita (B80)

**Players:** Install the B80 VPK supplied by your host and keep your own game data in `ux0:data/nerfvita/game/`. Connect to Wi-Fi and launch the game. No server address, key, or `online77.txt` is needed on the Vita. A B79 client cannot use automatic discovery.

The game looks for the configured service on the LAN first, then contacts its advertised IPv4 over UDP. Only the service with the matching private key can answer. If the service is unavailable, local play continues. The title screen searches for a match for up to 2.5 seconds. Arenas and the Plaza keep retrying while you play.

Each VPK points to **one service**. All players should use the same VPK. There is no global directory of independent hosts. The service must stay online even when the coordinating player leaves. This repository provides the server software; you need a compatible B80 client build separately.

## Host setup

Use Python 3.11+ with OpenSSL 3 (64-bit CPython for Windows or Ubuntu 24.04, for example). No pip packages or game assets are needed on the host. Keep `auto80.py` and `nerf77.py` together. Start in the `server` directory.

1. Pick a reachable IPv4. For internet play, use a stable public IP and allow inbound **UDP 28777** in the firewall. On a home router, reserve the PC's LAN address and forward UDP 28777 to that PC. With carrier-grade NAT, ask the ISP for a public IP or use a VPS. LAN-only groups can advertise the PC's LAN address.
2. Replace `203.0.113.42` below with your address. Use a B80 template or an existing B80 VPK as input and choose a new output filename. The bundler preserves the executable and writes a 42-byte public record inside the VPK. A new host automatically creates `identity80.key` in the working directory.
3. Run the server in that same directory. Give players only the resulting VPK and its checksum over a trusted channel.

**Windows (PowerShell)**

```powershell
py -3 auto80.py --advertise 203.0.113.42 --bundle template80.vpk Arena.vpk
py -3 auto80.py --bind 0.0.0.0
```

**Linux**

```bash
python3 auto80.py --advertise 203.0.113.42 --bundle template80.vpk Arena.vpk
python3 auto80.py --bind 0.0.0.0
```

Expect `NV80 UDP 0.0.0.0:28777` at startup. Stop with Ctrl+C. Without `--bind` the service listens on localhost. For another port, use the same `--port` when bundling and serving. Back up `identity80.key` privately. Use `--identity PATH` on both commands if you store it elsewhere. Changing the public IPv4, port or server key requires a new VPK for internet players. A change to the local IP alone is handled by LAN discovery when broadcast is available.

### Settings

```bash
python3 auto80.py --bind 0.0.0.0 --rotation PM-Sequoia,AR-Sequoia,SH-Sequoia,PM-Amateur --bots hard
```

- `--rotation` restricts admission and sets the order. Use distinct installed arena names without `.nrf`. A single map keeps the service on that map. The default rotates PointBlast, SpeedBlast and BallBlast. The coordinator signals the end and the server chooses a map installed by all members. Local scripts may trigger travel first.
- `--bots hard` (default) assists local WarBots with interception and aggression. Use `--bots classic` to retain local tactics. Each remote member replaces one available local bot. A departing member frees a spot; the bot returns when its position is clear.
- `--relay-only` hides peer addresses from other players. Otherwise direct UDP is attempted with automatic relay fallback. For offline play set `online77=0` in `ux0:data/nerfvita/render-B80.cfg`.
- `--legacy online77.txt` additionally serves [B77–B79](LEGACY.md) on the same port. The two groups have separate rooms. Keep the old group file private.

### Verify connectivity

Run the following from another terminal. On Windows use `py -3` instead of `python3`.

```bash
python3 -B -m unittest discover
python3 check80.py Arena.vpk --address 127.0.0.1
python3 check80.py Arena.vpk --lan
python3 check80.py Arena.vpk
```

The last command tests the advertised address. **Run it from a different internet connection** to verify forwarding. The check validates discovery, arena lookup and a Plaza challenge without joining. LAN broadcast may be blocked by guest Wi-Fi or client isolation. Some routers cannot route requests from inside the LAN back to their own public IP. A TCP port checker does not test UDP.

### Play and troubleshoot

The normal `RR-Amateur` startup selects the busiest eligible match, then the oldest. It skips full or ending rounds, missing maps and the Plaza. A slot is not reserved during loading. Joining an arena manually connects to its room. Go to `Nerf-Plaza` to meet up to seven other players. The Plaza is independent of arena rotation and has no bot replacement. Move away from the spawn point so the other players are visible.

Check `ux0:data/nerfvita/nerf.log` for `B80 server verified`, `role=host` or `role=peer`, `peers`, `direct_rx` and `relay_rx`. On disconnect the longest-connected remaining player takes over after membership expiry (about four seconds plus a roster update). If `no valid B80 server identity` appears, check that the installed VPK is the bundled output. If the server is verified but no room appears, check the map list and room capacity.

### Privacy and scope

The VPK discloses the advertised IP, UDP port and public key to its recipients. Keep personal addresses out of public releases. Anyone with the public record can request a session. The server authenticates packets using per-connection keys; there are no player accounts or access list. Traffic is readable in transit. Direct connections reveal peer IP addresses. Protect the server key and use a firewall to restrict admission where needed.

This experimental service shares membership, movement, animations, round information and experimental tags. Each console simulates its own world. Bot identities, damage, pickups, objectives and original scores can differ. For original PC clients see the [PC dedicated server guide](../docs/PC-DEDICATED-SERVER.md).
