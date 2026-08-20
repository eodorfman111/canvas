"""Generate a VAPID key pair for web push.

Usage: ``python -m app.vapid_keys`` and copy the values into your .env.
"""

import base64

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def generate() -> tuple[str, str]:
    """Returns (public_key, private_key) as base64url strings."""
    key = ec.generate_private_key(ec.SECP256R1())
    private_bytes = key.private_numbers().private_value.to_bytes(32, "big")
    public_bytes = key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return _b64(public_bytes), _b64(private_bytes)


if __name__ == "__main__":
    public_key, private_key = generate()
    print(f"VAPID_PUBLIC_KEY={public_key}")
    print(f"VAPID_PRIVATE_KEY={private_key}")
