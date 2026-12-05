from app.agent.nodes import _extract_claims, _remove_claims

report = """# Title
Intro sentence with a claim [1]. Another claim [2][3].
* **A:** Bullet claim one [1]. Bullet claim two [2].
## Limits
No citation here."""

claims = _extract_claims(report)
for c in claims:
    print(c["id"], (c["line"], c["sent"]), c["source_ids"], c["text"])

bad = {(c["line"], c["sent"]) for c in claims if "two" in c["text"] or "Another" in c["text"]}
print("\n--- after removing 'Another' and 'two' ---")
print(_remove_claims(report, bad))