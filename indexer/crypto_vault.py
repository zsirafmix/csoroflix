"""Pure-Python AES-256-CTR + HMAC-SHA256 vault compatible with webos-app/js/crypto.js (ES5)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from typing import Any, Dict, Tuple

# App bundle shared seed (protects shipped links/payloads against casual scraping/inspection)
_APP_SEED_PARTS = (
    "CSOROFLIX",
    "2026",
    "V1",
    "VAULT",
    "HU-STREAM-SHIELD",
)
DEFAULT_MASTER_SEED = "|".join(_APP_SEED_PARTS)
TOKEN_PREFIX = "CSRX1:"

# Standard FIPS-197 AES S-box & Rcon
_SBOX = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)


def _xtime(a: int) -> int:
    return ((a << 1) ^ 0x1B) & 0xFF if (a & 0x80) else (a << 1) & 0xFF


def _expand_key_256(key: bytes) -> list[int]:
    if len(key) != 32:
        raise ValueError("AES-256 key must be 32 bytes")
    w = [0] * 240
    for i in range(32):
        w[i] = key[i]
    bytes_generated = 32
    rcon_idx = 0
    while bytes_generated < 240:
        t0, t1, t2, t3 = w[bytes_generated - 4 : bytes_generated]
        if bytes_generated % 32 == 0:
            t0, t1, t2, t3 = (
                _SBOX[t1] ^ _RCON[rcon_idx],
                _SBOX[t2],
                _SBOX[t3],
                _SBOX[t0],
            )
            rcon_idx += 1
        elif bytes_generated % 32 == 16:
            t0, t1, t2, t3 = _SBOX[t0], _SBOX[t1], _SBOX[t2], _SBOX[t3]
        for b in (t0, t1, t2, t3):
            w[bytes_generated] = w[bytes_generated - 32] ^ b
            bytes_generated += 1
    return w


def _aes256_encrypt_block(block: bytes, round_keys: list[int]) -> bytes:
    s = list(block)

    def add_rk(off: int) -> None:
        for i in range(16):
            s[i] ^= round_keys[off + i]

    add_rk(0)
    for rnd in range(1, 15):
        for i in range(16):
            s[i] = _SBOX[s[i]]
        # ShiftRows (column-major state)
        s[1], s[5], s[9], s[13] = s[5], s[9], s[13], s[1]
        s[2], s[6], s[10], s[14] = s[10], s[14], s[2], s[6]
        s[3], s[7], s[11], s[15] = s[15], s[3], s[7], s[11]
        if rnd < 14:
            for col in range(0, 16, 4):
                a, b, c, d = s[col], s[col + 1], s[col + 2], s[col + 3]
                t = a ^ b ^ c ^ d
                s[col] = a ^ t ^ _xtime(a ^ b)
                s[col + 1] = b ^ t ^ _xtime(b ^ c)
                s[col + 2] = c ^ t ^ _xtime(c ^ d)
                s[col + 3] = d ^ t ^ _xtime(d ^ a)
        add_rk(rnd * 16)
    return bytes(s)


_RK_CACHE: Dict[bytes, Tuple[int, ...]] = {}
_KEY_CACHE: Dict[str, Tuple[bytes, bytes]] = {}


def _get_round_keys(key: bytes) -> Tuple[int, ...]:
    cached = _RK_CACHE.get(key)
    if cached is not None:
        return cached
    rk = tuple(_expand_key_256(key))
    _RK_CACHE[key] = rk
    return rk


def _derive_keys(seed: str = DEFAULT_MASTER_SEED) -> Tuple[bytes, bytes]:
    cached = _KEY_CACHE.get(seed)
    if cached is not None:
        return cached
    s_bytes = seed.encode("utf-8")
    k_enc = hashlib.sha256(b"CSOROFLIX_ENC|" + s_bytes).digest()
    k_mac = hashlib.sha256(b"CSOROFLIX_MAC|" + s_bytes).digest()
    _KEY_CACHE[seed] = (k_enc, k_mac)
    return k_enc, k_mac


def _ctr_xor(data: bytes, iv: bytes, k_enc: bytes) -> bytes:
    rk = _get_round_keys(k_enc)
    iv_int = int.from_bytes(iv, "big")
    out = bytearray(len(data))
    for off in range(0, len(data), 16):
        blk_idx = off // 16
        ctr_val = (iv_int + blk_idx) & ((1 << 128) - 1)
        ks = _aes256_encrypt_block(ctr_val.to_bytes(16, "big"), rk)
        end = min(16, len(data) - off)
        for j in range(end):
            out[off + j] = data[off + j] ^ ks[j]
    return bytes(out)


def encrypt_text(plaintext: str, seed: str = DEFAULT_MASTER_SEED) -> str:
    """Encrypt UTF-8 text into authenticated CSRX1 token."""
    k_enc, k_mac = _derive_keys(seed)
    iv = os.urandom(16)
    raw = (plaintext or "").encode("utf-8")
    ct = _ctr_xor(raw, iv, k_enc)
    tag = hmac.new(k_mac, iv + ct, hashlib.sha256).digest()
    return (
        f"{TOKEN_PREFIX}"
        f"{base64.b64encode(iv).decode('ascii')}:"
        f"{base64.b64encode(tag).decode('ascii')}:"
        f"{base64.b64encode(ct).decode('ascii')}"
    )


def decrypt_text(token: str, seed: str = DEFAULT_MASTER_SEED) -> str:
    """Verify HMAC-SHA256 and decrypt a CSRX1 token into UTF-8 plaintext."""
    if not token or not isinstance(token, str):
        return ""
    if not token.startswith(TOKEN_PREFIX):
        return token
    parts = token[len(TOKEN_PREFIX) :].split(":")
    if len(parts) != 3:
        raise ValueError("Invalid CSRX1 token structure")
    iv = base64.b64decode(parts[0])
    tag = base64.b64decode(parts[1])
    ct = base64.b64decode(parts[2])
    k_enc, k_mac = _derive_keys(seed)
    expected = hmac.new(k_mac, iv + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("CSRX1 HMAC verification failed")
    return _ctr_xor(ct, iv, k_enc).decode("utf-8")


def encrypt_json(payload: Any, seed: str = DEFAULT_MASTER_SEED) -> str:
    return encrypt_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), seed=seed)


def decrypt_json(token: str, seed: str = DEFAULT_MASTER_SEED) -> Any:
    return json.loads(decrypt_text(token, seed=seed))


def seal_movie_detail(detail: Dict[str, Any], seed: str = DEFAULT_MASTER_SEED) -> Dict[str, Any]:
    """Return movie detail JSON with all links and sensitive payload sealed in enc_payload."""
    out = dict(detail)
    secret_part = {
        "sources": out.pop("sources", []),
        "poster_url": out.pop("poster_url", ""),
        "poster_large_url": out.pop("poster_large_url", ""),
        "backdrop_url": out.pop("backdrop_url", ""),
        "overview": out.get("overview", ""),
        "cast": out.get("cast", []),
        "director": out.get("director", ""),
    }
    out["enc_payload"] = encrypt_json(secret_part, seed=seed)
    # Remove plaintext URL fields from detail JSON
    if "similar_movies" in out and isinstance(out["similar_movies"], list):
        out["similar_movies"] = [seal_movie_card(c, seed=seed) for c in out["similar_movies"]]
    return out


def seal_movie_card(card: Dict[str, Any], seed: str = DEFAULT_MASTER_SEED) -> Dict[str, Any]:
    """Seal poster/backdrop URLs inside compact movie cards so no raw remote links sit in plaintext."""
    out = dict(card)
    link_part = {
        "poster_url": out.pop("poster_url", ""),
        "backdrop_url": out.pop("backdrop_url", ""),
    }
    if any(link_part.values()):
        out["enc_links"] = encrypt_json(link_part, seed=seed)
    return out
