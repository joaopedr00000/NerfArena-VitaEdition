"""Loopback integration and deterministic timeouts. No Internet access required."""
import secrets
import socket
import threading
import unittest
import nerf77 as net

KEY = secrets.token_bytes(32)


def packet(kind, uid, seq, token=0, dest=0, m=1, end=0, maps=0x1fffffe):
    head = net.HEADER.pack(net.MAGIC, kind, m, end, 0, seq, uid, dest, token)
    return net.sign(KEY, head.ljust(60, b"\0") + maps.to_bytes(4, "big"))


class Tests(unittest.TestCase):
    def setUp(self):
        self.s = net.Service(KEY)

    def exchange(self, data, t=0):
        uid = net.HEADER.unpack_from(data)[6]
        return self.s.receive(data, ("127.0.0.1", 31000 + uid), t)

    def join(self, uid, m=1, maps=0x1fffffe):
        challenge = self.exchange(packet(net.HELLO, uid, 1, m=m))[0]
        token = net.HEADER.unpack_from(challenge)[8]
        reply = self.exchange(packet(net.HELLO, uid, 2, token, m=m, maps=maps))
        self.assertEqual(reply[0][4], net.ROSTER)
        return token

    def test_order_timeout_rotation(self):
        tokens = {u: self.join(u) for u in (6, 4, 1)}
        for uid in (4, 1):
            resp = self.exchange(packet(net.HELLO, uid, 3, tokens[uid], end=1), 3)[0]
            self.assertEqual(resp[6], 0)
        self.s.expire(4.1)
        resp = self.exchange(packet(net.HELLO, 4, 4, tokens[4], end=1), 4.2)[0]
        self.assertEqual(net.ENDPOINT.unpack_from(resp, 36)[0], 4)
        self.assertEqual(resp[6], 9)
        self.exchange(packet(net.LEAVE, 4, 5, tokens[4]), 4.3)
        self.assertEqual(list(self.s.rooms[1]), [1])

    def test_rotation_intersection(self):
        self.s = net.Service(KEY, [1, 9, 15], True)
        token = self.join(1)
        self.join(2, maps=(1 << 1) | (1 << 15))
        resp = self.exchange(packet(net.HELLO, 1, 3, token, end=1))[0]
        self.assertEqual(resp[6], 15)
        self.assertEqual(net.ENDPOINT.unpack_from(resp, 50)[1:], (bytes(4), 0))
        self.assertIsNone(self.exchange(packet(net.HELLO, 8, 1, m=2)))

    def test_hard_bots_require_opt_in_and_live_session(self):
        for enabled in (True, False):
            self.s = net.Service(KEY, hard_bots=enabled)
            token = self.join(1)
            # B77 does not advertise B78 tactics.
            self.assertEqual(self.exchange(packet(net.HELLO, 1, 3, token))[0][6], 0)
            hello = bytearray(packet(net.HELLO, 1, 4, token)[:64])
            hello[59] = 78
            self.assertEqual(self.exchange(net.sign(KEY, hello))[0][6], 128 if enabled else 0)
            obs = net.OBSERVATION.pack(400, 0, 0, 0, 300, 0, 1500, 100, 20)
            def request(slot, cookie):
                header = net.HEADER.pack(net.MAGIC, net.OBSERVE, 1, slot, 0, 5, 1, 0, cookie)
                return net.sign(KEY, (header + obs).ljust(64, b"\0"))
            self.assertIsNone(self.exchange(request(16, token)))
            self.assertIsNone(self.exchange(request(0, 0)))
            p = request(2, token)
            response = self.exchange(p)
            if not enabled:
                self.assertIsNone(response)
                continue
            reply, addr = response
            self.assertEqual(addr, ("127.0.0.1", 31001))
            self.assertEqual(net.sign(KEY, reply[:64]), reply)
            self.assertEqual(net.HEADER.unpack_from(reply)[1:], (net.TACTIC, 1, 2, 0, 5, 0, 1, token))
            self.assertEqual(net.PLAN.unpack_from(reply, 36), (272, 90, 185))
            self.assertIsNone(self.exchange(p))

    def test_lead_and_combat_style(self):
        plan = net.warbot_plan
        self.assertEqual(plan((500, 0, 0), (-1000, 0, 0), 1000, 15, 100), (250, 90, 35))
        self.assertEqual(plan((500, 0, 0), (1400, 0, 0), 1000, 100, 100)[0], 0)
        self.assertEqual(plan((500, 0, 0), (0, 1400, 0), 1000, 100, 100)[0], 0)
        self.assertEqual(plan((400, 0, 0), (0, 0, 0), 0, 100, 100)[0], 0)
        self.assertEqual(plan((1200, 0, 0), (0, 0, 0), 1800, 100, 100), (550, 76, 165))
        self.assertEqual(plan((90, 0, 0), (0, 0, 0), 1000, 100, 100)[2], 65)

    def live(self, uid, m, seq, token=0, t=0, state=79, elapsed=0, remaining=net.UNKNOWN, tags=0):
        hello = bytearray(packet(net.HELLO, uid, seq, token, m=m, maps=1 << m)[:64])
        hello[36:40] = elapsed.to_bytes(2, "big") + remaining.to_bytes(2, "big")
        hello[40:58] = net.POSE.pack(tags, -38, 803, -2899, 44, 0, 100, 3, 0)
        hello[58:60] = bytes([state, 78])
        return self.exchange(net.sign(KEY, hello), t)

    def enter(self, uid, m, t=0, **options):
        challenge = self.live(uid, m, 1, t=t)[0]
        token = net.HEADER.unpack_from(challenge)[-1]
        roster = self.live(uid, m, 2, token, t, **options)[0]
        self.assertEqual(roster[4], net.ROSTER)
        return token, roster

    def find(self, installed, t=0):
        query = bytearray(packet(net.FIND, 60, 1, m=0, maps=installed)[:64])
        query[58] = 79
        response, _ = self.exchange(net.sign(KEY, query), t)
        self.assertEqual(response[4], net.OFFER)
        self.assertEqual(net.sign(KEY, response[:64]), response)
        return response[6]

    def test_plaza_separate_from_rotation_and_arenas(self):
        self.s = net.Service(KEY, [1, 9], relay_only=True)
        token, roster = self.enter(1, net.PLAZA)
        self.assertEqual(roster[6:8], bytes([0, 1]))
        self.assertEqual(self.find(0xffffffff), 0)
        self.enter(2, 9)
        self.assertEqual(self.find(0xffffffff), 9)
        self.assertIsNone(self.exchange(packet(net.STATE, 1, 3, dest=2, m=net.PLAZA)))
        self.assertIsNone(self.exchange(packet(net.HELLO, 1, 4, token, m=net.PLAZA, end=1, maps=1 << net.PLAZA)))
        self.assertNotIn(net.PLAZA, self.s.next_map)
        for uid in range(3, 10):
            _, roster = self.enter(uid, net.PLAZA)
        self.assertEqual(len(roster), 36+8*14+12+8*18+16)
        self.assertEqual(roster[7], 8)
        self.assertEqual(net.LIVE.unpack_from(roster, 36+8*14)[2:], (net.UNKNOWN, net.UNKNOWN))
        self.assertEqual(net.ENDPOINT.unpack_from(roster, 36)[1:], (bytes(4), 0))
        self.assertEqual(len(self.s.rooms[9]), 1)

    def test_plaza_rejects_ninth_client_and_expired_poses(self):
        token, _ = self.enter(1, net.PLAZA)
        self.assertIsNone(self.live(1, net.PLAZA, 3, token, state=81))
        _, late = self.enter(2, net.PLAZA, t=1)
        self.assertEqual(late[76:94], bytes(net.POSE.size))
        for uid in range(3, 9):
            self.enter(uid, net.PLAZA, t=1)
        challenge = self.live(9, net.PLAZA, 1, t=1)[0]
        ticket = net.HEADER.unpack_from(challenge)[-1]
        self.assertIsNone(self.live(9, net.PLAZA, 2, ticket, 1))
        self.assertNotIn(9, self.s.rooms[net.PLAZA])
        roster = self.live(9, net.PLAZA, 3, ticket, 4.1)[0]
        self.assertEqual(roster[7], 8)
        self.assertEqual(net.ENDPOINT.unpack_from(roster, 36)[0], 2)

    def test_round_ends_while_new_player_loads(self):
        token, _ = self.enter(1, 1)
        self.assertEqual(self.find(1 << 1), 1)
        challenge = self.live(2, 1, 1)[0]
        ticket = net.HEADER.unpack_from(challenge)[-1]
        self.live(1, 1, 3, token, t=.25, state=81)
        self.assertIsNone(self.live(2, 1, 2, ticket, .5))
        self.assertEqual(list(self.s.rooms[1]), [1])
        self.assertEqual(self.find(1 << 1, .75), 0)

    def test_live_snapshot_and_migration(self):
        token, initial = self.enter(1, 1, elapsed=183, remaining=417, tags=17)
        first = net.LIVE.unpack_from(initial, 50)
        self.assertEqual(first[0], b"NV79")
        token2, late = self.enter(2, 1, t=.25, elapsed=1, remaining=599)
        self.assertEqual(net.LIVE.unpack_from(late, 64), first)
        self.assertEqual(net.POSE.unpack_from(late, 76)[:4], (17, -38, 803, -2899))
        self.assertEqual(net.POSE.unpack_from(late, 94)[0], 0)
        self.exchange(packet(net.LEAVE, 1, 3, token), .4)
        promoted = self.live(2, 1, 3, token2, 1.4, state=80, remaining=599)[0]
        self.assertEqual(len(promoted), 50+12+16)
        self.assertEqual(net.LIVE.unpack_from(promoted, 50), (b"NV79", first[1], 184, 417))
        self.s.expire(6.0)
        self.assertFalse(self.s.rounds)
        _, fresh = self.enter(3, 1, t=6.2)
        self.assertEqual(net.LIVE.unpack_from(fresh, 50)[2:], (0, net.UNKNOWN))

    def test_discovery_ignores_full_ending_expired_and_missing_maps(self):
        self.assertEqual(self.find(0xffffffff), 0)
        self.enter(1, 9)
        token, _ = self.enter(2, 1)
        self.enter(3, 1)
        self.assertEqual(self.find(1 << 9), 9)
        self.assertEqual(self.find(0xffffffff), 1)
        self.assertEqual(self.find(1 << 2), 0)
        self.live(2, 1, 3, token, state=81)
        self.assertEqual(self.find(0xffffffff), 9)
        self.live(2, 1, 4, token, state=80)
        for uid in range(4, 10):
            self.enter(uid, 1)
        self.assertEqual(self.find(0xffffffff), 9)
        self.assertEqual(self.find(0xffffffff, 4.2), 0)
        self.assertFalse(self.s.rooms)

    def test_seven_consecutive_host_timeouts(self):
        order = [8, 4, 3, 7, 6, 1, 2, 5]
        tokens = {uid: self.join(uid) for uid in order}
        now = 0
        for i in range(1, len(order)):
            for uid in order[i:]:
                self.exchange(packet(net.HELLO, uid, 2*i+1, tokens[uid]), now + 3)
            self.s.expire(now + 4.2)
            now += 4.3
            for uid in order[i:]:
                roster = self.exchange(packet(net.HELLO, uid, 2*i+2, tokens[uid]), now)[0]
                self.assertEqual(net.ENDPOINT.unpack_from(roster, 36)[0], order[i])
                self.assertEqual(roster[7], 8-i)

    def test_relay_auth_replay_and_isolation(self):
        for i in (1, 2, 3):
            self.join(i, 1 if i < 3 else 9)
        self.assertIsNone(self.exchange(packet(net.STATE, 1, 3, dest=3)))
        p = packet(net.STATE, 1, 4, dest=2)
        for bad in (p[:-1], p + b"0", bytes(80), p[:36] + bytes(44)):
            self.assertIsNone(self.exchange(bad))
        self.assertIsNone(self.s.receive(p, ("127.0.0.1", 30000), 1))
        self.assertEqual(self.exchange(p), (p, ("127.0.0.1", 31002)))
        self.assertIsNone(self.exchange(p))

    def test_udp(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
            server.bind(("127.0.0.1", 0))
            stop = threading.Event()
            thread = threading.Thread(target=net.serve, args=(server, self.s, stop))
            thread.start()
            clients = []
            try:
                for uid in (1, 2):
                    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    clients.append(c)
                    c.settimeout(3)
                    c.connect(server.getsockname())
                    c.send(packet(net.HELLO, uid, 1))
                    token = net.HEADER.unpack_from(c.recv(256))[8]
                    c.send(packet(net.HELLO, uid, 2, token))
                    resp = c.recv(256)
                    self.assertEqual(resp, net.sign(KEY, resp[:-16]))
                    self.assertEqual(resp[7], uid)
                state = packet(net.STATE, 2, 3, dest=1)
                clients[1].send(state)
                self.assertEqual(clients[0].recv(256), state)
            finally:
                stop.set()
                thread.join(3)
                for c in clients:
                    c.close()


if __name__ == "__main__":
    unittest.main()
