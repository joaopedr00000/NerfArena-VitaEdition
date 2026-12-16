# B65 — Nerf v300 PC networking lab
This branch is a partial network implementation, not a playable multiplayer build.
The original UBrowser still uses the community PC master servers. No P2P,
new menu, or fake offline match is introduced.

## Controlled test
1. Run an original Nerf ArenaBlast v300 dedicated server on a private LAN.
2. On a separate PC, capture the original v300 client's first join attempt
   in Wireshark. Use a password-free local test match, start the capture
   before Join, then save the capture as a pcapng. Never include unrelated
   traffic or real account credentials.
3. With tshark installed, run:
   `python tools/capture_b65.py test.pcapng CLIENT_IP SERVER_IP --port 7777`
4. Copy the generated nerf-hello.bin to ux0:data/nerfvita/nerf-hello.bin.
5. Connect the Vita to the same LAN, select the PC server using the game's
   original browser (or original open command), and inspect NET65 in
   ux0:data/nerfvita/nerf-B65.log.

A reply is evidence of UDP transport only. A timeout is not proof of version
incompatibility. The probe sends one captured packet and stops after at most
five seconds or eight replies; only RFC1918 addresses are accepted. Send
the PC capture and NET65 log for exact v300 framing comparison.

## Pending
Verify packet/bunch layout and HELLO version against the original client,
reliable control channels, challenge/login, package maps and hashes,
actor creation and replication, UnrealScript remote calls and client
prediction. Do not publish a release or advertise working crossplay until
an actual PC/Vita match passes.
