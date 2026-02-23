"""
Hospital Context for CareFlow AI.
Provides hospital-specific randomness for realistic simulation behavior.
"""

import hashlib
import random
import time
from typing import Dict

from app.domain.hospital_registry import get_all_hospitals, get_hospital_by_id

# Per-hospital call counter to ensure uniqueness even within same tick
_hospital_call_counter: Dict[str, int] = {}


def get_random_hospital() -> Dict:
    """Select a random hospital from all 25 hospitals."""
    hospitals = get_all_hospitals()
    return random.choice(hospitals)


def get_hospital_random(hospital_id: str) -> random.Random:
    """
    Create hospital-specific random generator.
    Uses stable hashlib seed + time bucket + call counter to ensure:
    - Each hospital has unique behavior
    - Behavior changes over time
    - RNG is never identical across hospitals
    - Multiple calls within same tick still differ
    
    IMPORTANT: Call this ONCE per patient generation and pass
    the returned rng instance to all helper functions.
    Do NOT call this again inside helpers.
    """
    # 2-second bucket matching generation frequency
    current_tick = int(time.time() // 2)
    
    # Increment per-hospital call counter for uniqueness within same tick
    key = f"{hospital_id}-{current_tick}"
    _hospital_call_counter[key] = _hospital_call_counter.get(key, 0) + 1
    call_num = _hospital_call_counter[key]
    
    # Clean old entries to prevent memory leak
    stale = [k for k in _hospital_call_counter if not k.endswith(str(current_tick))]
    for k in stale:
        del _hospital_call_counter[k]
    
    # Stable seed using hashlib (not Python's randomized hash())
    raw = f"{hospital_id}-{current_tick}-{call_num}"
    seed = int(hashlib.sha256(raw.encode()).hexdigest(), 16) % (10 ** 8)
    
    return random.Random(seed)
