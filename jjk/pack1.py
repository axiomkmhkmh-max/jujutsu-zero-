"""Content pack 1 (game-original)."""
from .core import ENEMIES
from .stage2 import DUNGEONS, ITEMS
from .market import EVENTS

# key|en|fa|slot|price|atk|df|hp|ce
for row in """ashrod|Ash Rod|میله خاکستر|weapon|120|4|0|0|0
tether|Iron Tether|زنجیر مهار|weapon|180|6|0|0|0
moonsickle|Moon Sickle|داس ماه|weapon|300|9|0|0|0
oathspear|Oath Spear|نیزه سوگند|weapon|520|13|0|0|0
ruinfan|Fan of Ruin|بادبزن ویرانی|weapon|600|12|0|0|20
gravebell|Grave Bell|ناقوس گور|weapon|700|15|0|10|0
strawcape|Straw Cape|شنل کاهی|armor|70|0|1|10|0
lacquer|Lacquered Guard|زره لاکی|armor|200|0|3|10|0
mirrorplate|Mirror Plate|صفحه آینه|armor|380|0|5|0|10
pilgrim|Pilgrim Shroud|کفن زائر|armor|420|0|3|45|0
bastion|Bastion Harness|بند سنگر|armor|650|0|7|35|0
ninthveil|Ninth Veil|پرده نهم|armor|800|2|7|40|0
saltpouch|Salt Pouch|کیسه نمک|charm|60|0|1|0|0
redthread|Red Thread|نخ سرخ|charm|130|2|0|10|0
owlmask|Owl Mask|نقاب جغد|charm|210|0|2|0|15
deepwell|Deepwell Stone|سنگ چاه ژرف|charm|350|0|0|0|45
twinring|Twin Ring|حلقه همزاد|charm|480|5|2|0|0
lastlamp|Last Lamp|واپسین چراغ|charm|750|4|3|30|30""".split("\n"):
    k, en, fa, slot, price, *bonus = row.split("|")
    ITEMS[k] = (en, fa, slot, int(price), {s: int(v) for s, v in zip(("atk", "df", "hp", "ce"), bonus) if int(v)})

# key|en|fa|floor1 hp|floor1 atk|floors|bonus|drop
for row in """well|The Weeping Well|چاه گریان|80|10|2|60|redthread
depot|Midnight Depot|انبار نیمه‌شب|110|13|3|110|lacquer
orchard|Orchard of Nooses|باغ طناب‌ها|150|16|3|170|moonsickle
ward|Ward of Echoes|بخش پژواک‌ها|190|19|3|240|mirrorplate
bridge|The Unfinished Bridge|پل ناتمام|240|22|4|340|bastion
throne|Throne Below the Veil|تخت زیر پرده|320|26|4|500|lastlamp""".split("\n"):
    k, en, fa, hp, atk, count, bonus, drop = row.split("|")
    floors = [(int(hp) + 45 * i, int(atk) + 2 * i) for i in range(int(count))]
    DUNGEONS[k] = (en, fa, floors, int(bonus), drop)
    for i, (h, a) in enumerate(floors):
        ENEMIES[f"d_{k}_{i}"] = (f"{en} {i + 1}/{count}", f"{fa} {i + 1}/{count}", h, a)

EVENTS.extend([("The Bell at Dawn", "ناقوس سپیده", "wins", 4, 150), ("Rain of Talismans", "باران طلسم", "wins", 10, 420),
    ("Waking of the Deep", "بیداری ژرفا", "damage", 250, 220), ("The Sealed Station", "ایستگاه مهرشده", "wins", 8, 330),
    ("Red Sky Hunt", "شکار آسمان سرخ", "damage", 600, 450), ("Vigil of the Lanterns", "شب‌زنده‌داری فانوس‌ها", "wins", 5, 200)])
