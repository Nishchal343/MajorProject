"""
Hashing utilities for document integrity verification.

Generates SHA-256 hashes of uploaded documents.
These hashes will later be stored on the blockchain (Phase 11).
"""

import hashlib


def compute_sha256(file_path: str) -> str:
    """
    Compute the SHA-256 hash of a file.

    Args:
        file_path: Absolute path to the file.

    Returns:
        Hex-encoded SHA-256 hash string.
    """
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(8192)
            if not chunk:
                break
            sha256.update(chunk)
    return sha256.hexdigest()


def compute_sha256_from_bytes(data: bytes) -> str:
    """
    Compute the SHA-256 hash from raw bytes.

    Args:
        data: Raw bytes.

    Returns:
        Hex-encoded SHA-256 hash string.
    """
    return hashlib.sha256(data).hexdigest()
