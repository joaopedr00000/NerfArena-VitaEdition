# Host a private B77 connection service on Linux or Windows

Use this service to connect **experimental B77 Vita clients** on different internet connections. You need one reachable PC or VPS, Python 3.9+ and the same private configuration file on every participating Vita. No Python packages or game files are needed on the server.

The service groups up to eight Vitas per map, elects the longest-connected member as coordinator, announces the next map and relays UDP when a peer connection fails. Each Vita runs its own simulation. **This is an experimental transport.** It does not run the original game, synchronize the whole world or accept original PC clients. For a dedicated game server with PC clients, follow [the original server guide](../docs/PC-DEDICATED-SERVER.md).

## 1. Prepare the host

Download [nerf77.py](nerf77.py) or enter the `server` directory of this repository. Use a public IPv4 address reachable by both consoles. Replace `203.0.113.42` in every example with that address. This example address cannot be used for a real connection.

- **Home PC:** Reserve its LAN IP. Forward **UDP 28777** from the router to that IP, using the same port. Allow inbound UDP 28777 in the host firewall. If your ISP uses carrier-grade NAT, request a public IPv4 or use a VPS.
- **Linux VPS:** Allow inbound UDP 28777 in the provider's security group and the host firewall. If you use UFW, `sudo ufw allow 28777/udp` opens this port. Restrict sources to your friends' public IPs where possible.
- **Vitas:** Both networks must permit outbound UDP. You do not need forwarding on the consoles. The service cannot relay traffic if the network blocks UDP to the server itself.

## 2. Generate the group file and start the server

**Linux (terminal):**

```bash
python3 nerf77.py --init 203.0.113.42
python3 nerf77.py --bind 0.0.0.0
```

**Windows (PowerShell):**

```powershell
py -3 nerf77.py --init 203.0.113.42
py -3 nerf77.py --bind 0.0.0.0
```

Run `--init` only once. It creates `online77.txt` in the current directory and refuses to overwrite it. Keep it private. The file contains the advertised IPv4 address, UDP port and a random 32-byte shared secret in hexadecimal. To use another port, add `--port 30077` to `--init` and update the firewall and forwarding rules. Normal startup reads the port from the file. Without `--bind`, the program listens on localhost for testing.

Leave the terminal running. The expected message starts with `NV77 UDP 0.0.0.0:28777`. Stop it with Ctrl+C.

**Trust model:** Use a separate group file per trusted group. Packets are authenticated with a shared HMAC key. They are readable in transit, and a group member can impersonate another member. Direct connections reveal peer IP addresses to other members. Add `--relay-only` on the server to withhold peer endpoints and route all game data through the server. Never publish the file or include it in bug reports. Replace it on the server and all Vitas if it leaks.

## 3. Connect two Vitas

1. Copy the **same** `online77.txt` privately to `ux0:data/nerfvita/online77.txt` on each console. Do not include it in a public VPK.
2. Use a compatible B77 build with `online77=1` in `ux0:data/nerfvita/render-B77.cfg`. Earlier versions do not implement this protocol.
3. Put one Vita on home Wi-Fi and the other on another network, such as a phone hotspot. Enter the same map, for example `PM-Sequoia`. Map variants have separate rooms.
4. Inspect `[NET77]` in `ux0:data/nerfvita/nerf.log`. Expect `role=host` on the first Vita, `role=peer` on the second, and `peers=1` on both. After movement, `direct_rx` should increase if a direct path works. `relay_rx` increases when the relay is used. A few relayed packets at startup are normal.
5. Leave the map on the host. The next longest-connected member takes over. An abrupt disconnect takes about four seconds plus a roster update. The PC service must stay online.

## 4. Choose maps and modes

The default rotation alternates stock PointBlast (`PM-`), SpeedBlast (`AR-`) and BallBlast (`SH-`) maps. To restrict admission and define your own order:

```bash
python3 nerf77.py --bind 0.0.0.0 --rotation PM-Sequoia,AR-Sequoia,SH-Sequoia,PM-Amateur
```

On Windows use `py -3` in place of `python3`. Enter map names without `.nrf`. A single entry pins the service to one map. The service selects the next installed map reported by every current member when the coordinator signals the end of a round. Keep `arena_rotation77=1` on every Vita. Local game scripts can initiate their own travel first. No maps are downloaded. The server never sends filenames or console commands.

## 5. Optional: run unattended on Linux

Use a systemd system with credential support (version 247+). Run these commands from the `server` directory after creating the private file. Stop any foreground instance first.

```bash
sudo install -d -m 755 /opt/nerf77
sudo install -m 644 nerf77.py /opt/nerf77/
sudo install -d -m 700 /etc/nerf77
sudo install -m 600 online77.txt /etc/nerf77/
sudo install -m 644 nerf77.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now nerf77.service
sudo systemctl status nerf77.service
sudo journalctl -u nerf77.service -n 30
```

The unit runs as an unprivileged dynamic user. To change the rotation or force relay mode, use `sudo systemctl edit nerf77.service` and override the command:

```ini
[Service]
ExecStart=
ExecStart=/usr/bin/python3 -B /opt/nerf77/nerf77.py --config %d/online77.txt --bind 0.0.0.0 --relay-only --rotation PM-Sequoia,AR-Sequoia,SH-Sequoia
```

Restart with `sudo systemctl restart nerf77.service`. Stop automatic hosting with `sudo systemctl disable --now nerf77.service`. Remove unneeded firewall and router rules.

## Troubleshooting

- **`role=waiting`:** Check both copies of the private file, IPv4, UDP rules, server availability, map restrictions and room capacity. A TCP port tester cannot verify UDP. On Linux, check `ss -lunp | grep 28777`.
- **Two hosts:** Verify identical map names and server settings. A different game mode creates another room.
- **Home network only fails:** Your router may lack NAT loopback. Use the server's LAN IPv4 in the local Vita's copy while retaining the same key and port. Remote players still use the public address.
- **Testing without consoles:** Run `python3 test_nerf77.py -v` on Linux or `py -3 test_nerf77.py -v` on Windows. These tests use local sockets. They cannot establish public reachability or validate physical Vita gameplay.
