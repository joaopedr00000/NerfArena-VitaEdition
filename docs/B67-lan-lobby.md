# B67 — private LAN presence and diagnostic lobby

B67 adds actual LAN discovery, a two-way UDP lobby handshake, keep-alive,
membership expiry, capacity limit and redacted logs. **Not online gameplay**:
no UE1 actor replication, no real bot insertion/removal, no network combat,
no match-state migration, and no Internet hosting. The B66 static mesh lab
remains opt-in and independent.

## Vita-only test
1. Install the B67 VPK from a successful Actions build.
2. Connect both Vitas to the same trusted private Wi-Fi.
3. On the host use the original multiplayer Start Server action. It toggles
   visibility and starts a diagnostic lobby; it does not start network gameplay.
   Alternatively use console command `p2p host`, or set `lan_visible=1` in the
   B67 render config to advertise while loading a local PointBlast match.
4. On the second Vita use the original multiplayer LAN browser and refresh.
   Look for **Nerf Vita [LAN lobby only]**. Select it to attempt the lobby handshake.
   The v300 original LAN UI compatibility is not yet verified on hardware.
   Direct console fallback: `open <host-private-ip>:17777`.
5. Check the original console messages and LAN67 log. Expect host visibility,
   lobby accepted, membership and planned bot count. No player replication.
6. Toggle Start Server again or use `p2p hide` to stop. Leaving the supported
   local map stops visibility; the socket closes on game exit.

Default `lan_visible=0`. No IP in the lobby payload/logs; private IP is still
visible in network packet headers to peers and cannot be hidden from direct
LAN participants. The lobby never registers with public masters, uses DNS for
visibility, opens router ports or accepts public peers. A valid private
same-subnet IPv4 /16–/30 interface is required; otherwise fail closed.
A bounded challenge/response confirms return reachability, not identity.
No encryption/authentication: use only trusted LANs. Do not forward ports.

## PC test

With Python 3, on the same trusted Wi-Fi:

    py -3 tools/b67_probe.py --interface 192.168.1.10/24
    py -3 tools/b67_probe.py --interface 192.168.1.10/24 --join 1

Replace the example interface with the PC's actual private IPv4/prefix.
The script does not display discovered IPs and needs no server installation.
Press Ctrl+C to leave.

UDP ports 17775 discovery, 17776 status, 17777 lobby. The host verifies
network changes every second and closes sockets when the interface changes.
Status/handshake work is rate-limited and bounded per tick. The original
Internet browser and controlled B65 UE1 probe are separate and unchanged.

## Verification
Tests: subnet and packet validation; capacity, challenge/confirm and expiry;
real local UDP exchange using the same C++ lobby core. Native Vita compile
and device-level LAN browser tests are distinct validation gates.
