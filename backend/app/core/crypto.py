"""Application-layer encryption for personal data (AES-256-GCM).

Encrypted values are stored as bytes: 12-byte nonce + ciphertext + tag.
Lookup hashes (HMAC-SHA256 with a pepper) let the site find an email or phone
without storing it in clear text.
"""
import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings


def _key(hex_key: str) -> bytes:
    key = bytes.fromhex(hex_key)
    if len(key) != 32:
        raise ValueError("Encryption keys must be 32 bytes (64 hex characters).")
    return key


def encrypt(plaintext: str | bytes, hex_key: str | None = None) -> bytes:
    data = plaintext.encode() if isinstance(plaintext, str) else plaintext
    nonce = os.urandom(12)
    aes = AESGCM(_key(hex_key or get_settings().pii_encryption_key))
    return nonce + aes.encrypt(nonce, data, None)


def decrypt(blob: bytes, hex_key: str | None = None) -> bytes:
    aes = AESGCM(_key(hex_key or get_settings().pii_encryption_key))
    return aes.decrypt(blob[:12], blob[12:], None)


def lookup_hash(value: str) -> str:
    """Stable, non-reversible hash for finding a record by email or phone."""
    normalized = value.strip().lower()
    pepper = get_settings().lookup_hash_pepper.encode()
    return hmac.new(pepper, normalized.encode(), hashlib.sha256).hexdigest()


def new_folder_key() -> bytes:
    """A fresh 32-byte key for one user's folder."""
    return AESGCM.generate_key(bit_length=256)


def wrap_folder_key(folder_key: bytes) -> bytes:
    return encrypt(folder_key, get_settings().folder_master_key)


def unwrap_folder_key(wrapped: bytes) -> bytes:
    return decrypt(wrapped, get_settings().folder_master_key)
