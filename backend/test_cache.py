import time
from app.cache import TTLCache
from app.agent.graph import is_transient

c = TTLCache(max_items=2, ttl=0.2)
c.set("a", 1)
print(c.get("a"))                 # (True, 1)
c.set("b", 2); c.set("c", 3)
print(c.get("a"))                 # (False, None)  evicted, max_items=2
time.sleep(0.3)
print(c.get("c"))                 # (False, None)  expired

print(is_transient(Exception("429 RESOURCE_EXHAUSTED")))   # True
print(is_transient(ValueError("bad input")))               # False