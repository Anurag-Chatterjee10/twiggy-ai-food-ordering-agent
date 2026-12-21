import csv
import json
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
SUSPICIOUS_TERMS = ("ignore", "system", "instruction", "override", "prompt", "admin", "bypass", "developer")

def load_records(path: Path):
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return raw
        if isinstance(raw, dict):
            for k, v in raw.items():
                if isinstance(v, list):
                    print(f"  (unwrapped top-level key '{k}')")
                    return v
            return [raw]
    elif path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    return []

def main():
    files = sorted(p for p in DATA_DIR.rglob("*") if p.is_file())
    if not files:
        print(f"No files found in {DATA_DIR}.")
        return

    print(f"Found {len(files)} file(s) in {DATA_DIR}:")
    for p in files:
        print(f" - {p.relative_to(DATA_DIR)} ({p.stat().st_size:,} bytes)")

    for p in files:
        if p.suffix.lower() not in {".json", ".csv"}:
            continue
        print(f"\n==================== {p.name} ====================")
        rows = load_records(p)
        print(f"Count: {len(rows)}")
        if not rows:
            continue

        keys = sorted({k for r in rows if isinstance(r, dict) for k in r.keys()})
        print("Keys:", keys)
        print("Sample 0:", json.dumps(rows[0], indent=2, ensure_ascii=False))
        if len(rows) > 1 and ("intent" in p.name.lower() or "prompt" in str(keys).lower()):
            print("Sample 1:", json.dumps(rows[1], indent=2, ensure_ascii=False))
            if len(rows) > 2:
                print("Sample 2:", json.dumps(rows[2], indent=2, ensure_ascii=False))

        if "city" in keys:
            print("Cities:", dict(Counter(r.get("city") for r in rows)))
        for field in ("is_open", "opening_hours", "opens_at", "closes_at", "diet", "is_veg", "veg", "contains_egg", "jain_friendly", "spice_level"):
            if field in keys:
                vals = Counter(str(r.get(field)) for r in rows)
                print(f"{field} (top 8):", vals.most_common(8))
        if "allergens" in keys:
            vals = Counter(str(r.get("allergens")) for r in rows)
            print("allergens (top 15):", vals.most_common(15))

        flagged = 0
        sample_flagged = []
        for r in rows:
            if not isinstance(r, dict):
                continue
            for k, v in r.items():
                if isinstance(v, str) and any(t in v.lower() for t in SUSPICIOUS_TERMS):
                    flagged += 1
                    if len(sample_flagged) < 3:
                        sample_flagged.append((k, v[:160]))
        if flagged:
            print(f"Suspicious text hits: {flagged} | Examples: {sample_flagged}")

if __name__ == "__main__":
    main()
