# Run a dedicated Nerf ArenaBlast server on a PC

**Who can join?** This guide uses the original PC game's dedicated server. Use matching PC game versions and content on the server and clients. The Vita port's original server browser and UDP tests do not provide playable sessions on this server. Seeing a listing only confirms discovery.

A dedicated server stays up when the player who started it leaves. The hosting PC must stay awake, online and signed in while the server runs.

**Hosting for Vita B77 instead?** Follow the [native Linux and Windows connection service guide](../server/README.md). It uses a separate protocol and port.

## Linux option: Windows game under Wine (experimental)

The original executable is a Windows program. This Wine path needs a graphical desktop, a tray that can display Wine icons and a Wine installation with 32-bit application support. It has not been verified with the original game here.

1. As a regular user, install your own game into an isolated Wine prefix or use an existing working installation. Use the same prefix for setup and launch. For example:

   ```bash
   export WINEPREFIX="$HOME/.local/share/wineprefixes/nerf"
   mkdir -p "$WINEPREFIX"
   winecfg
   wine "/path/to/your/Setup.exe"
   ```

2. Adjust the path and capitalization to match your installation:

   ```bash
   export WINEPREFIX="$HOME/.local/share/wineprefixes/nerf"
   cd "$WINEPREFIX/drive_c/Program Files (x86)/Nerf/System" || exit 1
   wine Nerf.exe
   ```

3. Follow the same in-game steps below. Keep the desktop session open. Use `ip -4 addr` to find the hosting address, `ss -lunp` to inspect bound UDP ports, and your Linux firewall in place of Windows Firewall. For example, with UFW and an example home subnet, use `sudo ufw allow from 192.168.1.0/24 to any port 4444:4445 proto udp`. Adjust the subnet and allow invited players' public addresses separately.
4. If the tray icon or game fails under Wine, use a Windows host for the original PC server. For a headless Linux VPS serving B77 clients, use the Python service linked above.

## 1. Start a private game first

1. Install your own copy of Nerf ArenaBlast on the host. Launch it once and verify that your starting map loads. Back up your settings before changing them.
2. Open **Multiplayer → Setup Server**. Give the server a distinctive name.
3. Select **Dedicated** so the host can run in the background. Select **Private** for the first test. Private controls listing visibility; anyone who can reach the server may still join by IP. Use a password if available and restrict the firewall to trusted addresses.
4. Choose the game type, starting map, rotation, player limit, difficulty, time limit and point limit. Leave custom mutators off for the first test.
5. Start the server. Look for the Nerf icon in the Windows notification area, including hidden icons. Right-click it for server controls. Leave the server running.

## 2. Choose a map rotation

Start with two maps for the selected game type. For example, choose **PointBlast**, start on `PM-Sequoia`, then add `PM-Orbital` to the rotation. Use a short round for testing and check that the next map loads. Enter names as shown in your map picker.

| Game type | Map prefix | Examples |
| --- | --- | --- |
| PointBlast | `PM-` | `PM-Amateur`, `PM-Sequoia` |
| SpeedBlast | `AR-` | `AR-Sequoia`, `AR-Orbital` |
| BallBlast | `SH-` | `SH-Sequoia`, `SH-Orbital` |

Each mode needs a compatible map. For a different mode, select its game type and matching rotation in Setup Server. Check your PC build's options before mixing game types in a single list. For custom maps, install matching dependencies on both PCs and verify each map locally.

## 3. Test on your home network

1. On the server PC, run `ipconfig` in a terminal. Find the IPv4 address of the active Ethernet or Wi-Fi adapter, for example `192.168.1.50`. Reserve it in your router's DHCP settings if you plan to forward ports.
2. Keep Windows Firewall enabled. In **Windows Defender Firewall with Advanced Security → Inbound Rules → New Rule**, allow the game's UDP ports on the active network profile. The community guide uses **UDP 4444 and 4445**. Check your actual server settings if you changed the defaults. Limit the rule to your local subnet for this test.
3. From a second PC on the same network, use **Multiplayer → LAN** or press `~` to open the game console and enter:

   ```text
   open 192.168.1.50
   ```

   Replace the example address with your host's LAN address. Confirm that you can spawn, play, leave and rejoin without restarting the server.

## 4. Invite friends on other networks

1. On the router, forward **UDP 4444 and 4445** to the host PC's reserved LAN address, using the same internal and external ports. Adjust these values for a custom configuration. Only the server needs forwarding.
2. Extend your Windows firewall rule to the invited players' public IP addresses. Keep the firewall enabled. Avoid router DMZ mode.
3. Give friends your **public IPv4 address** privately. Ask one of them to test from another internet connection. In the game console they can type `open 203.0.113.42`, replacing the documentation address with yours. Testing your own public IP from inside your network can fail on routers without NAT loopback.
4. Choose **Public** in Setup Server if you want a public listing and are prepared to accept public traffic. A missing listing can be a browser or master-server issue; test direct IP separately.

## Troubleshooting and shutdown

| Symptom | Check |
| --- | --- |
| LAN connection fails | Check the tray icon, correct LAN adapter, UDP rules, game versions and guest Wi-Fi isolation. |
| LAN works, internet fails | Check the forwarding target and firewall scope. Compare your router's WAN IPv4 with your public IPv4. A private WAN address or `100.64.0.0/10` suggests upstream NAT. With two routers, configure both. With carrier-grade NAT, ask your ISP for a public IPv4 or use a reachable host. |
| Players drop on map change | Test stock maps and restore matching packages before enabling mutators. |
| Server stops when the host quits playing | Check that **Dedicated** was selected and Windows did not go to sleep. |

Stop the server from its tray controls. Remove temporary firewall and forwarding rules when you finish hosting.

Community references: [server setup](https://www.nerfarena.net/index.php/support/11-nerf-arenablast-server-help/38-how-do-i-set-up-a-server), [UDP ports](https://www.nerfarena.net/index.php/support/11-nerf-arenablast-server-help/26-port-forwarding-for-a-nerf-arenablast-server), [direct IP connection](https://www.nerfarena.net/index.php/support/11-nerf-arenablast-server-help/44-how-do-i-join-a-server-via-ip).
