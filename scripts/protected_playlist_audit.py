"""Read-only protected IPTV playlist and owner-defined master count audit.

This checks file existence, syntax, category counters and exact duplication.
It is not an approval or playback gate and never changes protected data.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
PROTECTED = ("CALISANLAR.m3u", "YENILER.m3u")
GROUP_COUNT = re.compile(r"^(.*?)\s+\((\d+)\)$")
ATTR = re.compile(r'([A-Za-z0-9_-]+)="([^"]*)"')


def group_base(group):
    match = GROUP_COUNT.fullmatch(group)
    return match.group(1).strip() if match else group.strip()


def parse_records(text):
    if not text.lstrip("\ufeff").startswith("#EXTM3U"):
        raise ValueError("Geçersiz M3U başlığı")
    records = []
    errors = []
    current = None
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.startswith("#EXTINF:"):
            if current is not None:
                errors.append(f"{current['line']}. satır: yayın adresi eksik")
            attrs = dict(ATTR.findall(line))
            current = {"line": lineno, "header": line, "group": attrs.get("group-title", ""),
                       "id": attrs.get("tvg-id", ""), "name": attrs.get("tvg-name", ""),
                       "directives": []}
        elif current is not None and line.strip():
            if line.startswith("#"):
                current["directives"].append(line)
            else:
                current["url"] = line.strip()
                records.append(current)
                current = None
    if current is not None:
        errors.append(f"{current['line']}. satır: yayın adresi eksik")
    return records, errors


def audit_master(text):
    records, errors = parse_records(text)
    counts = Counter(r["group"] for r in records)
    masters = [g for g in counts if group_base(g) in ("📺 HEPSİ", "HEPSİ")]
    backups = {g for g in counts if group_base(g) in ("📦 YEDEKLER", "YEDEKLER")}
    if len(masters) != 1:
        errors.append("Tam bir HEPSİ ana merkez kategorisi bulunmalı")
    identities = defaultdict(list)
    seen = set()
    duplicates = []
    for r in records:
        key = (r["group"], r["header"], tuple(r["directives"]), r["url"])
        if key in seen:
            duplicates.append({"group": r["group"], "line": r["line"]})
        seen.add(key)
        if r["group"] in masters:
            identities[r["url"]].append(r)
    # An approved promotion is a move, not a persistent pool duplicate.
    # Match the whole record except group-title (which changes on moves).
    def pool_key(record):
        header = re.sub(r'(?<=\s)group-title="[^"]*"', 'group-title=""',
                        record["header"], count=1)
        return (header, tuple(record["directives"]), record["url"])

    master_keys = {pool_key(r) for r in records if r["group"] in masters}
    pool_duplicates = [{"group": r["group"], "line": r["line"]}
                       for r in records if r["group"] in backups and pool_key(r) in master_keys]
    if pool_duplicates:
        errors.append(f"HEPSİ ve YEDEKLER arasında birebir tekrar: {len(pool_duplicates)}")
    for group, count in counts.items():
        match = GROUP_COUNT.fullmatch(group)
        if not match or int(match.group(2)) != count:
            errors.append(f"Kategori sayacı uyuşmuyor: {group or '(grupsuz)'}; gerçek {count}")
    if duplicates:
        errors.append(f"Aynı kategori içi birebir fazladan kayıt: {len(duplicates)}")
    missing = []
    review = []
    for r in records:
        if r["group"] in masters or r["group"] in backups:
            continue
        matches = identities.get(r["url"], [])
        if not matches:
            missing.append({"group": r["group"], "line": r["line"]})
            continue
        # URL equality alone is not proof of channel identity or that a
        # program selector is equivalent. A name/ID ambiguity is reported,
        # never solved by dropping or silently counting an existing entry.
        def identity_agrees(m):
            if m["directives"] != r["directives"]:
                return False
            if m["id"] and r["id"]:
                return m["id"] == r["id"]
            return bool(m["name"] and m["name"] == r["name"])
        if not any(identity_agrees(m) for m in matches):
            review.append({"group": r["group"], "line": r["line"]})
    if missing:
        errors.append(f"HEPSİ dışında aktif yayın adresi: {len(missing)}")
    return {
        "master_count": counts[masters[0]] if len(masters) == 1 else None,
        "category_counts": dict(counts),
        "total_category_records_not_master_count": len(records),
        "exact_duplicates": duplicates,
        "master_backup_exact_duplicates": pool_duplicates,
        "active_url_outside_master": missing,
        "identity_review": review,
        "errors": errors,
        "automatic_changes": False,
    }


def main():
    for name in PROTECTED:
        path = ROOT / name
        if not path.is_file():
            raise SystemExit(f"FAIL: protected playlist missing: {name}")
        with path.open("rb") as handle:
            header = handle.readline().strip()
        if not header.startswith(b"#EXTM3U"):
            raise SystemExit(f"FAIL: invalid M3U header: {name}")
        print(f"PASS: {name} exists and has M3U header (no changes made)")
    if not (ROOT / "AGENTS.md").is_file():
        raise SystemExit("FAIL: AGENTS.md protection policy missing")
    report = audit_master((ROOT / "CALISANLAR.m3u").read_text(encoding="utf-8-sig"))
    print("HEPSİ ana merkez kanal kayıt sayısı:", report["master_count"])
    print("Kategori sayaçları:", json.dumps(report["category_counts"], ensure_ascii=False))
    print("Kimlik incelemesi gereken farklı metadata kayıtları:", len(report["identity_review"]))
    for item in report["identity_review"]:
        print(f"İnceleme: {item['group']}, M3U satırı {item['line']}")
    if report["errors"]:
        raise SystemExit("FAIL: " + "; ".join(report["errors"]))
    print("PASS: kategori sayaçları ve HEPSİ adres kapsamı doğrulandı; liste değişmedi")


if __name__ == "__main__":
    main()
