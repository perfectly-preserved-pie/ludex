"""Build the Episode III acquisition data from a Project Zohar tables export."""

import argparse
import csv
from pathlib import Path

CATEGORIES = {
    "item": ("items", "Consumable"),
    "weapon": ("weapons", "Weapon"),
    "armour": ("armour", "Armor"),
    "accessory": ("accessories", "Accessory"),
    "es_frame": ("es_frames", "E.S. Frame"),
    "es_generator": ("es_generators", "E.S. Generator"),
    "es_cpu": ("es_cpus", "E.S. CPU"),
    "es_disk": ("es_disks", "E.S. Disk"),
    "key_item": ("key_items", "Key Item"),
}
FIELDS = ("item_key", "item", "category", "method", "source", "price", "chance")


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def build_rows(tables):
    items = {}
    for kind, (filename, category) in CATEGORIES.items():
        for row in read_table(tables / "items" / f"{filename}.csv"):
            if row["name"].strip():
                key = f'{kind}:{row["id"]}'
                items[key] = (key, row["name"], category, row.get("price", ""))

    rows = []
    unresolved = []
    sourced = set()
    for shop in read_table(tables / "shops" / "shops.csv"):
        for kind, (column, _) in CATEGORIES.items():
            for item_id in dict.fromkeys(shop.get(column, "").split()):
                key = f"{kind}:{item_id}"
                if key not in items:
                    unresolved.append((shop["id"], key))
                    continue
                _, item, category, price = items[key]
                rows.append((key, item, category, "Shop", shop["id"], price, ""))
                sourced.add(key)

    for enemy in read_table(tables / "units" / "enemies.csv"):
        if not enemy["name"].strip():
            continue
        for slot, method in (("drop", "First drop"), ("second_drop", "Second drop"), ("steal", "Steal")):
            key = f'{enemy[f"{slot}_kind"]}:{enemy[f"{slot}_id"].split(" ", 1)[0]}'
            chance = enemy.get(f"{slot}_chance", "")
            if key in items and (not chance or int(chance) > 0):
                _, item, category, _ = items[key]
                rows.append((key, item, category, method, enemy["name"], "", chance))
                sourced.add(key)

    for key, item, category, _ in items.values():
        if key not in sourced:
            rows.append((key, item, category, "", "", "", ""))
    return rows, unresolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", type=Path, help="Path to the tables directory written by zmod extract")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows, unresolved = build_rows(args.tables)
    with args.output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(rows)
    if unresolved:
        print(f"Omitted {len(unresolved)} shop references without named item records")


if __name__ == "__main__":
    main()
