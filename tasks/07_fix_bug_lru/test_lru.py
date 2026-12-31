from lru import LRUCache


def test_basic_eviction():
    c = LRUCache(2)
    c.put(1, 1)
    c.put(2, 2)
    c.put(3, 3)
    assert c.get(1) == -1
    assert c.get(3) == 3


def test_missing():
    assert LRUCache(1).get("x") == -1
