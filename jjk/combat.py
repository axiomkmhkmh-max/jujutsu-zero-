"""Turn resolution with Domain Expansion and status effects."""
from .core import ENEMIES, TECHNIQUES, GameError
from .moves import DOMAIN_COST, TIERS, domain_damage, unlocked
from .stage2 import Game2

EFFECT = {"blood": "bleed", "speech": "stun", "boogie": "stun", "shadows": "bleed", "shrine": "bleed", "limitless": "stun"}
DOMAIN_TURNS, DOT = 3, 6

class Game3(Game2):
    def __init__(self, path="jjk.db", rng=None):
        super().__init__(path, rng)
        self.db.execute("""CREATE TABLE IF NOT EXISTS fx(battle_id INTEGER PRIMARY KEY, bleed INTEGER DEFAULT 0,
          burn INTEGER DEFAULT 0, immune INTEGER DEFAULT 0, domain INTEGER DEFAULT 0, used INTEGER DEFAULT 0)""")

    def effects(self, battle_id):
        row = self.db.execute("SELECT * FROM fx WHERE battle_id=?", (battle_id,)).fetchone()
        return dict(row) if row else dict(battle_id=battle_id, bleed=0, burn=0, immune=0, domain=0, used=0)

    def act(self, uid, battle_id, turn, action):
        with self.tx() as db:
            b = db.execute("SELECT * FROM battles WHERE id=? AND user_id=?", (battle_id, uid)).fetchone()
            if not b or b["status"] != "active" or b["turn"] != turn:
                raise GameError("stale")
            p, x = self.player(uid), self.effects(battle_id)
            _, _, _, power, cost, cooldown = TECHNIQUES[p["technique"]]
            ce, cd, dealt, flash, stun = b["ce"], max(0, b["cd"] - 1), 0, False, False
            heal, shield = 0, False
            level = p["level"] if "level" in p.keys() else 1
            burst, sure_hit = domain_damage(power, p["atk"])
            if action == "attack":
                flash = self.rng.random() < 0.05
                dealt = int((p["atk"] + self.rng.randint(0, 4)) * (2.5 if flash else 1))
                ce = min(p["ce"], ce + 8)
            elif action == "tech":
                if b["cd"] > 0:
                    raise GameError("cooldown")
                if ce < cost:
                    raise GameError("energy")
                ce, cd, dealt = ce - cost, cooldown, power + self.rng.randint(0, 6)
                if x["domain"] or self.rng.random() < 0.5:
                    if EFFECT[p["technique"]] == "bleed":
                        x["bleed"] = 3
                    else:
                        stun = not x["immune"]  # no stun two turns in a row
            elif action[:1] == "m" and action[1:].isdigit():
                moves = dict(unlocked(p["technique"], level, EFFECT[p["technique"]]))
                if int(action[1:]) not in moves:
                    raise GameError("level")
                _, _, tier, effect, _ = moves[int(action[1:])]
                price, factor, wait = TIERS[tier]
                if tier > 1 and b["cd"] > 0:
                    raise GameError("cooldown")
                if ce < price:
                    raise GameError("energy")
                if effect in ("shield", "heal"):
                    factor /= 2
                ce, cd = ce - price, max(cd, wait)
                dealt = int(power * factor) + p["atk"] // 2 + self.rng.randint(0, 6)
                if effect == "bleed":
                    x["bleed"] = 3
                elif effect == "stun":
                    stun = not x["immune"]
                elif effect == "shield":
                    shield = True
                elif effect == "heal":
                    heal = p["hp"] // 4
            elif action == "domain":
                if x["used"]:
                    raise GameError("used")
                if ce < DOMAIN_COST:
                    raise GameError("energy")
                ce, x["used"], x["domain"] = ce - DOMAIN_COST, 1, DOMAIN_TURNS
                dealt, stun = burst, True
            elif action == "guard":
                ce = min(p["ce"], ce + 15)
                x["burn"] = 0  # guarding puts the fire out
            elif action != "retreat":
                raise GameError("stale")
            x["immune"] = int(stun)
            hp, taken, status, ehp = b["hp"], 0, "active", b["ehp"]
            if action == "retreat":
                status = "fled"
            else:
                if x["domain"]:
                    dealt, x["domain"] = dealt + sure_hit, x["domain"] - 1
                if x["bleed"]:
                    dealt, x["bleed"] = dealt + DOT, x["bleed"] - 1
                ehp = max(0, ehp - dealt)
                if ehp == 0:
                    status = "won"
                else:
                    if not stun:
                        taken = max(1, ENEMIES[b["enemy"]][3] - p["df"])
                        heavy = turn % 3 == 0
                        if heavy:
                            taken *= 2
                        if action == "guard" or shield:
                            taken //= 3
                        elif heavy and b["enemy"].startswith("d_"):
                            x["burn"] = 3  # starts ticking next turn
                    if x["burn"] and x["burn"] < 3:
                        taken += DOT
                    x["burn"] = max(0, x["burn"] - 1)
                    if heal:
                        hp = min(p["hp"], hp + heal)
                    hp = max(0, hp - taken)
                    if hp == 0:
                        status = "lost"
            db.execute("UPDATE battles SET hp=?,ce=?,ehp=?,cd=?,turn=turn+1,status=? WHERE id=?",
                       (hp, ce, ehp, cd, status, battle_id))
            db.execute("INSERT OR REPLACE INTO fx VALUES(:battle_id,:bleed,:burn,:immune,:domain,:used)", x)
            db.execute("INSERT INTO battle_log(battle_id,turn,action,dealt,taken,black_flash) VALUES(?,?,?,?,?,?)",
                       (battle_id, turn, action, dealt, taken, flash))
            if status == "won":
                db.execute("UPDATE players SET xp=xp+?, wins=wins+1 WHERE user_id=?",
                           (ENEMIES[b["enemy"]][2] // 2, uid))
        self.settle(uid)
        return db.execute("SELECT * FROM battles WHERE id=?", (battle_id,)).fetchone(), dealt, taken, flash
