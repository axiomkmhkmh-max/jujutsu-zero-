"""Registration draws with rarity tiers. Spirits and relics are game-original."""
from .core import TECHNIQUES
from .upgrades import Game7

# key: (en, fa, icon, percent)
TIERS = {"rare": ("Rare", "ریر", "🔷", 60), "epic": ("Epic", "حماسی", "🔮", 25), "legend": ("Legendary", "افسانه‌ای", "👑", 10),
         "mythic": ("Mythic", "اساطیری", "☠️", 4), "divine": ("Divine", "الهی", "⚜️", 1)}
# technique: (tier, percent)
TECH_ODDS = {"blood": ("rare", 30), "speech": ("rare", 30), "boogie": ("epic", 25), "shadows": ("legend", 10),
             "shrine": ("mythic", 4), "limitless": ("divine", 1)}
for key, (_, percent) in TECH_ODDS.items():
    TECHNIQUES[key] = TECHNIQUES[key][:2] + (percent,) + TECHNIQUES[key][3:]
# tier: (en, fa, bonus)
SPIRITS = {"rare": ("Ash Imp", "دیوچه خاکستر", {"hp": 8}), "epic": ("Lantern Wraith", "شبح فانوس", {"ce": 15}),
           "legend": ("Iron Maw", "آرواره آهنین", {"atk": 3, "hp": 10}),
           "mythic": ("Veil Serpent", "مار پرده", {"atk": 4, "df": 2, "ce": 15}),
           "divine": ("The Nameless King", "پادشاه بی‌نام", {"atk": 6, "df": 4, "hp": 30, "ce": 30})}
RELICS = {"rare": ("Chipped Nail", "میخ لب‌پریده", {"atk": 1}), "epic": ("Bound Mirror", "آینه مهرشده", {"df": 2}),
          "legend": ("Blood Lantern", "فانوس خون", {"atk": 3, "ce": 10}),
          "mythic": ("Crown of Thorns", "تاج خار", {"atk": 5, "df": 2}),
          "divine": ("Heart of the Veil", "قلب پرده", {"atk": 7, "df": 3, "hp": 25, "ce": 25})}

class Game8(Game7):
    def __init__(self, path="jjk.db", *args, **kwargs):
        super().__init__(path, *args, **kwargs)
        self.db.execute("CREATE TABLE IF NOT EXISTS gacha(user_id INTEGER, roll INTEGER, spirit TEXT, relic TEXT, "
                        "PRIMARY KEY(user_id,roll))")

    def _tier(self):
        return self.rng.choices(list(TIERS), [t[3] for t in TIERS.values()])[0]

    def player(self, uid):
        p = super().player(uid)
        if not p:
            return None
        row = self.db.execute("SELECT * FROM gacha WHERE user_id=? AND roll=?", (uid, p["rolls"])).fetchone()
        if not row and not p["confirmed"]:  # one draw per roll, saved so it can never be refreshed for free
            self.db.execute("INSERT OR IGNORE INTO gacha VALUES(?,?,?,?)", (uid, p["rolls"], self._tier(), self._tier()))
            row = self.db.execute("SELECT * FROM gacha WHERE user_id=? AND roll=?", (uid, p["rolls"])).fetchone()
        p["spirit"], p["relic"] = (row["spirit"], row["relic"]) if row else (None, None)
        for table, tier in ((SPIRITS, p["spirit"]), (RELICS, p["relic"])):
            for stat, value in table[tier][2].items() if tier else ():
                if not (stat == "ce" and p["heaven"]):
                    p[stat] += value
        return p
