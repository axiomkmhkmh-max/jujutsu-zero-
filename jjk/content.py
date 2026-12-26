"""Game-original content. Importing registers it; validate() checks and counts it."""
from .core import ENEMIES
from .stage2 import DUNGEONS, ITEMS

ITEMS.update({
    "needle": ("Binding Needle", "سوزن پیمان", "weapon", 140, {"atk": 5}),
    "fang": ("Curse Fang", "نیش نفرین", "weapon", 400, {"atk": 11}),
    "vest": ("Sutra Vest", "جلیقه سوترا", "armor", 260, {"df": 4}),
    "mantle": ("Barrier Mantle", "ردای حصار", "armor", 450, {"df": 5, "hp": 30}),
    "bead": ("Quiet Bead", "مهره خاموش", "charm", 90, {"hp": 15}),
    "seal": ("Ember Seal", "مهر اخگر", "charm", 320, {"ce": 30, "atk": 2}),
})
NEW = {
    "transit": ("The Hollow Transit", "گذرگاه تهی", [(90, 11), (140, 14)], 70, "needle"),
    "ossuary": ("The Nameless Ossuary", "استخوان‌خانه بی‌نام", [(140, 16), (180, 18), (260, 22)], 180, "vest"),
    "vows": ("Labyrinth of Silent Vows", "هزارتوی پیمان‌های خاموش", [(180, 19), (240, 22), (340, 25)], 260, "fang"),
}
DUNGEONS.update(NEW)
for k, (en, fa, floors, _, _) in NEW.items():
    for i, (hp, atk) in enumerate(floors):
        ENEMIES[f"d_{k}_{i}"] = (f"{en} {i + 1}/{len(floors)}", f"{fa} {i + 1}/{len(floors)}", hp, atk)

def validate():
    errors = []
    for label, table in (("item", ITEMS), ("dungeon", DUNGEONS)):
        for col in (0, 1):
            names = [v[col] for v in table.values()]
            errors += [f"duplicate {label} name: {n}" for n in set(names) if names.count(n) > 1]
    errors += [f"bad item: {k}" for k, v in ITEMS.items()
               if v[2] not in ("weapon", "armor", "charm") or v[3] <= 0 or not v[4]]
    errors += [f"bad dungeon: {k}" for k, v in DUNGEONS.items() if "_" in k or not v[2] or v[4] not in ITEMS]
    return {"items": len(ITEMS), "dungeons": len(DUNGEONS), "errors": errors}

if __name__ == "__main__":
    print(validate())
