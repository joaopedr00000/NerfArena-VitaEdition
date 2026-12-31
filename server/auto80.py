"""Automatic Vita discovery. One pinned host, LAN broadcast and WAN unicast."""
import argparse
import ctypes as ct
import ctypes.util
import hashlib
import hmac
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import struct
import zipfile
import nerf77 as net

PROBE = struct.Struct("!4sQ32s20s")
SEED = struct.Struct("!4s4sH32s")
ASSET = "data/discovery80.bin"


class Identity:
    """Use the OpenSSL 3 EVP API supplied with CPython on Windows or Linux."""
    def __init__(self, secret):
        if len(secret) != 32:
            raise ValueError("expected a 32-byte identity")
        if os.name == "nt":
            import _ssl
            directory = Path(_ssl.__file__).resolve().parent
            lib = next((directory / n for n in ("libcrypto-3-x64.dll", "libcrypto-3.dll")
                        if (directory / n).is_file()), None)
        else:
            lib = ct.util.find_library("crypto")
        if not lib:
            raise RuntimeError("OpenSSL 3 libcrypto required")
        self.lib = ct.CDLL(str(lib))
        ptr, size, buf = ct.c_void_p, ct.c_size_t, ct.c_char_p

        def fn(name, result, *args):
            call = getattr(self.lib, "EVP_PKEY_" + name)
            call.restype, call.argtypes = result, args
            return call

        new_private = fn("new_raw_private_key_ex", ptr, ptr, buf, buf, buf, size)
        self.new_public = fn("new_raw_public_key_ex", ptr, ptr, buf, buf, buf, size)
        public = fn("get_raw_public_key", ct.c_int, ptr, ptr, ct.POINTER(size))
        self.new_context = fn("CTX_new", ptr, ptr, ptr)
        self.init = fn("derive_init", ct.c_int, ptr)
        self.set_peer = fn("derive_set_peer", ct.c_int, ptr, ptr)
        self.derive = fn("derive", ct.c_int, ptr, ptr, ct.POINTER(size))
        self.free = fn("free", None, ptr)
        self.free_context = fn("CTX_free", None, ptr)
        self.key = new_private(None, b"X25519", None, secret, 32)
        out, length = ct.create_string_buffer(32), size(32)
        if not self.key or public(self.key, out, ct.byref(length)) != 1 or length.value != 32:
            self.close()
            raise RuntimeError("OpenSSL X25519 initialization failed")
        self.public = out.raw

    def close(self):
        if self.key:
            self.free(self.key)
            self.key = None

    def exchange(self, peer):
        if len(peer) != 32 or not self.key or peer == self.public:
            return None
        other = self.new_public(None, b"X25519", None, peer, 32)
        context = self.new_context(self.key, None)
        try:
            out, length = ct.create_string_buffer(32), ct.c_size_t(32)
            if (not other or not context or self.init(context) != 1 or
                    self.set_peer(context, other) != 1 or
                    self.derive(context, out, ct.byref(length)) != 1 or length.value != 32):
                return None
            return out.raw
        finally:
            if context:
                self.free_context(context)
            if other:
                self.free(other)

    def server_keys(self, client):
        shared = self.exchange(client)
        if not shared:
            return None
        # libsodium crypto_kx: first half is client RX, second is server RX.
        k = hashlib.blake2b(shared + client + self.public, digest_size=64).digest()
        return k[32:], k[:32]


def load_identity(path):
    if not path.exists():
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
            f.write(secrets.token_bytes(32))
    return Identity(path.read_bytes())


def bundle(source, target, ip, port, public):
    """Store only a public endpoint and public key in a copy of a B80 VPK."""
    if source.resolve() == target.resolve() or target.exists():
        raise ValueError("choose a new output filename")
    if ip.packed[0] == 0 or ip.is_multicast or ip.is_reserved or not 1024 <= port <= 65535:
        raise ValueError("invalid advertised IPv4 or UDP port")
    seed = SEED.pack(b"NS80", ip.packed, port, public)
    with zipfile.ZipFile(source) as src:
        if (b"auto_server80=1" not in src.read("data/render.cfg").splitlines() or
                b"00.80\0" not in src.read("sce_sys/param.sfo") or
                b"NERF00001\0" not in src.read("sce_sys/param.sfo") or
                not src.getinfo("eboot.bin").file_size):
            raise ValueError("a B80 VPK is required")
        if any(i.filename.lower().endswith(("online77.txt", "identity80.key")) for i in src.infolist()):
            raise ValueError("private files in input VPK")
        with zipfile.ZipFile(target, "x") as dest:
            for entry in src.infolist():
                if entry.filename != ASSET:
                    dest.writestr(entry, src.read(entry))
            dest.writestr(ASSET, seed)
    checksum = hashlib.sha256(target.read_bytes()).hexdigest()
    Path(str(target)+".sha256").write_text(f"{checksum}  {target.name}\n", encoding="ascii")
    print("Ready:", target.name, checksum)


class Automatic:
    """Authenticate each endpoint separately; keep legacy groups isolated."""
    def __init__(self, identity, rotation=None, relay_only=False, hard_bots=True, legacy=None):
        self.identity = identity
        self.game = net.Service(secrets.token_bytes(32), rotation, relay_only, hard_bots)
        self.legacy = net.Service(legacy, rotation, relay_only, hard_bots) if legacy else None
        self.links = {}
        self.bucket = -1
        self.rates = {}
        self.probes = 0

    def expire(self, now):
        self.game.expire(now)
        if self.legacy:
            self.legacy.expire(now)
        for k, link in list(self.links.items()):
            if now - link["seen"] >= 12:
                del self.links[k]

    def discover(self, packet, addr, now):
        if int(now) != self.bucket:
            self.bucket, self.rates, self.probes = int(now), {}, 0
        ip = addr[0]
        if self.probes >= 128 or self.rates.get(ip, 0) >= 32:
            return
        self.probes += 1
        self.rates[ip] = self.rates.get(ip, 0) + 1
        _, uid, public, _ = PROBE.unpack_from(packet)
        k = addr, uid
        if not uid or (len(self.links) >= 512 and k not in self.links):
            return
        current = self.links.get(k)
        if current and current["public"] != public:
            return
        keys = current["keys"] if current else self.identity.server_keys(public)
        if not keys or not hmac.compare_digest(packet, net.sign(keys[0], packet[:64])):
            return
        self.links[k] = dict(public=public, keys=keys, seen=now)
        return net.sign(keys[1], b"NA80" + packet[4:64]), addr

    def receive(self, packet, addr, now):
        if len(packet) != 80:
            return
        if packet[:4] == b"ND80":
            return self.discover(packet, addr, now)
        if packet[:4] == net.MAGIC and self.legacy:
            return self.legacy.receive(packet, addr, now)
        if packet[:4] != b"NV80":
            return
        # B80 clients always include the live extension in their heartbeat.
        if packet[4] == net.HELLO and packet[58] not in (79, 80, 81):
            return
        uid = net.HEADER.unpack_from(packet)[6]
        link = self.links.get((addr, uid))
        if (not link or now-link["seen"] >= 12 or
                not hmac.compare_digest(packet, net.sign(link["keys"][0], packet[:64]))):
            return
        link["seen"] = now
        local = net.sign(self.game.key, net.MAGIC + packet[4:64])
        response = self.game.receive(local, addr, now)
        if not response:
            return
        reply, dest = response
        _, kind, m, _, _, _, _, target, _ = net.HEADER.unpack_from(reply)
        recipient = self.links.get((dest, target))
        if not recipient:
            return
        body = b"NV80" + reply[4:-16]
        if kind == net.ROSTER and not self.game.relay_only:
            # Only public keys, in the authenticated membership order.
            for other, member in self.game.rooms[m].items():
                if other == target:
                    continue
                peer = self.links.get((member["addr"], other))
                if not peer:
                    return
                body += peer["public"]
        return net.sign(recipient["keys"][1], body), dest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--identity", type=Path, default=Path("identity80.key"))
    p.add_argument("--bind", default="127.0.0.1")
    p.add_argument("--port", type=int, default=28777)
    p.add_argument("--relay-only", action="store_true")
    p.add_argument("--bots", choices=("hard","classic"), default="hard")
    p.add_argument("--rotation")
    p.add_argument("--legacy", type=Path, help="also serve a separate B77-B79 private group")
    p.add_argument("--bundle", nargs=2, type=Path, metavar=("INPUT", "OUTPUT"))
    p.add_argument("--advertise", type=ipaddress.IPv4Address)
    args = p.parse_args()
    if not 1024 <= args.port <= 65535:
        p.error("expected UDP port 1024..65535")
    if bool(args.bundle) != bool(args.advertise):
        p.error("use --bundle and --advertise together")
    rotation = None
    if args.rotation:
        choices = {name.lower(): i for i, name in enumerate(net.MAPS) if i}
        rotation = [choices.get(s.strip().lower()) for s in args.rotation.split(",")]
        if None in rotation or len(rotation) != len(set(rotation)):
            p.error("choose distinct maps from " + ", ".join(net.MAPS[1:]))
    legacy = None
    if args.legacy:
        values = args.legacy.read_text(encoding="ascii").split()
        if len(values) != 3 or int(values[1]) != args.port or len(bytes.fromhex(values[2])) != 32:
            p.error("invalid legacy file or different UDP port")
        legacy = bytes.fromhex(values[2])
    identity = load_identity(args.identity)
    try:
        if args.bundle:
            bundle(*args.bundle, args.advertise, args.port, identity.public)
            return
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((args.bind, args.port))
            service = Automatic(identity, rotation, args.relay_only, args.bots=="hard", legacy)
            print(f"NV80 UDP {args.bind}:{args.port} relay_only={args.relay_only} bots={args.bots}", flush=True)
            net.serve(sock, service)
    except KeyboardInterrupt:
        pass
    finally:
        identity.close()


if __name__ == "__main__":
    main()
