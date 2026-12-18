# B66 — P2P LAN diagnostic (experimental)

This build does NOT provide online gameplay, actor replication, real bot spawning,
match-state migration, dedicated game hosting, Internet discovery, NAT traversal,
or map/mod downloads. The original B65 PC protocol probe remains independent.
The offline gameplay and 60 FPS target remain unchanged.

## Start a controlled test

Install the B66 VPK only after CI succeeds. On participating Vitas, create
`ux0:data/nerfvita/b66-lab.txt` with the same roster on each device, changing
only the second number of the first line (the local peer ID). Remove the file
to disable the worker. No additional thread/socket is started without it.
Use only your own private LAN and the actual IPv4 addresses. Open the game
normally and enter a local match if you want to compare FPS with the worker.
The match itself remains offline.

Example: one Vita (192.168.1.20) and three virtual diagnostic peers on a PC
(192.168.1.10, different UDP ports). Replace the addresses below.

    66001 1 -1
    1 192.168.1.20 7778
    2 192.168.1.10 7778
    3 192.168.1.10 7779
    4 192.168.1.10 7780

First line: numeric room ID, local peer ID (1–8), bot mode (-1 automatic,
0 disabled, 1–8 manual, bounded by 8 participant slots).
The subsequent lines are peer ID, IPv4, UDP port.
Use the same roster, room and bot mode for all peers.
On Windows with Python 3, store three copies as peer2.txt, peer3.txt, peer4.txt,
setting their first lines to `66001 2 -1`, `66001 3 -1`, and `66001 4 -1`.

In separate terminals in the repository root:

    py -3 tools/b66_peer.py peer2.txt
    py -3 tools/b66_peer.py peer3.txt
    py -3 tools/b66_peer.py peer4.txt

Allow incoming UDP on the private Windows network if prompted. Do not open
router ports for this lab. The Python peer is a diagnostic tool, not the game.

## Expected results

Wait at least 3 seconds. Logs tagged P2P66 should show:
- 4 lab peers, target_bots=0, host_candidate=1.
- Close the ID 1 peer; the surviving peers should converge after ~1.8 seconds
  to host_candidate=2, humans=3, target_bots=1.
- Restart it; lowest alive ID becomes the candidate again after convergence.
- With fewer than 4 lab peers, automatic target = 4 - live peers.
- Manual target is clamped to the eight-slot limit.
- bot_owner_plan assigns hypothetical slots round-robin to live IDs.

The reported numbers count **lab peers**, not in-game humans. No existing bots
are spawned, removed or moved. No actual game authority changes.
Election is deliberately diagnostic: partitioned networks may disagree.
A real host migration layer must add authenticated membership, monotonic
authority terms/quorum or explicit failure handling, replicated state, and
non-preemptive rejoin semantics before online gameplay is enabled.

## Measurements

P2P66 logs heartbeat counts, errors, active worker tick wall time (average and
peak, excluding sleep and log output), and ticks per interval. This is not CPU
utilization nor total simulation cost. Compare offline FPS with the same map,
same bot count and same clock settings, first with the lab file removed and
then with it present. Send both logs.

24-byte datagrams at ~30 Hz, bounded to 32 receives and seven sends per tick.
No dynamic actor access from the network worker. Fixed-size parsing rejects
invalid headers and rooms; private IPv4 endpoints must match the roster.
There is no cryptographic authentication; do not expose the lab to the Internet.

## Host checks

`g++ -std=c++17 -O2 -Wall -Wextra -Werror tools/test_b66_mesh.cpp -o /tmp/b66 && /tmp/b66`
`python3 tools/test_b66_udp.py`

The second test launches three C++ peers and one Python peer over localhost UDP,
then terminates peer 1 and checks the remaining peers' election and bot policy.
