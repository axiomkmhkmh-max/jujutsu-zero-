"""Move sets: every technique has its own moves (unlocked by level) and a finisher (domain or maximum technique).

Move line: en|fa|tier|effect|level. Effects: -, bleed, stun, shield (takes a third of the hit), heal (25% HP).
"""
from .core import TECHNIQUES

# tier -> (cursed energy cost, power multiplier, cooldown)
TIERS = {1: (12, 1.0, 0), 2: (20, 1.35, 1), 3: (30, 1.8, 1), 4: (45, 2.5, 2)}
DOMAIN_COST = 50

# family: (member technique names, moves, (finisher en, fa, is_domain))
SETS = {
    "limitless": (("Limitless", "Cursed Technique Lapse Blue", "Cursed Technique Reversal Red", "Hollow Purple",
                   "Six Eyes", "Unlimited Void"), """
Infinity|بی‌نهایت|1|shield|1
Lapse: Blue|آبی|1|stun|1
Reversal: Red|قرمز|2|-|4
Reverse Cursed Technique|ترمیم معکوس|2|heal|8
Hollow Purple|بنفش تهی|4|-|12""", ("Unlimited Void", "خلأ بی‌کران", True)),
    "shadows": (("Ten Shadows", "Divine Dogs", "Nue", "Toad", "Great Serpent", "Max Elephant", "Rabbit Escape",
                 "Round Deer", "Piercing Ox", "Tiger Funeral", "Mahoraga", "Chimera Shadow Garden"), """
Divine Dogs|سگ‌های الهی|1|bleed|1
Nue|نوئه|1|stun|1
Toad|وزغ|1|stun|3
Great Serpent|مار بزرگ|2|stun|5
Max Elephant|فیل بزرگ|2|-|7
Rabbit Escape|گریز خرگوش|1|shield|9
Round Deer|گوزن مدور|2|heal|11
Piercing Ox|گاو نیزه‌ران|3|-|13
Tiger Funeral|تدفین ببر|3|bleed|16
Mahoraga|ماهوراگا|4|heal|20""", ("Chimera Shadow Garden", "باغ سایه‌ی کایمرا", True)),
    "shrine": (("Shrine", "Dismantle", "Cleave", "Divine Flame Fuga", "Malevolent Shrine"), """
Dismantle|برش کای|1|bleed|1
Cleave|شکافتن هاچی|2|bleed|1
Spiderweb|تار عنکبوت|2|stun|6
World Cutting Slash|برش جهان‌شکاف|3|-|11
Divine Flame: Fuga|شعله‌ی الهی فوگا|4|bleed|16""", ("Malevolent Shrine", "معبد شرارت", True)),
    "boogie": (("Boogie Woogie",), """
Boogie Woogie|دست‌زدن و جابه‌جایی|1|stun|1
Feint Clap|دست‌زدن فریبنده|1|shield|1
Stone Swap|جابه‌جایی با سنگ|2|-|4
Brotherly Combo|ترکیب برادرانه|3|bleed|8
Black Flash Barrage|رگبار برق سیاه|4|-|14""", ("Vibraslap Encore", "اجرای آخر ویبرااسلپ", False)),
    "blood": (("Blood Manipulation", "Piercing Blood", "Supernova", "Flowing Red Scale"), """
Blood Edge|تیغه‌ی خون|1|bleed|1
Piercing Blood|خون نافذ|2|-|1
Flowing Red Scale|فلس سرخ روان|2|heal|5
Supernova|ابرنواختر|3|bleed|9
Blood Meteorite|شهاب خون|4|bleed|15""", ("Wing King", "شاه بال‌ها", False)),
    "speech": (("Cursed Speech",), """
Don't Move|تکان نخور|1|stun|1
Blast Away|دور شو|2|-|1
Sleep|بخواب|2|stun|5
Twist|بپیچ|3|bleed|9
Explode|منفجر شو|4|-|15""", ("Die", "بمیر", False)),
    "straw": (("Straw Doll", "Resonance", "Hairpin"), """
Nails|پرتاب میخ|1|-|1
Hairpin|سنجاق مو|2|bleed|1
Resonance|طنین|3|bleed|6
Black Flash Nail|میخ برق سیاه|4|-|14""", ("Maximum Resonance", "طنین بیشینه", False)),
    "spirits": (("Cursed Spirit Manipulation", "Maximum Uzumaki"), """
Curse Swarm|فوج نفرین‌ها|1|-|1
Rainbow Dragon|اژدهای رنگین‌کمان|2|shield|4
Kuchisake-Onna|زن دهان‌دریده|3|bleed|9
Maximum: Uzumaki|اوزوماکی بیشینه|4|-|15""", ("Night Parade", "رژه‌ی شبانه‌ی صد دیو", False)),
    "transfig": (("Idle Transfiguration", "Body Repel", "Self-Embodiment of Perfection"), """
Soul Touch|لمس روح|1|bleed|1
Polymorphic Isomer|همپار دگرریخت|2|-|4
Body Repel|دفع پیکر|3|stun|9
Instant Spirit Body|پیکر روحی آنی|4|shield|15""", ("Self-Embodiment of Perfection", "تجسم کمال خود", True)),
    "flames": (("Disaster Flames", "Maximum Meteor", "Coffin of the Iron Mountain"), """
Ember Insects|حشرات آتشین|1|bleed|1
Volcano Vent|دهانه‌ی آتشفشان|2|-|4
Maximum: Meteor|شهاب بیشینه|4|bleed|12""", ("Coffin of the Iron Mountain", "تابوت کوه آهنین", True)),
    "tides": (("Disaster Tides", "Horizon of the Captivating Skandha"), """
Water Surge|خیزاب|1|-|1
Death Swarm|فوج مرگ|2|bleed|4
Water Shield|سپر آب|1|shield|8
Tidal Crash|کوبش مد|4|stun|13""", ("Horizon of the Captivating Skandha", "افق اسکاندای فریبنده", True)),
    "ratio": (("Ratio Technique",), """
Seven to Three|نقطه‌ی هفت به سه|1|-|1
Blunt Cleaver|ساطور کند|2|bleed|1
Collapse|فروریزش|3|stun|7
Overtime|اضافه‌کاری|4|-|13""", ("Black Flash Streak", "زنجیره‌ی برق سیاه", False)),
    "copy": (("Copy", "Authentic Mutual Love"), """
Rika's Grip|پنجه‌ی ریکا|1|stun|1
Copied Speech|گفتار کپی‌شده|2|stun|4
Reverse Healing|ترمیم معکوس|2|heal|7
Pure Love Beam|پرتو عشق ناب|4|-|12""", ("Authentic Mutual Love", "عشق دوسویه‌ی راستین", True)),
    "jackpot": (("Private Pure Love Train", "Idle Death Gamble"), """
Rough Cursed Energy|انرژی زبر|1|bleed|1
Shutter Doors|درهای کرکره‌ای|2|stun|4
Pachinko Balls|گوی‌های پاچینکو|2|-|8
Jackpot Rush|هجوم جک‌پات|4|heal|13""", ("Idle Death Gamble", "قمار مرگ بی‌پایان", True)),
    "law": (("Deadly Sentencing", "Executioner's Sword"), """
Gavel Strike|ضربه‌ی چکش|1|-|1
Stretching Gavel|چکش کشسان|2|stun|4
Confiscation|مصادره|3|shield|9
Executioner's Sword|شمشیر جلاد|4|bleed|15""", ("Deadly Sentencing", "دادگاه مرگبار", True)),
    "projection": (("Projection Sorcery", "Time Cell Moon Palace"), """
24 Frames|۲۴ فریم|1|-|1
Frame Freeze|قاب یخ‌زده|2|stun|3
Afterimage|پس‌تصویر|1|shield|7
Top Speed|سرعت نهایی|4|-|13""", ("Time Cell Moon Palace", "کاخ ماه یاخته‌ی زمان", True)),
}

# Techniques without a written set get three stages of their own technique.
GENERIC = (("", "", 1, None, 1), ("Extension: ", "گسترش فن: ", 2, "-", 5), ("Maximum: ", "بیشینه‌ی ", 4, "-", 12))


def _parse(block):
    out = []
    for line in block.strip().splitlines():
        en, fa, tier, effect, level = line.split("|")
        out.append((en, fa, int(tier), effect, int(level)))
    return out


_BY_NAME = {name: (_parse(moves), finisher) for names, moves, finisher in SETS.values() for name in names}


def moveset(key, effect="stun"):
    """(moves, finisher) for a technique key."""
    en, fa = TECHNIQUES[key][:2]
    if en in _BY_NAME:
        return _BY_NAME[en]
    moves = [(e + en, f + fa, tier, eff or effect, level) for e, f, tier, eff, level in GENERIC]
    return moves, (f"Unleashed {en}", f"رهایی کامل {fa}", False)


def unlocked(key, level, effect="stun"):
    """[(index, move)] the player can use at this level."""
    return [(i, m) for i, m in enumerate(moveset(key, effect)[0]) if level >= m[4]]


def domain_damage(power, atk):
    return power * 3 + atk, power // 2  # opening burst, sure hit on each of the three turns
