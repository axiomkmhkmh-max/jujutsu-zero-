"""Game logic added on top of the older layers: levels, exploring, gear, summoning, market,
group play and live settings. No Telegram imports."""
import json
import secrets

from .catalog import CURSE_KEYS, PRICE, RARITY_OF, SORCERER_KEYS, TEACHES
from .core import ENEMIES, TECHNIQUES, GameError
from .gacha import Game8
from .stage2 import DUNGEONS, ITEMS

# key: (default, fa label)
SETTINGS = {
    "coin_rate": (100, "ضریب کوگان (٪)"), "xp_rate": (100, "ضریب تجربه (٪)"), "energy_max": (100, "حداکثر انرژی گشت"),
    "energy_secs": (120, "ثانیه برای هر واحد انرژی"), "explore_cost": (5, "هزینه هر گشت"), "drop_rate": (25, "شانس غنیمت بعد از برد (٪)"),
    "summon_cost": (500, "قیمت احضار"), "market_tax": (10, "مالیات بازار (٪)"), "daily_coins": (200, "جایزه روزانه"),
    "drop_msgs": (25, "پیام لازم برای غنیمت گروهی"), "drop_wait": (900, "فاصله غنیمت گروهی (ثانیه)"), "maintenance": (0, "حالت تعمیرات (۰/۱)"),
}
SUMMON_ODDS = (40, 30, 18, 9, 3)  # by sorcerer grade 0..4
QUESTS = {"explore": (5, 150, "۵ بار گشت بزن", "Explore 5 times"), "win": (3, 200, "۳ نبرد ببر", "Win 3 battles"),
          "dungeon": (1, 250, "یک دانجن را تمام کن", "Clear one dungeon")}
FORGE_FEE = [100, 250, 600, 1500]
LISTING_PERCENTS = (80, 100, 150, 200)


class Game9(Game8):
    def __init__(self, path="jjk.db", *args, **kwargs):
        super().__init__(path, *args, **kwargs)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS rpg(user_id INTEGER PRIMARY KEY, energy INTEGER, energy_at REAL, companion TEXT,
          daily_day INTEGER DEFAULT 0, streak INTEGER DEFAULT 0, joined REAL, seen REAL, warns INTEGER DEFAULT 0, username TEXT);
        CREATE TABLE IF NOT EXISTS companions(user_id INTEGER, sorcerer TEXT, copies INTEGER DEFAULT 1, PRIMARY KEY(user_id,sorcerer));
        CREATE TABLE IF NOT EXISTS learned(user_id INTEGER, technique TEXT, PRIMARY KEY(user_id,technique));
        CREATE TABLE IF NOT EXISTS quests(user_id INTEGER, day INTEGER, quest TEXT, progress INTEGER DEFAULT 0,
          claimed INTEGER DEFAULT 0, PRIMARY KEY(user_id,day,quest));
        CREATE TABLE IF NOT EXISTS auctions(id INTEGER PRIMARY KEY, seller INTEGER, item TEXT, bid INTEGER, bidder INTEGER,
          ends REAL, status TEXT DEFAULT 'open');
        CREATE TABLE IF NOT EXISTS groups(chat_id INTEGER PRIMARY KEY, title TEXT, msgs INTEGER DEFAULT 0, last_drop REAL DEFAULT 0,
          drops INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS drops(chat_id INTEGER PRIMARY KEY, item TEXT, at REAL);
        CREATE TABLE IF NOT EXISTS duels(id INTEGER PRIMARY KEY, a INTEGER, b INTEGER, stake INTEGER, status TEXT DEFAULT 'open', at REAL);
        CREATE TABLE IF NOT EXISTS live(key TEXT PRIMARY KEY, value INTEGER);
        CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY, level INTEGER);
        CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY, coins INTEGER, item TEXT, uses INTEGER);
        CREATE TABLE IF NOT EXISTS redeemed(code TEXT, user_id INTEGER, PRIMARY KEY(code,user_id));
        CREATE TABLE IF NOT EXISTS pending(user_id INTEGER PRIMARY KEY, action TEXT, data TEXT, at REAL);
        CREATE INDEX IF NOT EXISTS inv_user ON inventory(user_id);
        """)

    # ---- settings -------------------------------------------------------------------
    def cfg(self, key):
        row = self.db.execute("SELECT value FROM live WHERE key=?", (key,)).fetchone()
        return row["value"] if row else SETTINGS[key][0]

    def day(self):
        return int((self.clock() + 12600) // 86400)  # Tehran days

    # ---- characters -------------------------------------------------------------------
    def row(self, uid):
        now = self.clock()
        self.db.execute("INSERT OR IGNORE INTO rpg(user_id,energy,energy_at,joined,seen) VALUES(?,?,?,?,?)",
                        (uid, SETTINGS["energy_max"][0], now, now, now))
        return self.db.execute("SELECT * FROM rpg WHERE user_id=?", (uid,)).fetchone()

    def touch(self, uid, username=None):
        self.row(uid)
        self.db.execute("UPDATE rpg SET seen=?, username=COALESCE(?,username) WHERE user_id=?", (self.clock(), username, uid))

    @staticmethod
    def level_of(xp):
        return 1 + int((xp / 100) ** 0.5)

    def player(self, uid):
        p = super().player(uid)
        if not p:
            return None
        level = self.level_of(p["xp"])
        p.update(level=level, atk=p["atk"] + 2 * (level - 1), hp=p["hp"] + 10 * (level - 1), df=p["df"] + (level - 1) // 2)
        comp = self.row(uid)["companion"]
        p["companion"] = comp
        if comp in SORCERER_KEYS:
            g = SORCERER_KEYS[comp][2]
            p.update(atk=p["atk"] + 2 * (g + 1), hp=p["hp"] + 8 * (g + 1), df=p["df"] + g)
        return p

    def energy(self, uid):
        r, top, step, now = self.row(uid), self.cfg("energy_max"), max(1, self.cfg("energy_secs")), self.clock()
        gained = int((now - r["energy_at"]) // step)
        if r["energy"] + gained >= top:
            return max(r["energy"], top), now
        return r["energy"] + gained, r["energy_at"] + gained * step

    def _set_energy(self, uid, value, at):
        self.db.execute("UPDATE rpg SET energy=?, energy_at=? WHERE user_id=?", (value, at, uid))

    def award(self, uid, coins=0, xp=0):
        coins, xp = coins * self.cfg("coin_rate") // 100, xp * self.cfg("xp_rate") // 100
        if coins:
            self._coins(uid, coins)
        if xp:
            self.db.execute("UPDATE players SET xp=xp+? WHERE user_id=?", (xp, uid))
        return coins, xp

    def disabled(self):
        return {r["item"] for r in self.db.execute("SELECT item FROM disabled")}

    # ---- items ---------------------------------------------------------------------------
    def give(self, uid, item, count=1):
        self.db.execute("INSERT INTO inventory(user_id,item,qty) VALUES(?,?,?) "
                        "ON CONFLICT(user_id,item) DO UPDATE SET qty=qty+excluded.qty", (uid, item, count))

    def bag(self, uid, slot):
        rows = [(k, r) for k, r in self.owned(uid).items() if k in ITEMS and ITEMS[k][2] == slot]
        return sorted(rows, key=lambda x: (-x[1]["equipped"], -RARITY_OF[x[0]], x[0]))

    def equip(self, uid, item):
        with self.tx() as db:
            if not self._qty(uid, item) or ITEMS[item][2] not in ("weapon", "armor", "charm"):
                raise GameError("stale")
            for other in self.owned(uid):
                if ITEMS[other][2] == ITEMS[item][2]:
                    db.execute("UPDATE inventory SET equipped=? WHERE user_id=? AND item=?", (other == item, uid, other))

    def unequip(self, uid, item):
        self.db.execute("UPDATE inventory SET equipped=0 WHERE user_id=? AND item=?", (uid, item))

    def use(self, uid, item):
        with self.tx():
            if not self._qty(uid, item):
                raise GameError("stale")
            slot, bonus = ITEMS[item][2], ITEMS[item][4]
            if slot == "food":
                value, at = self.energy(uid)
                self._set_energy(uid, value + bonus["energy"], at)
                result = ("energy", bonus["energy"])
            elif slot == "material":
                self.db.execute("UPDATE players SET xp=xp+? WHERE user_id=?", (bonus["xp"], uid))
                result = ("xp", bonus["xp"])
            elif slot == "scroll":
                tech = TEACHES[item]
                if not self.db.execute("INSERT OR IGNORE INTO learned VALUES(?,?)", (uid, tech)).rowcount:
                    raise GameError("known")
                result = ("tech", tech)
            else:
                raise GameError("stale")
            self._take(uid, item, 1)
        return result

    def techniques(self, uid):
        rows = self.db.execute("SELECT technique FROM learned WHERE user_id=?", (uid,)).fetchall()
        return [r["technique"] for r in rows if r["technique"] in TECHNIQUES]

    def set_technique(self, uid, tech):
        with self.tx() as db:
            if tech not in self.techniques(uid):
                raise GameError("stale")
            if db.execute("SELECT 1 FROM battles WHERE user_id=? AND status='active'", (uid,)).fetchone():
                raise GameError("busy")
            old = db.execute("SELECT technique FROM players WHERE user_id=?", (uid,)).fetchone()["technique"]
            db.execute("INSERT OR IGNORE INTO learned VALUES(?,?)", (uid, old))
            db.execute("UPDATE players SET technique=? WHERE user_id=?", (tech, uid))

    def shop(self, slot):
        off = self.disabled()
        return [k for k, v in ITEMS.items() if v[2] == slot and RARITY_OF[k] <= 2 and k not in off]

    def buy(self, uid, item, seen_qty):
        if RARITY_OF.get(item, 9) > 2:
            raise GameError("stale")
        super().buy(uid, item, seen_qty)

    def forge(self, uid, item, seen_qty):
        """Three copies plus a fee become one random item of the next rarity in the same slot."""
        with self.tx():
            p, rarity = self._ready(uid), RARITY_OF.get(item, 9)
            if rarity > 3 or ITEMS[item][2] == "scroll":
                raise GameError("stale")
            if self._qty(uid, item) != seen_qty or seen_qty < 3:
                raise GameError("materials")
            if p["coins"] < FORGE_FEE[rarity]:
                raise GameError("coins")
            off = self.disabled()
            made = self.rng.choice([k for k, v in ITEMS.items()
                                    if v[2] == ITEMS[item][2] and RARITY_OF[k] == rarity + 1 and k not in off])
            self._take(uid, item, 3)
            self._coins(uid, -FORGE_FEE[rarity])
            self.give(uid, made)
        return made

    def random_item(self, level):
        top = min(4, (level - 1) // 4 + 1)
        rarity = self.rng.choices(range(top + 1), [50, 28, 14, 6, 2][:top + 1])[0]
        off = self.disabled()
        return self.rng.choice([k for k, v in RARITY_OF.items() if v == rarity and k not in off])

    # ---- exploring and fighting ----------------------------------------------------------
    def active_battle(self, uid):
        return self.db.execute("SELECT * FROM battles WHERE user_id=? AND status='active'", (uid,)).fetchone()

    def _start(self, p, enemy):
        self.db.execute("INSERT INTO battles(user_id,enemy,hp,ce,ehp) VALUES(?,?,?,?,?)",
                        (p["user_id"], enemy, p["hp"], p["ce"], ENEMIES[enemy][2]))

    def pick_curse(self, level):
        top = min(4, (level - 1) // 4)
        pool = [k for k, g in CURSE_KEYS if g in (top, max(0, top - 1))]
        return self.rng.choice(pool)

    def battle(self, uid):
        with self.tx():
            p = self._ready(uid)
            if not self.active_battle(uid):
                self._start(p, self.pick_curse(p["level"]))
        return self.active_battle(uid)

    def explore(self, uid):
        with self.tx():
            p = self._ready(uid)
            if self.active_battle(uid):
                raise GameError("busy")
            value, at = self.energy(uid)
            cost = self.cfg("explore_cost")
            if value < cost:
                raise GameError("energy_out")
            self._set_energy(uid, value - cost, at)
            self._quest(uid, "explore")
            roll = self.rng.random()
            if roll < 0.55:
                self._start(p, self.pick_curse(p["level"]))
                return {"kind": "battle"}
            if roll < 0.75:
                from .market import EVENTS
                event = self.rng.randrange(len(EVENTS))
                coins, xp = self.award(uid, 30 + 15 * p["level"], 20 + 10 * p["level"])
                return {"kind": "event", "event": event, "coins": coins, "xp": xp}
            if roll < 0.9:
                item = self.random_item(p["level"])
                self.give(uid, item)
                return {"kind": "item", "item": item}
            coins, xp = self.award(uid, 40 + 10 * p["level"], 10)
            return {"kind": "coins", "coins": coins, "xp": xp}

    def settle(self, uid):
        """Older rewards, plus quests, live rates and random loot, once per finished battle."""
        with self.tx() as db:
            done = db.execute("SELECT * FROM battles WHERE user_id=? AND status='won' "
                              "AND id NOT IN (SELECT battle_id FROM rewards)", (uid,)).fetchall()
        super().settle(uid)
        for b in done:
            self._quest(uid, "win")
            hp = ENEMIES[b["enemy"]][2]
            extra_coin, extra_xp = self.cfg("coin_rate") - 100, self.cfg("xp_rate") - 100
            if extra_coin:
                self._coins(uid, hp // 4 * extra_coin // 100)
            if extra_xp:
                self.db.execute("UPDATE players SET xp=xp+? WHERE user_id=?", (hp // 2 * extra_xp // 100, uid))
            if b["enemy"].startswith("d_"):
                _, key, floor = b["enemy"].split("_")
                if int(floor) + 1 == len(DUNGEONS[key][2]):
                    self._quest(uid, "dungeon")
            elif self.rng.random() * 100 < self.cfg("drop_rate"):
                self.give(uid, self.random_item(self.player(uid)["level"]))

    @staticmethod
    def dungeon_grade(key):
        return int(key[1:]) * 5 // 520 if key.startswith("x") else 0

    def enter(self, uid, key):
        if key not in DUNGEONS:
            raise GameError("stale")
        p = self.player(uid)
        if not p or p["level"] < 1 + 4 * self.dungeon_grade(key):
            raise GameError("level")
        return super().enter(uid, key)

    # ---- summoning ------------------------------------------------------------------------
    def summon(self, uid):
        with self.tx() as db:
            p, cost = self._ready(uid), self.cfg("summon_cost")
            if p["coins"] < cost:
                raise GameError("coins")
            self._coins(uid, -cost)
            grades = sorted({v[2] for v in SORCERER_KEYS.values()})
            grade = self.rng.choices(grades, [SUMMON_ODDS[g] for g in grades])[0]
            key = self.rng.choice([k for k, v in SORCERER_KEYS.items() if v[2] == grade])
            new = not db.execute("SELECT 1 FROM companions WHERE user_id=? AND sorcerer=?", (uid, key)).fetchone()
            db.execute("INSERT INTO companions VALUES(?,?,1) ON CONFLICT(user_id,sorcerer) DO UPDATE SET copies=copies+1", (uid, key))
            refund = 0 if new else cost // 4
            self._coins(uid, refund)
        return key, new, refund

    def companions(self, uid):
        rows = self.db.execute("SELECT * FROM companions WHERE user_id=?", (uid,)).fetchall()
        return sorted(((r["sorcerer"], r["copies"]) for r in rows), key=lambda x: (-SORCERER_KEYS[x[0]][2], x[0]))

    def set_companion(self, uid, key):
        if not self.db.execute("SELECT 1 FROM companions WHERE user_id=? AND sorcerer=?", (uid, key)).fetchone():
            raise GameError("stale")
        self.db.execute("UPDATE rpg SET companion=? WHERE user_id=?", (key, uid))

    # ---- daily and quests ----------------------------------------------------------------
    def daily(self, uid):
        with self.tx() as db:
            self._ready(uid)
            r, day = self.row(uid), self.day()
            if r["daily_day"] == day:
                raise GameError("claimed")
            streak = r["streak"] + 1 if r["daily_day"] == day - 1 else 1
            db.execute("UPDATE rpg SET daily_day=?, streak=? WHERE user_id=?", (day, streak, uid))
            coins, xp = self.award(uid, self.cfg("daily_coins") + 25 * min(streak, 7), 50)
        return coins, xp, streak

    def _quest(self, uid, quest):
        self.db.execute("INSERT INTO quests(user_id,day,quest,progress) VALUES(?,?,?,1) "
                        "ON CONFLICT(user_id,day,quest) DO UPDATE SET progress=progress+1", (uid, self.day(), quest))

    def quest_list(self, uid):
        rows = {r["quest"]: r for r in self.db.execute("SELECT * FROM quests WHERE user_id=? AND day=?", (uid, self.day()))}
        return [(q, rows[q]["progress"] if q in rows else 0, rows[q]["claimed"] if q in rows else 0) for q in QUESTS]

    def claim_quest(self, uid, quest):
        with self.tx() as db:
            self._ready(uid)
            state = {q: (p, c) for q, p, c in self.quest_list(uid)}
            if quest not in QUESTS or state[quest][1] or state[quest][0] < QUESTS[quest][0]:
                raise GameError("progress")
            db.execute("UPDATE quests SET claimed=1 WHERE user_id=? AND day=? AND quest=?", (uid, self.day(), quest))
            return self.award(uid, QUESTS[quest][1], QUESTS[quest][1] // 2)

    def ranking(self, kind):
        column = {"xp": "p.xp", "wins": "p.wins", "coins": "x.coins", "pvp": "COALESCE(v.rating,1000)"}[kind]
        rows = self.db.execute(f"SELECT p.user_id, COALESCE(x.nick,p.name) name, {column} score FROM players p "
                               "LEFT JOIN extras x USING(user_id) LEFT JOIN pvp v USING(user_id) "
                               "WHERE p.confirmed=1 AND p.user_id NOT IN (SELECT user_id FROM banned) "
                               "ORDER BY score DESC LIMIT 10").fetchall()
        return [(r["name"], r["score"]) for r in rows]

    # ---- player market and auctions ------------------------------------------------------
    def list_item(self, uid, item, percent, seen_qty):
        with self.tx() as db:
            self._ready(uid)
            if percent not in LISTING_PERCENTS or seen_qty < 1 or self._qty(uid, item) != seen_qty:
                raise GameError("stale")
            self._take(uid, item, 1)
            db.execute("INSERT INTO market(seller,item,price) VALUES(?,?,?)", (uid, item, ITEMS[item][3] * percent // 100))

    def listings(self, seller=None):
        if seller:
            return self.db.execute("SELECT * FROM market WHERE status='open' AND seller=? ORDER BY id DESC", (seller,)).fetchall()
        return self.db.execute("SELECT * FROM market WHERE status='open' ORDER BY id DESC LIMIT 200").fetchall()

    def take_listing(self, uid, listing_id):
        with self.tx() as db:
            p = self._ready(uid)
            m = db.execute("SELECT * FROM market WHERE id=? AND status='open'", (listing_id,)).fetchone()
            if not m:
                raise GameError("stale")
            if m["seller"] != uid:
                if p["coins"] < m["price"]:
                    raise GameError("coins")
                self._coins(uid, -m["price"])
                self._coins(m["seller"], m["price"] * (100 - self.cfg("market_tax")) // 100)
            db.execute("UPDATE market SET status=? WHERE id=?", ("cancelled" if m["seller"] == uid else "sold", listing_id))
            self.give(uid, m["item"])

    def auction_open(self, uid, item, seen_qty, hours=24):
        with self.tx() as db:
            self._ready(uid)
            if seen_qty < 1 or self._qty(uid, item) != seen_qty:
                raise GameError("stale")
            self._take(uid, item, 1)
            db.execute("INSERT INTO auctions(seller,item,bid,ends) VALUES(?,?,?,?)",
                       (uid, item, ITEMS[item][3] // 2, self.clock() + hours * 3600))

    def auction_settle(self):
        with self.tx() as db:
            for a in db.execute("SELECT * FROM auctions WHERE status='open' AND ends<=?", (self.clock(),)).fetchall():
                if a["bidder"]:
                    self.give(a["bidder"], a["item"])
                    self._coins(a["seller"], a["bid"] * (100 - self.cfg("market_tax")) // 100)
                else:
                    self.give(a["seller"], a["item"])
                db.execute("UPDATE auctions SET status='done' WHERE id=?", (a["id"],))

    def auctions(self):
        self.auction_settle()
        return self.db.execute("SELECT * FROM auctions WHERE status='open' ORDER BY ends").fetchall()

    def bid(self, uid, auction_id, seen_bid):
        """Coins are held while you are the top bidder and returned when outbid."""
        self.auction_settle()
        with self.tx() as db:
            p = self._ready(uid)
            a = db.execute("SELECT * FROM auctions WHERE id=? AND status='open'", (auction_id,)).fetchone()
            if not a or a["bid"] != seen_bid or uid in (a["seller"], a["bidder"]):
                raise GameError("stale")
            offer = a["bid"] + max(10, a["bid"] // 10) if a["bidder"] else a["bid"]
            if p["coins"] < offer:
                raise GameError("coins")
            self._coins(uid, -offer)
            if a["bidder"]:
                self._coins(a["bidder"], a["bid"])
            db.execute("UPDATE auctions SET bid=?, bidder=? WHERE id=?", (offer, uid, auction_id))

    # ---- group play ------------------------------------------------------------------------
    def note_group(self, chat_id, title):
        self.db.execute("INSERT INTO groups(chat_id,title) VALUES(?,?) ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title",
                        (chat_id, title[:64]))
        return self.db.execute("SELECT * FROM groups WHERE chat_id=?", (chat_id,)).fetchone()

    def group_message(self, chat_id, title):
        """Count chatter; returns an item key when a treasure should fall."""
        g = self.note_group(chat_id, title)
        msgs, now = g["msgs"] + 1, self.clock()
        if g["drops"] and msgs >= self.cfg("drop_msgs") and now - g["last_drop"] >= self.cfg("drop_wait"):
            return self.force_drop(chat_id)
        self.db.execute("UPDATE groups SET msgs=? WHERE chat_id=?", (msgs, chat_id))
        return None

    def force_drop(self, chat_id):
        item = self.random_item(9)
        self.db.execute("UPDATE groups SET msgs=0, last_drop=? WHERE chat_id=?", (self.clock(), chat_id))
        self.db.execute("INSERT OR REPLACE INTO drops VALUES(?,?,?)", (chat_id, item, self.clock()))
        return item

    def grab(self, chat_id, uid):
        with self.tx() as db:
            self._ready(uid)
            d = db.execute("SELECT * FROM drops WHERE chat_id=?", (chat_id,)).fetchone()
            if not d:
                raise GameError("nodrop")
            db.execute("DELETE FROM drops WHERE chat_id=?", (chat_id,))
            self.give(uid, d["item"])
        return d["item"]

    def challenge(self, a, b, stake=0):
        with self.tx() as db:
            pa = self._ready(a)
            if a == b or not 0 <= stake <= 100000:
                raise GameError("stale")
            pb = self.player(b)
            if not pb or not pb["confirmed"]:
                raise GameError("foe")
            if pa["coins"] < stake or pb["coins"] < stake:
                raise GameError("coins")
            return db.execute("INSERT INTO duels(a,b,stake,at) VALUES(?,?,?,?)", (a, b, stake, self.clock())).lastrowid

    def answer_duel(self, uid, duel_id, accept):
        with self.tx() as db:
            d = db.execute("SELECT * FROM duels WHERE id=? AND status='open'", (duel_id,)).fetchone()
            if not d or uid != d["b"] or self.clock() - d["at"] > 300:
                raise GameError("stale")
            db.execute("UPDATE duels SET status=? WHERE id=?", ("done" if accept else "declined", duel_id))
            if not accept:
                return None
            a, b = self._ready(d["a"]), self._ready(uid)
            if a["coins"] < d["stake"] or b["coins"] < d["stake"]:
                raise GameError("coins")
            hp = {d["a"]: a["hp"], uid: b["hp"]}
            log, turn = [], 0
            order = [(a, b), (b, a)] if self.rng.random() < 0.5 else [(b, a), (a, b)]
            while min(hp.values()) > 0 and turn < 60:
                me, foe = order[turn % 2]
                damage = max(1, me["atk"] + self.rng.randint(0, 8) - foe["df"])
                special = self.rng.random() < 0.25
                if special:
                    damage += TECHNIQUES[me["technique"]][3]
                hp[foe["user_id"]] -= damage
                if len(log) < 6:
                    log.append((me["user_id"], me["technique"] if special else None, damage))
                turn += 1
            winner = max(hp, key=lambda u: hp[u] / {d["a"]: a["hp"], uid: b["hp"]}[u])
            loser = d["a"] + uid - winner
            if d["stake"]:
                self._coins(winner, d["stake"])
                self._coins(loser, -d["stake"])
            self.rating(winner), self.rating(loser)
            db.execute("UPDATE pvp SET rating=rating+15 WHERE user_id=?", (winner,))
            db.execute("UPDATE pvp SET rating=rating-15 WHERE user_id=?", (loser,))
        return {"winner": winner, "loser": loser, "log": log, "stake": d["stake"]}

    # ---- typed input -----------------------------------------------------------------------
    def set_pending(self, uid, action, data=None):
        self.db.execute("INSERT OR REPLACE INTO pending VALUES(?,?,?,?)", (uid, action, json.dumps(data), self.clock()))

    def pop_pending(self, uid):
        r = self.db.execute("SELECT * FROM pending WHERE user_id=?", (uid,)).fetchone()
        if not r:
            return None
        self.db.execute("DELETE FROM pending WHERE user_id=?", (uid,))
        return (r["action"], json.loads(r["data"])) if self.clock() - r["at"] <= 180 else None

    def redeem(self, uid, code):
        with self.tx() as db:
            self._ready(uid)
            c = db.execute("SELECT * FROM codes WHERE code=? AND uses>0", (code.upper(),)).fetchone()
            if not c or not db.execute("INSERT OR IGNORE INTO redeemed VALUES(?,?)", (c["code"], uid)).rowcount:
                raise GameError("code")
            db.execute("UPDATE codes SET uses=uses-1 WHERE code=?", (c["code"],))
            if c["coins"]:
                self._coins(uid, c["coins"])
            if c["item"]:
                self.give(uid, c["item"])
        return c["coins"], c["item"]

    def new_code(self, coins, item, uses):
        code = "JJK" + secrets.token_hex(4).upper()
        self.db.execute("INSERT INTO codes VALUES(?,?,?,?)", (code, coins, item, uses))
        return code
