"""Offline tests for automatic B80 discovery, service isolation and packaging."""
import contextlib
import io
import ipaddress
from pathlib import Path
import secrets
import socket
import tempfile
import threading
import unittest
import zipfile

import auto80 as auto
import nerf77 as net


class TestAutomatic(unittest.TestCase):
    def identity(self):
        identity = auto.Identity(secrets.token_bytes(32))
        self.addCleanup(identity.close)
        return identity

    def setUp(self):
        self.server = self.identity()
        self.legacy = secrets.token_bytes(32)
        self.service = auto.Automatic(self.server, [1, 9], legacy=self.legacy)
        self.clients = {}

    def probe(self, uid, server=None):
        client = self.identity()
        rx, tx = (server or self.server).server_keys(client.public)
        addr = ("127.0.0.1", 31000 + uid)
        self.clients[uid] = addr, rx, tx, client.public
        body = auto.PROBE.pack(b"ND80", uid, client.public, secrets.token_bytes(20))
        return net.sign(rx, body)

    def connect(self, uid):
        request = self.probe(uid)
        addr, _, tx, _ = self.clients[uid]
        self.assertEqual(self.service.receive(request, addr, 0),
                         (net.sign(tx, b"NA80" + request[4:64]), addr))

    def send(self, uid, kind, seq, cookie=0, dest=0, m=1, flags=0, now=0):
        addr, rx, _, _ = self.clients[uid]
        head = net.HEADER.pack(b"NV80", kind, m, flags, 0, seq, uid, dest, cookie)
        body = head.ljust(58, b"\0") + bytes((79, 78)) + (0x3ffffff).to_bytes(4, "big")
        result = self.service.receive(net.sign(rx, body), addr, now)
        if not result:
            return None
        data, endpoint = result
        to, _, key, _ = self.clients[dest or uid]
        self.assertEqual(endpoint, to)
        self.assertEqual(data, net.sign(key, data[:-16]))
        self.assertEqual(data[:4], b"NV80")
        return data

    def join(self, uid):
        self.connect(uid)
        challenge = self.send(uid, net.HELLO, 1)
        self.assertEqual(challenge[4], net.CHALLENGE)
        ticket = net.HEADER.unpack_from(challenge)[8]
        roster = self.send(uid, net.HELLO, 2, ticket)
        self.assertEqual(roster[4], net.ROSTER)
        return ticket, roster

    def test_discovery_and_expiry(self):
        self.connect(1)
        self.assertEqual(self.send(1, net.FIND, 1, m=0)[6], 0)
        self.service.expire(12)
        self.assertFalse(self.service.links)
        self.assertIsNone(self.send(1, net.FIND, 2, m=0, now=12))

    def test_wrong_identity_malformed_and_rate_limit(self):
        bad = self.probe(1, self.identity())
        addr = self.clients[1][0]
        for packet in (bad, bad[:-1], bad + bytes(1), b"ND80"+bytes(76)):
            self.assertIsNone(self.service.receive(packet, addr, 0))
        self.assertFalse(self.service.links)
        good = self.probe(1)
        for _ in range(32):
            self.assertIsNotNone(self.service.receive(good, addr, 1))
        self.assertIsNone(self.service.receive(good, addr, 1))
        self.assertIsNotNone(self.service.receive(good, addr, 2))

    def test_eight_clients_keys_migration_and_rotation(self):
        tickets = {}
        for uid in range(1, 9):
            tickets[uid], roster = self.join(uid)
        self.assertEqual(len(roster), 544)
        self.assertEqual(roster[304:-16], b"".join(self.clients[i][3] for i in range(1, 8)))
        self.assertEqual(self.send(1, net.STATE, 3, dest=2)[4], net.STATE)
        self.assertIsNone(self.send(1, net.STATE, 3, dest=2))
        self.send(1, net.LEAVE, 4, tickets[1])
        reply = self.send(2, net.HELLO, 5, tickets[2], flags=1)
        self.assertEqual(net.ENDPOINT.unpack_from(reply, 36)[0], 2)
        self.assertEqual(reply[6], 128 | 9)

    def test_relay_hides_endpoints(self):
        self.service.game.relay_only = True
        self.join(1)
        _, roster = self.join(2)
        self.assertEqual(len(roster), 128)
        self.assertEqual(net.ENDPOINT.unpack_from(roster, 36)[1:], (bytes(4), 0))
        self.assertEqual(self.send(2, net.STATE, 3, dest=1)[4], net.STATE)

    def test_legacy_room_is_separate(self):
        self.join(1)
        addr = ("127.0.0.1", 31002)
        head = net.HEADER.pack(net.MAGIC, net.FIND, 0, 0, 0, 1, 2, 0, 0)
        body = head.ljust(58, b"\0") + bytes((79, 0)) + (2).to_bytes(4, "big")
        reply = self.service.receive(net.sign(self.legacy, body), addr, 1)[0]
        self.assertEqual(reply[6], 0)
        self.assertEqual(self.send(1, net.FIND, 3, m=0)[6], 1)
        self.assertIsNone(self.service.receive(net.sign(self.legacy, b"NV80"+body[4:]), addr, 1))

    def test_udp(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as host, \
             socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            host.bind(("127.0.0.1", 0))
            client.settimeout(2)
            stop = threading.Event()
            thread = threading.Thread(target=net.serve, args=(host, self.service, stop))
            thread.start()
            try:
                packet = self.probe(1)
                client.sendto(packet, host.getsockname())
                data, addr = client.recvfrom(1024)
                self.assertEqual(addr, host.getsockname())
                self.assertEqual(data, net.sign(self.clients[1][2], b"NA80"+packet[4:64]))
            finally:
                stop.set()
                thread.join()

    def test_bundle_replaces_only_public_record(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            key = Path(d, "identity80.key")
            source, target = Path(d, "base.vpk"), Path(d, "bound.vpk")
            a, b = auto.load_identity(key), auto.load_identity(key)
            self.addCleanup(a.close)
            self.addCleanup(b.close)
            self.assertEqual(a.public, b.public)
            with zipfile.ZipFile(source, "w") as z:
                z.writestr("data/render.cfg", "auto_server80=1\n")
                z.writestr("sce_sys/param.sfo", b"00.80\0NERF00001\0")
                z.writestr("eboot.bin", b"test")
                z.writestr(auto.ASSET, bytes(42))
            ip = ipaddress.IPv4Address("192.0.2.1")
            auto.bundle(source, target, ip, 28777, a.public)
            with zipfile.ZipFile(target) as z:
                self.assertEqual(z.namelist().count(auto.ASSET), 1)
                self.assertEqual(auto.SEED.unpack(z.read(auto.ASSET)), (b"NS80", ip.packed, 28777, a.public))
                self.assertEqual(z.read("eboot.bin"), b"test")
                self.assertNotIn(key.read_bytes(), b"".join(z.read(n) for n in z.namelist()))
            with self.assertRaises(ValueError):
                auto.bundle(source, target, ip, 28777, b.public)


if __name__ == "__main__":
    unittest.main()
