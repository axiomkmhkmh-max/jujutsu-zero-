"""Builds the game content from canon.py and registers it into the shared tables.

Deterministic: the same keys come out on every start, so saved inventories stay valid.
Only append to the lists below; inserting in the middle renames existing items."""
from . import content, pack1  # noqa: F401  (the older items and dungeons keep their keys)
from .canon import CURSES, PLACES, SORCERERS, TECHNIQUES as CANON_TECH, TOOLS, rows
from .combat import EFFECT
from .core import ENEMIES, TECHNIQUES
from .gacha import TECH_ODDS
from .market import EVENTS
from .stage2 import DUNGEONS, ITEMS

TOTAL_ITEMS, TOTAL_DUNGEONS, TOTAL_EVENTS = 2000, 520, 520
# rarity 0..4
RARITY = [("Common", "معمولی", "▫️"), ("Rare", "کمیاب", "🔷"), ("Epic", "حماسی", "🔮"),
          ("Legendary", "افسانه‌ای", "👑"), ("Special Grade", "درجه ویژه", "☠️")]
PRICE = [120, 350, 900, 2400, 6000]
GRADE = [("Grade 4", "درجه ۴"), ("Grade 3", "درجه ۳"), ("Grade 2", "درجه ۲"), ("Grade 1", "درجه ۱"),
         ("Special Grade", "درجه ویژه")]
CURSE_STATS = [(60, 9), (120, 15), (230, 24), (360, 33), (560, 44)]  # hp, atk per grade

SLOTS = ("weapon", "armor", "charm", "food", "material", "scroll")
RARITY_OF = {}  # item key -> rarity
TEACHES = {}    # scroll item key -> technique key
CURSE_KEYS, SORCERER_KEYS, TECH_KEYS = [], {}, []


def bonus_for(slot, r):
    n = r + 1
    return {"weapon": {"atk": 4 * n + r * r}, "armor": {"df": 1 + r * 2, "hp": 12 * n},
            "charm": {"ce": 8 * n, "atk": n}, "food": {"energy": 10 * n}, "material": {"xp": 15 * n * n},
            "scroll": {"tech": n}}[slot]


def _add(key, en, fa, slot, rarity):
    ITEMS[key] = (en, fa, slot, PRICE[rarity], bonus_for(slot, rarity))
    RARITY_OF[key] = rarity


def build_techniques():
    known = {v[0]: k for k, v in TECHNIQUES.items()}
    for i, (en, fa, grade, effect) in enumerate(rows(CANON_TECH)):
        g = int(grade)
        key = known.get(en)
        if not key:  # weight 0: registration odds stay as they were; these are learned from scrolls
            key = f"t{i:03}"
            TECHNIQUES[key] = (en, fa, 0, 20 + 5 * g, 15 + 5 * g, 1 + g // 2)
            EFFECT[key] = effect
        TECH_KEYS.append((key, g))


def build_creatures():
    for i, (en, fa, grade) in enumerate(rows(CURSES)):
        hp, atk = CURSE_STATS[int(grade)]
        key = f"c{i:03}"
        ENEMIES[key] = (en, fa, hp + i % 7 * 3, atk + i % 3)
        CURSE_KEYS.append((key, int(grade)))
    for i, (en, fa, grade) in enumerate(rows(SORCERERS)):
        SORCERER_KEYS[f"s{i:03}"] = (en, fa, int(grade))


def item_specs():
    """(key, en, fa, slot, rarity) in a fixed order."""
    out = []
    for i, (key, g) in enumerate(TECH_KEYS):
        en, fa = TECHNIQUES[key][:2]
        out.append((f"sc{i:03}", f"Scroll: {en}", f"طومار {fa}", "scroll", g))
    for i, (en, fa, slot) in enumerate(rows(TOOLS)):
        for j, (pe, pf, r) in enumerate([("Shard of", "تکه‌ای از", 0), ("Replica", "بدلِ", 1), ("Sealed", "مهرشده‌ی", 2),
                                         ("Awakened", "بیدارشده‌ی", 3), ("", "", 4)]):
            out.append((f"tl{i:02}{j}", f"{pe} {en}".strip(), f"{pf} {fa}".strip(), slot, r))
    for i, (en, fa, grade) in enumerate(rows(SORCERERS)):
        g = int(grade)
        for j, (ke, kf, slot, up) in enumerate([("Blade", "تیغه", "weapon", 0), ("Gauntlets", "دستکش رزم", "weapon", -1),
                                                ("Mantle", "ردا", "armor", 0), ("Boots", "چکمه", "armor", -1),
                                                ("Talisman", "طلسم", "charm", 0), ("Ring", "انگشتر", "charm", -1),
                                                ("Bento", "بنتوی", "food", -2)]):
            out.append((f"sr{i:03}{j}", f"{en}'s {ke}", f"{kf} {fa}", slot, max(0, min(4, g + up))))
    for i, (en, fa, grade) in enumerate(rows(CURSES)):
        g = int(grade)
        for j, (ke, kf, slot, up) in enumerate([("Fang", "نیش", "weapon", 0), ("Claw", "چنگال", "weapon", -1),
                                                ("Hide", "پوست", "armor", 0), ("Carapace", "کاسه زره", "armor", -1),
                                                ("Eye", "چشم", "charm", 0), ("Core", "هسته", "material", 0),
                                                ("Residue", "پسماند", "material", -2)]):
            out.append((f"cr{i:03}{j}", f"{ke} of {en}", f"{kf} {fa}", slot, max(0, min(4, g + up))))
    kinds = [("Katana", "کاتانا", "weapon"), ("Dagger", "خنجر", "weapon"), ("Spear", "نیزه", "weapon"),
             ("Club", "گرز", "weapon"), ("Axe", "تبر", "weapon"), ("Bow", "کمان", "weapon"),
             ("Uniform", "یونیفرم", "armor"), ("Gloves", "دستکش", "armor"), ("Coat", "پالتو", "armor"),
             ("Mask", "نقاب", "armor"), ("Seal", "مهر", "charm"), ("Bead", "مهره", "charm"),
             ("Ofuda", "افودا", "charm"), ("Onigiri", "اونیگیری", "food"), ("Ramen", "رامن", "food"),
             ("Kikufuku", "کیکوفوکو", "food")]
    marks = [("Rusted", "زنگ‌زده", 0), ("Apprentice", "کارآموز", 0), ("Warded", "محافظت‌شده", 1),
             ("Cursed", "نفرینی", 1), ("Barrier-Forged", "حصارساز", 2), ("Vengeful", "انتقام‌جو", 2),
             ("Ancient", "کهن", 3), ("Heian", "هیانی", 3), ("Black Flash", "برق سیاه", 4), ("Domain", "قلمرو", 4),
             ("Cracked", "ترک‌خورده", 0), ("Field", "میدانی", 0), ("Blessed", "متبرک", 1), ("Night-Parade", "رژه شب", 1),
             ("Veiled", "پرده‌پوش", 2), ("Blood-Bound", "خون‌پیمان", 2), ("Shadow", "سایه", 2), ("Reversal", "معکوس", 3),
             ("Colony", "کلونی", 3), ("Hollow-Purple", "بنفش تهی", 4), ("Malevolent", "شرارت", 4), ("Infinite", "بی‌کران", 4),
             ("Training", "تمرینی", 0), ("Talisman-Wrapped", "طلسم‌پیچ", 1), ("Soul-Carved", "روح‌تراش", 2),
             ("Culling", "بازی کشتار", 2), ("Star-Vessel", "ظرف ستاره", 3), ("Tengen", "تنگن", 3),
             ("Six-Eyed", "شش‌چشم", 4), ("King's", "شاه نفرین", 4)]
    for j, (me, mf, r) in enumerate(marks):
        for i, (ke, kf, slot) in enumerate(kinds):
            out.append((f"gn{i:02}{j}", f"{me} {ke}", f"{kf} {mf}", slot, r))
    return out


def build_items():
    for key in list(ITEMS):
        RARITY_OF.setdefault(key, min(3, sum(ITEMS[key][3] >= x for x in (200, 420, 650))))
    taken = {0: {v[0] for v in ITEMS.values()}, 1: {v[1] for v in ITEMS.values()}}
    for key, en, fa, slot, rarity in item_specs():
        if len(ITEMS) >= TOTAL_ITEMS:
            break
        if key in ITEMS or en in taken[0] or fa in taken[1]:
            continue
        _add(key, en, fa, slot, rarity)
        taken[0].add(en)
        taken[1].add(fa)
        if slot == "scroll":
            TEACHES[key] = TECH_KEYS[int(key[2:])][0]


def build_dungeons():
    motifs = [("Night Veil", "پرده شب"), ("Cursed Womb", "زهدان نفرین"), ("Sealed Gate", "دروازه مهرشده"),
              ("Black Rain", "باران سیاه"), ("Shadow Nest", "لانه سایه"), ("Blood Vow", "پیمان خون"),
              ("Broken Barrier", "حصار شکسته"), ("Hollow Parade", "رژه تهی"), ("Finger Hunt", "شکار انگشت"),
              ("Domain Scar", "زخم قلمرو"), ("Silent Ritual", "آیین خاموش"), ("Last Stand", "آخرین ایستادگی"),
              ("Red Moon", "ماه سرخ"), ("Grave Echo", "پژواک گور"), ("Soul Maze", "هزارتوی روح"),
              ("Iron Oath", "سوگند آهنین"), ("Ash Storm", "توفان خاکستر"), ("Deep Abyss", "ژرفنای تاریک")]
    pool = {g: [k for k, x in CURSE_KEYS if x == g] for g in range(5)}
    drops = {r: [k for k, x in RARITY_OF.items() if x == r and ITEMS[k][2] != "scroll"] for r in range(5)}
    places = rows(PLACES)
    for n in range(TOTAL_DUNGEONS):
        place, motif = places[n % len(places)], motifs[n // len(places) % len(motifs)]
        g = n * 5 // TOTAL_DUNGEONS
        count, floors = 3 + n % 3, []
        for i in range(count):
            foe = pool[g][(n + i * 7) % len(pool[g])]
            hp, atk = ENEMIES[foe][2:4]
            floors.append((hp + i * 20 + n % 40, atk + i))
        key = f"x{n:03}"
        DUNGEONS[key] = (f"{place[0]}: {motif[0]}", f"{motif[1]} {place[1]}", floors,
                         60 * (g + 1) * count, drops[g][(n * 13) % len(drops[g])])
        for i, (hp, atk) in enumerate(floors):
            foe = pool[g][(n + i * 7) % len(pool[g])]
            ENEMIES[f"d_{key}_{i}"] = (f"{ENEMIES[foe][0]} {i + 1}/{count}", f"{ENEMIES[foe][1]} {i + 1}/{count}", hp, atk)


def build_events():
    """Named incidents: they happen while exploring and rotate as the daily world event."""
    kinds = [("Outbreak", "طغیان نفرین در", "wins", 3), ("Night Parade", "رژه شبانه در", "wins", 6),
             ("Finger Sighting", "ردّ انگشت سوکونا در", "damage", 200), ("Curse User Ambush", "کمین نفرین‌کاران در", "wins", 4),
             ("Barrier Collapse", "فروپاشی حصار در", "damage", 350), ("Vanishing Case", "پرونده ناپدیدشدگان", "wins", 2),
             ("Culling Round", "دور بازی کشتار در", "wins", 8), ("Residual Traces", "پسماند انرژی در", "wins", 3),
             ("Domain Clash", "نبرد قلمروها در", "damage", 600), ("Sorcerer Rescue", "نجات جادوگر در", "wins", 4),
             ("Cursed Womb Alarm", "هشدار زهدان نفرینی در", "damage", 450), ("Black Flash Trial", "آزمون برق سیاه در", "wins", 5),
             ("Sealing Mission", "مأموریت مهرکردن در", "damage", 300), ("Exchange Match", "مسابقه دوستانه در", "wins", 5),
             ("Midnight Patrol", "گشت نیمه‌شب در", "wins", 2), ("Special Grade Alert", "هشدار درجه ویژه در", "damage", 800),
             ("Tool Heist", "سرقت ابزار نفرینی در", "wins", 4), ("Veil Descent", "فرود پرده بر", "damage", 250)]
    places = rows(PLACES)
    for n in range(TOTAL_EVENTS - len(EVENTS)):
        kind, place = kinds[n // len(places)], places[n % len(places)]
        EVENTS.append((f"{place[0]} {kind[0]}", f"{kind[1]} {place[1]}", kind[2], kind[3],
                       kind[3] * (40 if kind[2] == "wins" else 1)))


def _install():
    build_techniques()
    build_creatures()
    build_items()
    build_dungeons()
    build_events()


_install()


def summary():
    return {"items": len(ITEMS), "curses": len(CURSE_KEYS), "sorcerers": len(SORCERER_KEYS), "techniques": len(TECH_KEYS),
            "dungeons": len(DUNGEONS), "events": len(EVENTS)}


def validate():
    errors = []
    for label, table in (("item", ITEMS), ("dungeon", DUNGEONS)):
        for col in (0, 1):
            seen, dup = set(), set()
            for v in table.values():
                (dup if v[col] in seen else seen).add(v[col])
            errors += [f"duplicate {label}: {x}" for x in dup]
    for col in (0, 1):
        names = [e[col] for e in EVENTS]
        errors += [f"duplicate event: {x}" for x in {n for n in names if names.count(n) > 1}]
    errors += [f"bad dungeon drop: {k}" for k, v in DUNGEONS.items() if v[4] not in ITEMS]
    return errors
