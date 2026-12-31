"""Private B77 UDP rendezvous, host election, rotation and fallback relay."""
import argparse
import hmac
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import struct
import time

HEADER = struct.Struct("!4sBBBBIQQQ")
ENDPOINT = struct.Struct("!Q4sH")
HELLO, CHALLENGE, ROSTER, PROBE, ACK, STATE, LEAVE = range(1, 8)
MAGIC = b"NV77"
NAMES = ("Sequoia", "Orbital", "Barracuda", "Asteroid", "Sky", "Luna")
MAPS = (["", "PM-Amateur"] + ["PM-" + n for n in NAMES] + ["PM-Champion"]
        + [mode + n for mode in ("AR-", "SH-") for n in NAMES]
        + ["PMX-Orbital", "PMX-Asteroid", "PMX-Luna", "PMX2-Luna"])
DEFAULT = [1, 9, 15, 2, 10, 16, 3, 11, 17, 4, 12, 18, 5, 13, 6, 19, 7, 14, 8, 20]
TIMEOUT = 4.0


def sign(key, body):
    return body + hmac.digest(key, body, "sha256")[:16]


class Service:
    def __init__(self, key, rotation=None, relay_only=False):
        self.key = key
        self.secret = secrets.token_bytes(32)
        self.rooms = {}
        self.next_map = {}
        self.rotation = rotation
        self.relay_only = relay_only
        self.limit = {}

    def cookie(self, addr, map_id, player, bucket):
        raw = socket.inet_aton(addr[0]) + struct.pack("!HBQq", addr[1], map_id, player, bucket)
        return int.from_bytes(hmac.digest(self.secret, raw, "sha256")[:8], "big") or 1

    def expire(self, now):
        for m, room in list(self.rooms.items()):
            for uid, client in list(room.items()):
                if now - client["seen"] >= TIMEOUT:
                    del room[uid]
            if not room:
                del self.rooms[m]
                self.next_map.pop(m, None)

    def choose(self, m, room):
        rotation = self.rotation or DEFAULT
        start = rotation.index(m) + 1 if m in rotation else 0
        for target in rotation[start:] + rotation[:start]:
            if target != m and all(c["maps"] & (1 << target) for c in room.values()):
                return target
        return 0

    def receive(self, packet, addr, now):
        """Return at most one (datagram, endpoint); state is never broadcast."""
        if len(packet) != 80 or packet[:4] != MAGIC:
            return
        if not hmac.compare_digest(sign(self.key, packet[:64])[64:], packet[64:]):
            return
        _, kind, m, flags, reserved, seq, uid, target, cookie = HEADER.unpack_from(packet)
        if (not uid or not seq or not 1 <= m < len(MAPS) or reserved or
                (self.rotation and m not in self.rotation)):
            return
        bucket = int(now)
        last, count = self.limit.get(addr, (-1, 0))
        if last != bucket:
            count = 0
        if count >= 180:
            return
        if len(self.limit) >= 512:
            self.limit = {a: v for a, v in self.limit.items() if v[0] == bucket}
            if len(self.limit) >= 512 and addr not in self.limit:
                return
        self.limit[addr] = (bucket, count + 1)
        room = self.rooms.get(m, {})
        client = room.get(uid)
        if client and (client["addr"] != addr or now - client["seen"] >= TIMEOUT):
            return
        if kind == HELLO:
            if target or flags > 1:
                return
            installed = int.from_bytes(packet[60:64], "big")
            if not installed & (1 << m):
                return
            if client and (not cookie or cookie != client["cookie"]):
                # A lost roster or a resumed console needs the original ticket.
                token = client["cookie"]
            elif not client and cookie not in (self.cookie(addr, m, uid, bucket // 30),
                                                self.cookie(addr, m, uid, bucket // 30 - 1)):
                token = self.cookie(addr, m, uid, bucket // 30)
            else:
                token = 0
            if token:
                body = HEADER.pack(MAGIC, CHALLENGE, m, 0, 0, seq, 0, uid, token)
                return sign(self.key, body.ljust(64, b"\0")), addr
            if not client:
                if len(room) >= 8 or m in self.next_map or any(c["addr"] == addr for c in room.values()):
                    return
                self.rooms[m] = room
                client = room[uid] = dict(addr=addr, cookie=cookie, control=0, sent={}, maps=installed)
            if seq <= client["control"]:
                return
            client.update(control=seq, seen=now)
            if flags and uid == next(iter(room)) and m not in self.next_map:
                choice = self.choose(m, room)
                if choice:
                    self.next_map[m] = choice
            body = HEADER.pack(MAGIC, ROSTER, m, self.next_map.get(m, 0), len(room), seq, 0, uid, cookie)
            for other, member in room.items():
                ip, port = member["addr"]
                if self.relay_only:
                    ip, port = "0.0.0.0", 0
                body += ENDPOINT.pack(other, socket.inet_aton(ip), port)
            return sign(self.key, body), addr
        if not client:
            return
        if kind == LEAVE and cookie == client["cookie"] and seq > client["control"]:
            del room[uid]
            self.expire(now)
        elif kind == STATE and target in room and target != uid and not cookie:
            dest = room[target]
            if now - dest["seen"] >= TIMEOUT or seq <= client["sent"].get(target, 0):
                return
            client["sent"][target] = seq
            return packet, dest["addr"]


def serve(sock, service, stop=None):
    sock.settimeout(0.25)
    cleanup = 0
    while stop is None or not stop.is_set():
        now = time.monotonic()
        if now >= cleanup:
            service.expire(now)
            cleanup = now + 0.25
        try:
            packet, addr = sock.recvfrom(2048)
            result = service.receive(packet, addr, time.monotonic())
            if result:
                sock.sendto(*result)
        except (socket.timeout, ConnectionResetError, ConnectionRefusedError):
            continue
        except OSError as error:
            # WSAEMSGSIZE for oversized datagrams, transient routing errors.
            if getattr(error, "winerror", None) != 10040 and error.errno not in (101, 113, 10051, 10065):
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("online77.txt"))
    parser.add_argument("--init", metavar="IPV4", help="create a shared private group file, then exit")
    parser.add_argument("--port", type=int, default=28777, help="UDP port for --init")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--rotation", help="comma-separated map names; also restricts admission")
    parser.add_argument("--relay-only", action="store_true", help="hide peer endpoints from other clients")
    args = parser.parse_args()
    if args.init:
        ip = ipaddress.IPv4Address(args.init)
        if ip.is_unspecified or ip.is_multicast or ip.is_reserved or not 1024 <= args.port <= 65535:
            parser.error("expected a reachable unicast IPv4 address and UDP port 1024..65535")
        with os.fdopen(os.open(args.config, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            f.write(f"{ip} {args.port} {secrets.token_hex(32)}\n")
        print("Created private client file:", args.config)
        return
    try:
        host, port, secret = args.config.read_text(encoding="ascii").split()
        ipaddress.IPv4Address(host)
        port, key = int(port), bytes.fromhex(secret)
        if len(key) != 32 or not 1024 <= port <= 65535:
            raise ValueError()
    except (ValueError, OSError):
        parser.error("missing or invalid configuration; use --init first")
    rotation = None
    if args.rotation:
        try:
            rotation = [next(i for i, name in enumerate(MAPS) if i and name.lower() == s.strip().lower())
                        for s in args.rotation.split(",")]
        except StopIteration:
            parser.error("unknown map: choose from " + ", ".join(MAPS[1:]))
        if len(rotation) != len(set(rotation)):
            parser.error("use each map only once")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((args.bind, port))
        print(f"NV77 UDP {args.bind}:{port} relay_only={args.relay_only}", flush=True)
        try:
            serve(sock, Service(key, rotation, args.relay_only))
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
