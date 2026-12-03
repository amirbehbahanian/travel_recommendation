"""Deterministic randomness: the same key always yields the same random stream.

Prices must be reproducible so eval runs are comparable. Set PRICE_SEED to get a
different (but still reproducible) price world.
"""

import hashlib
import os
import random


def rng_for(*parts: object) -> random.Random:
    """A random.Random seeded from the given parts plus the global PRICE_SEED."""
    seed_text = "|".join([os.getenv("PRICE_SEED", "0"), *map(str, parts)])
    digest = hashlib.sha256(seed_text.encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))
