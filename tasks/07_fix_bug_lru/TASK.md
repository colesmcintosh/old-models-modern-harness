# Task: fix the LRU cache

`lru.py` implements a least-recently-used cache, but eviction is wrong in some cases: an entry that was read recently can still be evicted.

Fix `LRUCache` so that:
- `get(key)` returns the value, or `-1` if the key is missing, and counts as a use of that key,
- `put(key, value)` inserts or updates, counts as a use, and evicts the least recently used entry when the cache is over capacity,
- updating an existing key does not change the cache size.

Keep the class name and method signatures. `python3 -m pytest -q` runs a couple of basic tests.
