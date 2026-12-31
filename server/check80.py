"""Check the advertised B80 server with the same public record as the Vita."""
import argparse
import hashlib
import hmac
import ipaddress
from pathlib import Path
import secrets
import socket
import zipfile

import auto80 as auto
import nerf77 as net


def check(public, target, port, broadcast=False, timeout=2):
    client = auto.Identity(secrets.token_bytes(32))
    try:
        shared = client.exchange(public)
        if not shared:
            raise ValueError("Invalid server public key")
        keys = hashlib.blake2b(shared + client.public + public, digest_size=64).digest()
        rx, tx = keys[:32], keys[32:]
        uid = secrets.randbits(64) or 1
        probe = auto.PROBE.pack(b"ND80", uid, client.public, secrets.token_bytes(20))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            if broadcast:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(net.sign(tx, probe), ("255.255.255.255" if broadcast else target, port))
            response, addr = sock.recvfrom(1024)
            if (addr[1] != port or (not broadcast and addr[0] != target) or
                    not hmac.compare_digest(response, net.sign(rx, b"NA80" + probe[4:]))):
                raise ValueError("Discovery response did not match the VPK")
            for seq, kind, m, reply in ((1, net.FIND, 0, net.OFFER),
                                        (2, net.HELLO, net.PLAZA, net.CHALLENGE)):
                head = net.HEADER.pack(b"NV80", kind, m, 0, 0, seq, uid, 0, 0)
                body = head.ljust(58, b"\0") + bytes((79, 0)) + (0x3ffffff).to_bytes(4, "big")
                sock.sendto(net.sign(tx, body), addr)
                data, sender = sock.recvfrom(1024)
                if (sender != addr or len(data) != 80 or
                        not hmac.compare_digest(data, net.sign(rx, data[:64]))):
                    raise ValueError("Invalid server reply")
                magic, k, room, _, _, sequence, src, dest, cookie = net.HEADER.unpack_from(data)
                if ((magic, k, room, sequence, src, dest) != (b"NV80", reply, m, seq, 0, uid)
                        or bool(cookie) != bool(m)):
                    raise ValueError("Unexpected reply contents")
    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vpk", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lan", action="store_true")
    mode.add_argument("--address", type=ipaddress.IPv4Address)
    args = parser.parse_args()
    with zipfile.ZipFile(args.vpk) as archive:
        magic, ip, port, public = auto.SEED.unpack(archive.read(auto.ASSET))
    if magic != b"NS80":
        parser.error("Invalid B80 public record")
    try:
        check(public, str(args.address or ipaddress.IPv4Address(ip)), port, args.lan)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Check failed: {exc}\n")
    print("Server verified: discovery, arena lookup and Plaza challenge passed.")
