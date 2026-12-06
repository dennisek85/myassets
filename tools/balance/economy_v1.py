"""Version 1 economy model: a day-by-day simulation of a crew climbing weed -> tramadol -> amphetamine -> cocaine.

Plain Python 3, no Godot. Numbers marked "today" are read from data/ and scripts/systems/ (2 December 2026); numbers
marked "proposed" do not exist in the game yet and are this model's suggestion. The model is an aggregate of expected
values with a seeded random part (order counts, broken promises, arrests, star days, Gunvor's sample), so each strategy
is run over many seeds and the spread is reported.

    python art_src/balance/economy_v1.py            # writes docs/balance/ECONOMY_V1.md and docs/balance/economy_v1.png
    python art_src/balance/economy_v1.py --print    # also prints the careful crew day by day

Design rule checked by the model: income is limited by DEMAND (buyers, their purity needs and price limits, trust) and by
LAUNDERING (front caps), not by production. Bigger production buildings mainly raise purity, which opens pickier,
richer buyers, and cut labour.
"""
from __future__ import annotations

import math
import os
import random
import json
import pathlib
import statistics
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT_DIR = os.path.join(ROOT, "docs", "balance")
DAYS = 45
SEEDS = 40

# --------------------------------------------------------------------------------------------------------------------
# Parameters. Every number carries its source: T = today (in data/ or scripts/), P = proposed by this model.
# --------------------------------------------------------------------------------------------------------------------
REGISTRY: list[tuple[str, str, object, str, str]] = []  # (group, name, value, source, note)


def T(group: str, name: str, value, note: str = ""):
    REGISTRY.append((group, name, value, "today", note))
    return value


def P(group: str, name: str, value, note: str = ""):
    REGISTRY.append((group, name, value, "proposed", note))
    return value


# --- start and costs
START_BANK = T("Start and costs", "Severance (clean, day 1)", 150, "scripts/items/new_game.gd")
START_CASH = T("Start and costs", "Pocket cash (dirty, host)", 20, "new_game.gd")
AKASSA_FLOOR = T("Start and costs", "A-kassan: bank filled up to this each morning", 30, "new_game.gd 'floor'")
SOIL = T("Start and costs", "Soil per plant (clean)", 10, "data/shops.json")
BAGGIE = T("Start and costs", "Baggie (clean)", 1, "data/shops.json: 10 for $10")
SEED = T("Start and costs", "Kush seed (dirty, Zoran's drop)", 20, "data/shops.json")
BAIL_FIRST = T("Start and costs", "Bail, first (clean)", 100, "data/police.json")
BAIL_STEP = T("Start and costs", "Bail, each further time (clean)", 50, "data/police.json; back to $100 after 3 quiet days")
CASH_SHARE = T("Start and costs", "Pocket cash lost when caught", 0.5, "data/police.json")
UPKEEP = P("Start and costs", "Upkeep per production building per day (clean), small / medium / large", (0, 60, 180),
           "rent and power; a clean-money sink that grows with size")
RESALE = P("Start and costs", "Moving up sells the smaller building for this share of its price", 0.5, "")

# --- time and labour
DAY_MINUTES_PER_PLAYER = P("Labour", "Working game minutes per player per day", 950, "07:00 to about 01:30, less sleep vote")
DELIVERY_MIN = P("Labour", "Game minutes per delivery (fetch, walk, hand over), weed / tram / amph / coke",
                 {"weed": 45, "tram": 50, "amph": 65, "coke": 65}, "estate trips on foot; city and harbour trips longer")
CAR_FACTOR = P("Labour", "Delivery time with a crew car (from Associate)", 0.75, "stolen and re-plated at the chop shop")
LAUNDER_MIN = P("Labour", "Game minutes per front visited per day", 20, "")
SUPPLY_MIN = P("Labour", "Game minutes per supplier pick-up per day", 30, "")

# --- ranks
XP_PER_DEAL = {"weed": T("Ranks", "XP per delivered order, weed", 35, "crew_ledger.gd XP_PER_DEAL"),
               "tram": P("Ranks", "XP per delivered order, tramadol", 45),
               "amph": P("Ranks", "XP per delivered order, amphetamine", 60),
               "coke": P("Ranks", "XP per delivered order, cocaine", 90)}
XP_BUY_BUILDING = P("Ranks", "XP for buying a production building", 150)
XP_BUY_FRONT = P("Ranks", "XP for buying a front", 300)
RANKS = P("Ranks", "XP thresholds: Associate / Senior Associate / Manager / Director / Partner",
          [("Junior Associate", 0), ("Associate", 1300), ("Senior Associate", 5500), ("Manager", 10000), ("Director", 16000),
           ("Partner", 24000)],
          "data/economy.json; corporate titles from the art bible (01_STORY section 8); Manager and Director proposed (A5)")
# The index of each rank in RANKS, for the gates below.
ASSOCIATE, SENIOR, MANAGER, DIRECTOR, PARTNER = 1, 2, 3, 4, 5
# Fronts and back offices that need more than the first rank (data/shops.json "rank").
FRONT_RANK = {"solarium": MANAGER, "cafe": DIRECTOR}
FRONT_UP_RANK = {"vesuvio": ASSOCIATE, "barber": ASSOCIATE, "carwash": SENIOR, "solarium": MANAGER, "cafe": PARTNER}

# --- demand: buyers per drug. Each buyer is (least purity, price limit as a share of the shown street price).
# Weed: today's twelve neighbours and Gunvor, plus proposed city buyers who want better weed.
WEED_TODAY = [(40, 1.25), (40, 1.35), (42, 1.2), (40, 1.3), (45, 1.5), (42, 1.15), (45, 1.4), (40, 1.1), (45, 1.3),
              (42, 1.25), (45, 1.15), (48, 1.45), (50, 1.2)]
WEED_CITY = [(55, 1.3), (56, 1.4), (58, 1.25), (60, 1.5), (60, 1.3), (62, 1.45), (63, 1.35)]
DRUGS = {
    "weed": {
        "name": "Weed (kush)", "unit": "bag (1 g)",
        "buyers": T("Demand: weed", "Estate buyers (12 neighbours + Gunvor): least purity, price limit", WEED_TODAY, "data/customers.json")
        + P("Demand: weed", "City buyers added in version 1 (7): least purity, price limit", WEED_CITY,
            "need medium-grow purity; they make the bigger grow worth it"),
        "street_at_50": T("Demand: weed", "Street price at 50% purity", 60, "customers.json"),
        "per_purity": T("Demand: weed", "Street price per purity point", 0.8, "customers.json"),
        "start": T("Demand: weed", "Buyers known at start", 3, "customers.json"),
        "word": T("Demand: weed", "Good deliveries per new buyer (word of mouth)", 2, "customers.json"),
        "orders": T("Demand: weed", "Orders a day: random min-max, + (buyers-3)/2, + trust/40, cap", (4, 6, 2, 14), "order_rules.gd make_plan"),
        "bags": T("Demand: weed", "Bags per order: 1 to (2 + trust/15), cap", (2, 15, 6), "order_rules.gd make_order"),
        "trust": T("Demand: weed", "Trust: start, per good delivery, per broken promise", (20, 6, 15), "customers.json"),
    },
    "tram": {
        "name": "Tramadol (\"tram\")", "unit": "strip",
        "buyers": P("Demand: tramadol", "Buyers (9): bad backs, night shifts, the gym", [(0, 1.2), (0, 1.3), (0, 1.15), (0, 1.4), (0, 1.25),
                                                                                         (0, 1.35), (0, 1.2), (0, 1.5), (0, 1.3)],
                    "pills are pharma grade, so no purity need; they are picky about price"),
        "street_at_50": P("Demand: tramadol", "Street price per strip (flat)", 85), "per_purity": 0.0,
        "start": P("Demand: tramadol", "Buyers known at start (Dino's regulars)", 2),
        "word": P("Demand: tramadol", "Good deliveries per new buyer", 2),
        "orders": P("Demand: tramadol", "Orders a day: min-max, buyers per extra order, cap", (2, 4, 2, 9)),
        "bags": P("Demand: tramadol", "Strips per order: 1 to (1 + trust/20), cap", (1, 20, 4)),
        "trust": P("Demand: tramadol", "Trust: start, good, broken", (20, 6, 15)),
    },
    "amph": {
        "name": "Amphetamine", "unit": "gram",
        "buyers": P("Demand: amphetamine", "Buyers (12): truckers, club kids, exam weeks, Ahmed", [(30, 1.2), (35, 1.3), (40, 1.25), (45, 1.4),
                    (45, 1.2), (50, 1.35), (55, 1.3), (60, 1.5), (62, 1.25), (65, 1.45), (70, 1.3), (72, 1.4)]),
        "street_at_50": P("Demand: amphetamine", "Street price per gram at 50% purity", 120),
        "per_purity": P("Demand: amphetamine", "Street price per purity point", 1.6),
        "start": P("Demand: amphetamine", "Buyers known at start", 3),
        "word": P("Demand: amphetamine", "Good deliveries per new buyer", 2),
        "orders": P("Demand: amphetamine", "Orders a day: min-max, buyers per extra order, cap", (2, 4, 2, 10)),
        "bags": P("Demand: amphetamine", "Grams per order: 1 to (2 + trust/12), cap", (2, 12, 8)),
        "trust": P("Demand: amphetamine", "Trust: start, good, broken", (20, 6, 15)),
    },
    "coke": {
        "name": "Cocaine", "unit": "gram",
        "buyers": P("Demand: cocaine", "Buyers (10): restaurant owners, the estate agent's friends, footballers", [(40, 1.2), (45, 1.3),
                    (50, 1.25), (50, 1.4), (55, 1.3), (60, 1.5), (65, 1.35), (70, 1.4), (75, 1.45), (80, 1.5)]),
        "street_at_50": P("Demand: cocaine", "Street price per gram at 50% purity", 280),
        "per_purity": P("Demand: cocaine", "Street price per purity point", 4.0),
        "start": P("Demand: cocaine", "Buyers known at start", 3),
        "word": P("Demand: cocaine", "Good deliveries per new buyer", 2),
        "orders": P("Demand: cocaine", "Orders a day: min-max, buyers per extra order, cap", (2, 4, 2, 9)),
        "bags": P("Demand: cocaine", "Grams per order: 1 to (2 + trust/20), cap", (2, 20, 5)),
        "trust": P("Demand: cocaine", "Trust: start, good, broken", (20, 6, 15)),
    },
}
CREW_ORDERS = P("Demand: all drugs", "Extra orders a day per player beyond the first (each drug)", 1,
                "today demand ignores crew size; this keeps 3-4 players busy without doubling income")
PURITY_TRUST = T("Demand: all drugs", "Extra trust per 4 purity points above the buyer's need (max 6)", 4, "order_rules.gd delivered")

# --- production. Each drug: tiers small / medium / large, ONE building per drug at a time.
# Weed small is today's boiler house (pots bought one by one); the rest is proposed.
WEED_STATIONS = T("Production: weed", "Boiler house growing stations 2, 3, 4 (clean)", [150, 300, 450], "boiler_house.json")
WEED_YIELD = T("Production: weed", "Grams per plant (+3 tub, +3 strong lamp)", 8, "grow.json; one harvest a day")
WEED_PURITY = T("Production: weed", "Purity span; care is 70% of it, gear up to 30%", (40, 65), "grow.json, grow_rules.gd")
WEED_GEAR = T("Production: weed", "Boiler house gear (clean): tank 150, precision scale 200 (+10% price), fabric pots 200, LED 350",
              {"tank": 150, "precision": 200, "fabric": 200, "led": 350}, "boiler_house.json, home.json")
PROD = {
    "weed": P("Production: weed", "Medium grow flat / large greenhouse unit: price (clean), plants, g per plant, purity",
              [None, {"price": 5000, "plants": 10, "per": 11, "purity": 64},
               {"price": 22000, "plants": 24, "per": 12, "purity": 70}],
              "the bigger rooms raise the purity ceiling above today's 65; size follows the equipment"),
    "tram": P("Production: tramadol", "Store A / store B: price (clean), strips repacked a day, Dino's supply a day",
              [{"price": 3500, "per_day": 40, "purity": 100}, {"price": 11000, "per_day": 90, "purity": 100}, None],
              "two small stores, no production; Dino sells $28 a strip (dirty)"),
    "amph": P("Production: amphetamine", "Lab small / medium / large: price (clean), grams a day, purity",
              [{"price": 14000, "per_day": 40, "purity": 56}, {"price": 34000, "per_day": 90, "purity": 66},
               {"price": 70000, "per_day": 180, "purity": 78}], "harbour warehouses; precursors $24/g (dirty)"),
    "coke": P("Production: cocaine", "Grow-and-process small / medium / the baths: price (clean), grams a day, purity",
              [{"price": 28000, "per_day": 15, "purity": 55}, {"price": 45000, "per_day": 35, "purity": 70},
               {"price": 120000, "per_day": 80, "purity": 84}], "first harvest 3 days after buying; cuttings and chemicals $65/g (dirty)"),
}
UNIT_COST_DIRTY = {"weed": SEED / 8.0, "tram": P("Production: tramadol", "Dino's price per strip (dirty)", 28),
                   "amph": P("Production: amphetamine", "Precursors per gram (dirty)", 24),
                   "coke": P("Production: cocaine", "Cuttings and chemicals per gram (dirty)", 65)}
COKE_LAG = P("Production: cocaine", "Days from buying to the first harvest", 3)
CHORES = P("Labour", "Game minutes of chores per production building per day, small / medium / large",
           {"weed": (15, 120, 150), "tram": (30, 45, 0), "amph": (90, 110, 140), "coke": (90, 120, 160)},
           "weed small is per plant; bigger places have drip, fans and timers")

# --- laundering fronts
FRONTS = [
    T("Fronts", "Pizzeria Vesuvio: price, cap before / after buying, income a morning",
      {"id": "vesuvio", "name": "Pizzeria Vesuvio", "price": 3000, "before": 800, "cap": 2000, "income": 100}, "data/shops.json"),
    P("Fronts", "Barber (Klipp & Rykten)", {"id": "barber", "name": "Barber shop", "price": 8000, "before": 0, "cap": 2500, "income": 150},
      "the barber with all the rumours sells; owning it is the coca introduction"),
    P("Fronts", "Car wash (harbour edge)", {"id": "carwash", "name": "Car wash", "price": 12000, "before": 0, "cap": 5000, "income": 250}),
    P("Fronts", "Solarium and nail salon", {"id": "solarium", "name": "Solarium", "price": 24000, "before": 0, "cap": 7000, "income": 350}),
    P("Fronts", "Café and shisha lounge", {"id": "cafe", "name": "Café / shisha", "price": 36000, "before": 0, "cap": 10000, "income": 500}),
]
FRONT_UPGRADE = P("Fronts", "Each front's upgrade (back office): +50% cap for this share of its price", 0.6,
                  "like Vesuvio's: one per front, bought after the front")

# --- unlocks
WAREHOUSE_INTRO = P("Unlocks", "Dirty cash spent at Gittan's warehouse before she introduces the chemical foreman", 1500,
                    "the warehouse opens at Associate (decided); better seeds, burners, gear")
WAREHOUSE_DAILY = P("Unlocks", "What a crew spends at the warehouse on a visit day (dirty)", 400)
GUNVOR_SAMPLE = T("Unlocks", "Gunvor's sample chance: (purity - 35) / 40, one try a day", (35, 40), "customers.json")
UNLOCK_RULES = P("Unlocks", "Gates", {
    "tram": "Associate + Gunvor won (she introduces Dino) + store A (clean)",
    "weed": "medium grow at Associate, large greenhouse at Senior Associate",
    "amph": "Senior Associate + Gittan's introduction (warehouse spend) + small lab (clean); the big warehouse at Director",
    "coke": "Senior Associate + own the barber (the barber introduces the grow-shop owner) + amphetamine lab running 5 days + small coca site; the medium site at Manager, the baths at Director",
    "fronts": "barber and car wash at Associate, solarium at Manager, café at Director; back offices: car wash Senior Associate, solarium Manager, café Partner",
    "kvist": "Partner + $40,000 clean (the estate agent buys the yard's lease) + $15,000 dirty (the crew that walks in)",
})
KVIST_CLEAN = 40000
KVIST_DIRTY = 15000

# --- police and raids
RAID = T("Police", "Raid: 2+ stars on two days running -> warning text -> raid the next day; takes goods and plants, never equipment",
         (2, 2), "decisions 2026-12-02-night4.md")
RAID_KEPT_WARNED = P("Police", "Share of goods a crew saves by moving them after the warning", 0.75, "careful crews only")
STAR_DROP = T("Police", "Stars drop one a day without attacks", 1, "night4 decisions")

# --- target days (proposed): a sandbox of about four evenings of three hours (a game day is about 18 real minutes)
TARGETS = P("Targets", "Target day ranges (careful crew of 3)", {
    "Associate": (5, 7), "Vesuvio": (7, 8), "Tramadol": (9, 11), "Barber": (12, 15), "Senior Associate": (14, 17),
    "Amphetamine": (15, 18), "Car wash": (17, 21), "Manager": (19, 23), "Cocaine": (21, 25), "Solarium": (22, 27),
    "Director": (24, 28), "Partner": (28, 32),
    "Café": (27, 33), "Kvist yard": (31, 36)}, "evening 1 ends near day 10, evening 2 near 20, evening 3 near 30")

STRATEGIES = {
    "careful": {"players": 3, "factor": 1.15, "fail": 0.03, "arrest": 0.003, "star_day": 0.0, "launder": 1.0,
                "gear": True, "plan": "careful", "heed_warning": True, "purity_care": 0.95,
                "about": "3 players, price 1.15x, keeps promises, no fights, launders every day, buys what opens demand"},
    "careless": {"players": 2, "factor": 1.0, "fail": 0.18, "arrest": 0.02, "star_day": 0.10, "launder": 0.6,
                 "gear": False, "plan": "careful", "heed_warning": False, "purity_care": 0.7,
                 "about": "2 players, default price, breaks 1 promise in 6, forgets watering and laundering, scraps with police"},
    "greedy": {"players": 4, "factor": 1.3, "fail": 0.06, "arrest": 0.012, "star_day": 0.18, "launder": 1.0,
               "gear": True, "plan": "greedy", "heed_warning": False, "purity_care": 0.9,
               "about": "4 players, squeezes the price (1.2x to 1.5x, whatever pays best over the buyers it keeps), buys the biggest production first, fights, ignores raid warnings"},
}

# The buying orders live in data/economy.json "plans", shared with tests/tools/longplay.gd (night plan 4, E12).
_PLANS = json.loads((pathlib.Path(__file__).resolve().parents[2] / "data" / "economy.json").read_text(encoding="utf-8"))["plans"]
CAREFUL_PLAN = list(_PLANS["careful"])
GREEDY_PLAN = list(_PLANS["greedy"])

DRUG_ORDER = ["weed", "tram", "amph", "coke"]


def street(drug: str, purity: float) -> float:
    d = DRUGS[drug]
    return max(1.0, d["street_at_50"] + (purity - 50) * d["per_purity"])


class Crew:
    def __init__(self, strat: str, seed: int):
        self.s = STRATEGIES[strat]
        self.name = strat
        self.rng = random.Random(seed * 101 + list(STRATEGIES).index(strat))
        self.day = 1
        self.bank = float(START_BANK)
        self.cash = float(START_CASH)
        self.xp = 0
        self.rank = 0
        self.stations = 1
        self.gear: set[str] = set()
        self.tier = {"weed": 0, "tram": -1, "amph": -1, "coke": -1}  # -1 none
        self.bought_day = {}
        self.stock = {d: 0.0 for d in DRUG_ORDER}
        self.pipeline: list[tuple[int, str, float]] = []  # (ready day, drug, units)
        self.known = {d: DRUGS[d]["start"] for d in DRUG_ORDER}
        self.trust = {d: float(DRUGS[d]["trust"][0]) for d in DRUG_ORDER}
        self.good = {d: 0 for d in DRUG_ORDER}
        self.fronts: dict[str, int] = {}  # id -> level (1 owned, 2 upgraded)
        self.gunvor = False
        self.warehouse_spent = 0.0
        self.star_streak = 0
        self.warned = False
        self.arrests_recent = 0
        self.quiet = 0
        self.events: dict[str, int] = {}
        self.rows: list[dict] = []
        self.laundered_total = 0.0
        self.earned_total = 0.0
        self.raids = 0
        self.arrests = 0
        self.binding: dict[str, int] = {"demand": 0, "laundering": 0, "production": 0, "labour": 0}
        self.kvist = False

    # --- helpers
    def unlocked(self, drug: str) -> bool:
        return self.tier[drug] >= 0

    def purity(self, drug: str) -> float:
        t = self.tier[drug]
        if drug == "weed":
            lo, hi = WEED_PURITY
            if t >= 1:
                p = PROD["weed"][t]["purity"]
                return p - (1 - self.s["purity_care"]) * 20
            q = (0.1 if "fabric" in self.gear else 0) + (0.1 if "led" in self.gear else 0)
            return lo + (hi - lo) * (0.7 * self.s["purity_care"] + min(q, 0.3))
        p = PROD[drug][t]["purity"]
        if drug != "tram":
            p -= (1 - self.s["purity_care"]) * 20
        return p

    def price_pct(self, drug: str) -> float:
        return 0.10 if (drug == "weed" and "precision" in self.gear) else 0.0

    def production(self, drug: str) -> float:
        t = self.tier[drug]
        if t < 0:
            return 0.0
        if drug == "weed":
            if t == 0:
                per = WEED_YIELD + (3 if "tub" in self.gear else 0) + (3 if "strong" in self.gear else 0)
                return self.stations * per
            return PROD["weed"][t]["plants"] * PROD["weed"][t]["per"]
        return PROD[drug][t]["per_day"]

    def cap(self) -> float:
        total = 0.0
        for f in FRONTS:
            lvl = self.fronts.get(f["id"], 0)
            if lvl == 0:
                total += f["before"]
            else:
                total += f["cap"] * (1.5 if lvl >= 2 else 1.0)
        return total

    def income(self) -> float:
        return sum(f["income"] for f in FRONTS if self.fronts.get(f["id"], 0) > 0)

    def add_xp(self, n: float):
        self.xp += n
        while self.rank + 1 < len(RANKS) and self.xp >= RANKS[self.rank + 1][1]:
            self.rank += 1
            self.mark(RANKS[self.rank][0])

    def mark(self, what: str):
        self.events.setdefault(what, self.day)

    # --- buying
    def item_price(self, item: str):
        """(price clean, available, refund) for a plan item, or None when done."""
        if item == "weed_gear_early":
            for st, price in zip((2, 3), WEED_STATIONS[:2]):
                if self.stations < st:
                    return price, True, 0
            if "tank" not in self.gear:
                return WEED_GEAR["tank"], True, 0
            return None
        if item == "weed_gear_late":
            if self.tier["weed"] > 0:
                return None
            if self.s["gear"]:
                for g in ("precision", "fabric", "led"):
                    if g not in self.gear:
                        return WEED_GEAR[g], True, 0
            else:
                for g in ("tub", "strong"):
                    if g not in self.gear:
                        return 250, True, 0
            if self.stations < 4:
                return WEED_STATIONS[2], True, 0
            return None
        if item == "kvist":
            if self.kvist:
                return None
            return KVIST_CLEAN, self.rank >= PARTNER and self.cash >= KVIST_DIRTY, 0
        if ":" in item:
            drug, t = item.split(":")
            t = int(t)
            if self.tier[drug] >= t:
                return None
            if self.tier[drug] != t - 1 and not (t == 0):
                return 0, False, 0
            if t == 0 and self.tier[drug] >= 0:
                return None
            spec = PROD[drug][t]
            if spec is None:
                return None
            refund = 0
            if self.tier[drug] >= 0 and PROD[drug][self.tier[drug]] is not None:
                refund = PROD[drug][self.tier[drug]]["price"] * RESALE
            return spec["price"], self.gate(drug, t), refund
        if item.endswith("_up"):
            fid = item[:-3]
            f = next(x for x in FRONTS if x["id"] == fid)
            lvl = self.fronts.get(fid, 0)
            if lvl >= 2:
                return None
            return f["price"] * FRONT_UPGRADE, lvl == 1 and self.rank >= FRONT_UP_RANK.get(fid, 0), 0
        f = next(x for x in FRONTS if x["id"] == item)
        if self.fronts.get(item, 0) > 0:
            return None
        return f["price"], self.rank >= FRONT_RANK.get(item, 0), 0

    def gate(self, drug: str, t: int) -> bool:
        if drug == "weed":
            return self.rank >= ASSOCIATE if t == 1 else self.rank >= SENIOR
        if drug == "tram":
            return self.rank >= ASSOCIATE and self.gunvor
        if drug == "amph":
            return self.rank >= (DIRECTOR if t == 2 else SENIOR) and self.warehouse_spent >= WAREHOUSE_INTRO
        if drug == "coke":
            amph_days = self.day - self.bought_day.get("amph:0", 10 ** 6)
            return self.rank >= (SENIOR, MANAGER, DIRECTOR)[t] and self.fronts.get("barber", 0) > 0 and amph_days >= 5
        return False

    def buy(self, item: str, price: float, refund: float):
        self.bank -= price - refund
        if item == "weed_gear_early":
            if self.stations < 3:
                self.stations += 1
            else:
                self.gear.add("tank")
        elif item == "weed_gear_late":
            if self.s["gear"]:
                for g in ("precision", "fabric", "led"):
                    if g not in self.gear:
                        self.gear.add(g)
                        return
            else:
                for g in ("tub", "strong"):
                    if g not in self.gear:
                        self.gear.add(g)
                        return
            self.stations = 4
        elif item == "kvist":
            self.cash -= KVIST_DIRTY
            self.kvist = True
            self.mark("Kvist yard")
        elif ":" in item:
            drug, t = item.split(":")
            self.tier[drug] = int(t)
            self.bought_day[item] = self.day
            self.add_xp(XP_BUY_BUILDING)
            label = {"tram": "Tramadol", "amph": "Amphetamine", "coke": "Cocaine", "weed": "Weed"}[drug]
            if t == "0":
                self.mark(label)
            else:
                self.mark(f"{label} {['small', 'medium', 'large'][int(t)]}")
            if drug == "coke" and t == "0":
                self.next_coke = self.day + COKE_LAG
        elif item.endswith("_up"):
            self.fronts[item[:-3]] = 2
            self.mark(next(f["name"] for f in FRONTS if f["id"] == item[:-3]) + " upgrade")
        else:
            self.fronts[item] = 1
            self.add_xp(XP_BUY_FRONT)
            names = {"vesuvio": "Vesuvio", "barber": "Barber", "carwash": "Car wash", "solarium": "Solarium", "cafe": "Café"}
            self.mark(names[item])

    def shop(self):
        plan = CAREFUL_PLAN if self.s["plan"] == "careful" else GREEDY_PLAN
        reserve = 60.0
        for item in plan:
            while True:
                got = self.item_price(item)
                if got is None:
                    break
                price, ok, refund = got
                if not ok:
                    break
                if self.bank - reserve >= price - refund:
                    self.buy(item, price, refund)
                    continue
                if self.s["plan"] == "careful":
                    return  # save up for the next thing on the list
                break  # greedy: buy whatever else it can afford now

    # --- the day
    def run_day(self):
        s = self.s
        rng = self.rng
        # morning money
        self.bank += self.income()
        ups = sum(UPKEEP[self.tier[d]] for d in DRUG_ORDER if self.tier[d] >= 0 and not (d == "weed" and self.tier[d] == 0))
        self.bank -= ups
        if self.bank < AKASSA_FLOOR:
            self.bank = AKASSA_FLOOR
        self.shop()
        # Gunvor's sample (from day 3, careful and greedy try every day, careless every other day)
        if not self.gunvor and self.day >= 3 and (s["plan"] == "careful" and s["gear"] or self.day % 2 == 1 or s["plan"] == "greedy"):
            chance = min(0.95, max(0.05, (self.purity("weed") - GUNVOR_SAMPLE[0]) / GUNVOR_SAMPLE[1]))
            if rng.random() < chance:
                self.gunvor = True
                self.mark("Gunvor won")
        # warehouse
        if self.rank >= 1 and self.warehouse_spent < WAREHOUSE_INTRO * 2 and self.cash > 800:
            spend = min(WAREHOUSE_DAILY, self.cash - 600)
            self.cash -= spend
            self.warehouse_spent += spend

        # production into stock (weed and coke have a lag: the pipeline)
        made = {}
        for d in DRUG_ORDER:
            if not self.unlocked(d):
                continue
            units = self.production(d)
            cost = units * UNIT_COST_DIRTY[d]
            if d == "weed":
                # seeds are on credit the first day; afterwards dirty, and the drop needs paying first
                afford = units if self.day == 1 else min(units, max(0.0, self.cash) / UNIT_COST_DIRTY[d])
                plants = math.ceil(afford / (WEED_YIELD if self.tier["weed"] == 0 else PROD["weed"][self.tier["weed"]]["per"]))
                self.bank -= plants * SOIL + afford * BAGGIE
                if self.day > 1:
                    self.cash -= afford * UNIT_COST_DIRTY[d]
                self.pipeline.append((self.day + 1, d, afford))
                made[d] = afford
                continue
            # do not make far more than can be sold: keep stock under two days of demand
            want = max(0.0, 2.0 * self.demand_estimate(d) - self.stock[d])
            if s["plan"] == "greedy":
                want = units
            units = min(units, want, max(0.0, self.cash) / UNIT_COST_DIRTY[d])
            self.cash -= units * UNIT_COST_DIRTY[d]
            if d == "coke":
                ready = max(self.day + 1, getattr(self, "next_coke", self.day + 1))
                self.pipeline.append((ready, d, units))
            else:
                self.stock[d] += units
            made[d] = units
        keep = []
        for ready, d, u in self.pipeline:
            if ready <= self.day:
                self.stock[d] += u
            else:
                keep.append((ready, d, u))
        self.pipeline = keep

        # labour
        minutes = s["players"] * DAY_MINUTES_PER_PLAYER
        for d in DRUG_ORDER:
            t = self.tier[d]
            if t < 0:
                continue
            ch = CHORES[d][t] * (self.stations if (d == "weed" and t == 0) else 1)
            minutes -= ch + (SUPPLY_MIN if d != "weed" else 10)
        minutes -= LAUNDER_MIN * (1 + sum(1 for v in self.fronts.values() if v > 0))

        # selling, drug by drug, best paying first
        day_rev = 0.0
        sold_any = {}
        limited = {"demand": False, "production": False, "labour": False}
        for d in sorted([d for d in DRUG_ORDER if self.unlocked(d)], key=lambda x: -street(x, self.purity(x))):
            orders, per_order = self.demand(d)
            want_units = orders * per_order
            if want_units <= 0:
                continue
            dm = DELIVERY_MIN[d] * (CAR_FACTOR if self.rank >= 1 else 1.0)
            can_orders = min(orders, self.stock[d] / max(per_order, 0.01), max(0.0, minutes) / dm)
            if can_orders + 1e-6 < orders:
                if self.stock[d] / max(per_order, 0.01) < max(0.0, minutes) / dm:
                    limited["production"] = True
                else:
                    limited["labour"] = True
            else:
                limited["demand"] = True
            broken = can_orders * s["fail"] * (1.0 + rng.uniform(-0.5, 0.5))
            good = max(0.0, can_orders - broken)
            minutes -= can_orders * dm
            units = good * per_order
            self.stock[d] -= units
            price = street(d, self.purity(d)) * self.factor(d) * (1 + self.price_pct(d))
            rev = units * price
            # arrests on the way
            for _ in range(int(round(can_orders))):
                p = s["arrest"] * (2.0 if self.star_streak > 0 else 1.0)
                if rng.random() < p:
                    self.arrests += 1
                    self.stock[d] = max(0.0, self.stock[d] - per_order)
                    lost = CASH_SHARE * (self.cash / s["players"])
                    self.cash -= lost
                    bail = BAIL_FIRST + BAIL_STEP * self.arrests_recent
                    self.bank -= bail * (2 if self.star_streak > 0 else 1)
                    self.arrests_recent += 1
                    self.quiet = 0
            day_rev += rev
            sold_any[d] = units
            # trust and word of mouth
            K = max(1, self.known[d])
            tr0, tg, tb = DRUGS[d]["trust"]
            need = statistics.mean(b[0] for b in DRUGS[d]["buyers"][:K]) if DRUGS[d]["per_purity"] else 0
            bonus = min(6, max(0, (self.purity(d) - need) / PURITY_TRUST)) if d != "tram" else 3
            self.trust[d] = min(100.0, max(0.0, self.trust[d] + (good * (tg + bonus) - broken * tb) / K))
            before = self.good[d]
            self.good[d] += good
            new = int(self.good[d] // DRUGS[d]["word"]) - int(before // DRUGS[d]["word"])
            self.known[d] = min(len(DRUGS[d]["buyers"]), self.known[d] + new)
            self.add_xp(good * XP_PER_DEAL[d])
        self.cash += day_rev
        self.earned_total += day_rev

        # police: star days and raids
        self.quiet += 1
        if self.quiet >= 3:
            self.arrests_recent = 0
        if rng.random() < s["star_day"]:
            self.star_streak += 1
        else:
            self.star_streak = max(0, self.star_streak - 1) if self.star_streak < 2 else 0
        raided = False
        if self.warned:
            self.warned = False
            raided = True
            self.raids += 1
            kept = RAID_KEPT_WARNED if s["heed_warning"] else 0.0
            for d in DRUG_ORDER:
                self.stock[d] *= kept
            self.pipeline = []
        if self.star_streak >= RAID[1]:
            self.warned = True
            self.star_streak = 0

        # laundering in the evening (the dirty cash needed for tomorrow's supplies is kept back)
        reserve = sum(self.production(d) * UNIT_COST_DIRTY[d] for d in DRUG_ORDER if self.unlocked(d)) + 100
        if self.rank >= PARTNER and not self.kvist and self.fronts.get("cafe", 0) > 0:
            reserve += KVIST_DIRTY  # with the yard next, a Partner crew holds back its dirty part
        cap = self.cap() * s["launder"]
        dep = max(0.0, min(cap, self.cash - reserve))
        self.cash -= dep
        self.bank += dep
        self.laundered_total += dep
        dirty_over = self.cash - reserve - dep > 50 and dep >= cap - 1
        if dirty_over:
            self.binding["laundering"] += 1
        # the one gate of the day: dirty cash left over the full cap means laundering held the crew back, whatever else
        # was short; otherwise unserved orders (stock or time) mean production or labour; otherwise demand
        gate = "laundering" if dirty_over else ("labour" if limited["labour"] else ("production" if limited["production"] else "demand"))
        self.binding[gate] += 1

        self.rows.append({"day": self.day, "bank": self.bank, "cash": self.cash, "rev": day_rev, "laundered": dep,
                          "cap": self.cap(), "xp": self.xp, "rank": RANKS[self.rank][0], "raided": raided,
                          "sold": {d: round(v) for d, v in sold_any.items()},
                          "made": {d: round(v) for d, v in made.items()},
                          "known": dict(self.known), "trust": {d: round(v) for d, v in self.trust.items()},
                          "tiers": dict(self.tier), "fronts": dict(self.fronts),
                          "purity": {d: round(self.purity(d)) for d in DRUG_ORDER if self.unlocked(d)},
                          "dirty_over": dirty_over, "limited": dict(limited), "gate": gate})
        self.day += 1

    def factor(self, d: str) -> float:
        """The price slider. Careful and careless keep one price; greedy takes the dearest price that still pays best
        over the buyers it knows (it reads the salty texts, but only to squeeze)."""
        if self.s["plan"] != "greedy":
            return self.s["factor"]
        pur = self.purity(d)
        known = [lim for need, lim in DRUGS[d]["buyers"][: self.known[d]] if need <= pur + 0.5]
        best, best_f = -1.0, self.s["factor"]
        for f in (1.2, 1.25, 1.3, 1.35, 1.4, 1.45, 1.5):
            v = f * sum(1 for lim in known if lim + 1e-6 >= f)
            if v > best + 1e-6 or (abs(v - best) < 1e-6 and f > best_f):
                best, best_f = v, f
        return best_f

    def active(self, d: str):
        """Buyers who are known, whose purity need is met and whose price limit is not passed."""
        pur = self.purity(d)
        f = self.factor(d)
        out = []
        for need, limit in DRUGS[d]["buyers"][: self.known[d]]:
            if need <= pur + 0.5 and limit + 1e-6 >= f:
                out.append((need, limit))
        return out

    def demand(self, d: str):
        dd = DRUGS[d]
        omin, omax, ppo, ocap = dd["orders"]
        first, per_trust, bcap = dd["bags"]
        K = self.known[d]
        act = self.active(d)
        if not act:
            return 0.0, 0.0
        tr = self.trust[d]
        n = tr / 40 + self.rng.randint(omin, omax) + max(0, K - dd["start"]) / ppo + CREW_ORDERS * (self.s["players"] - 1)
        n = min(n, ocap + CREW_ORDERS * (self.s["players"] - 1))
        n *= len(act) / K  # the others text nothing (salty) or cannot be served (purity)
        most = max(1, min(bcap, first + int(tr / per_trust)))
        return n, (1 + most) / 2.0

    def demand_estimate(self, d: str) -> float:
        dd = DRUGS[d]
        omin, omax, ppo, ocap = dd["orders"]
        first, per_trust, bcap = dd["bags"]
        K = self.known[d]
        act = self.active(d)
        if not act:
            return 0.0
        n = min(self.trust[d] / 40 + (omin + omax) / 2 + max(0, K - dd["start"]) / ppo, ocap) + CREW_ORDERS * (self.s["players"] - 1)
        n *= len(act) / K
        most = max(1, min(bcap, first + int(self.trust[d] / per_trust)))
        return n * (1 + most) / 2.0


def simulate(strat: str, seed: int, days: int = DAYS) -> Crew:
    c = Crew(strat, seed)
    for _ in range(days):
        c.run_day()
    return c


MILESTONES = ["Associate", "Vesuvio", "Gunvor won", "Tramadol", "Barber", "Senior Associate", "Amphetamine", "Car wash",
              "Manager", "Cocaine", "Solarium", "Director", "Partner", "Café", "Kvist yard"]


def spread(strat: str):
    runs = [simulate(strat, s) for s in range(SEEDS)]
    out = {}
    for m in MILESTONES:
        vals = sorted(r.events.get(m, 999) for r in runs)
        hit = [v for v in vals if v < 999]
        out[m] = {"median": statistics.median(vals), "lo": vals[int(0.1 * (len(vals) - 1))], "hi": vals[int(0.9 * (len(vals) - 1))],
                  "share": len(hit) / len(vals)}
    return runs, out


def sensitivity():
    """Careful crew, median of 10 seeds: how far one change moves the late unlocks."""
    def run():
        runs = [simulate("careful", sd) for sd in range(10)]
        return {m: statistics.median(r.events.get(m, 999) for r in runs) for m in ("Amphetamine", "Cocaine", "Partner", "Café", "Kvist yard")}

    def front(fid, key, val):
        f = next(x for x in FRONTS if x["id"] == fid)
        old = f[key]
        f[key] = val
        return lambda: f.__setitem__(key, old)

    def drug(d, key, val):
        old = DRUGS[d][key]
        DRUGS[d][key] = val
        return lambda: DRUGS[d].__setitem__(key, old)

    def prod(d, t, key, val):
        old = PROD[d][t][key]
        PROD[d][t][key] = val
        return lambda: PROD[d][t].__setitem__(key, old)

    def glob(name, val):
        old = globals()[name]
        globals()[name] = val
        return lambda: globals().__setitem__(name, old)

    cases = [("as proposed", lambda: (lambda: None)),
             ("car wash cap $5,000 -> $3,500", lambda: front("carwash", "cap", 3500)),
             ("barber cap $2,500 -> $1,800", lambda: front("barber", "cap", 1800)),
             ("all front caps +25%", lambda: _all_caps(1.25)),
             ("Vesuvio owned cap $2,000 -> $3,000 (today's value is $2,000)", lambda: front("vesuvio", "cap", 3000)),
             ("weed street price $60 -> $70 at 50%", lambda: drug("weed", "street_at_50", 70)),
             ("coke street $280 -> $350 at 50%", lambda: drug("coke", "street_at_50", 350)),
             ("amphetamine lab small $14,000 -> $20,000", lambda: prod("amph", 0, "price", 20000)),
             ("amphetamine lab small makes 40 -> 120 g a day", lambda: prod("amph", 0, "per_day", 120)),
             ("no extra orders for extra players", lambda: glob("CREW_ORDERS", 0))]
    out = []
    for label, apply in cases:
        undo = apply()
        try:
            out.append((label, run()))
        finally:
            undo()
    return out


def _all_caps(k):
    old = [f["cap"] for f in FRONTS]
    for f in FRONTS:
        f["cap"] = int(f["cap"] * k)
    def undo():
        for f, c in zip(FRONTS, old):
            f["cap"] = c
    return undo


def fmt_day(v):
    return "never" if v >= 999 else f"{v:g}"


def money(v):
    return f"${v:,.0f}"


# --------------------------------------------------------------------------------------------------------------------
# Chart (Pillow only)
# --------------------------------------------------------------------------------------------------------------------
def chart(path: str, careful: Crew, crews: dict[str, Crew]):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1600, 1180
    img = Image.new("RGB", (W, H), "#fcfcfb")
    dr = ImageDraw.Draw(img)

    def font(size, bold=False):
        for name in (("segoeuib.ttf" if bold else "segoeui.ttf"), "arial.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                pass
        return ImageFont.load_default()

    INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
    BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
    f_t, f_l, f_s = font(26, True), font(17), font(15)

    def panel(top, height, title, series, ymax, markers, legend):
        left, right = 110, W - 190
        bottom = top + height
        dr.text((left, top - 72), title, fill=INK, font=f_t)
        step = nice_step(ymax / 5)
        y = 0
        while y <= ymax + 1:
            py = bottom - (y / ymax) * height
            dr.line([(left, py), (right, py)], fill=GRID, width=1)
            label = f"${y / 1000:,.0f}k" if y >= 1000 else f"${y:,.0f}"
            dr.text((left - 12, py), label, fill=INK2, font=f_s, anchor="rm")
            y += step
        for d in range(0, DAYS + 1, 5):
            px = left + (d / DAYS) * (right - left)
            dr.text((px, bottom + 10), str(d), fill=INK2, font=f_s, anchor="mt")
        dr.text(((left + right) / 2, bottom + 34), "game day", fill=MUTED, font=f_s, anchor="mt")
        # unlock markers
        for i, (d, name) in enumerate(markers):
            px = left + (d / DAYS) * (right - left)
            dr.line([(px, top), (px, bottom)], fill="#c9c8c2", width=1)
            dr.text((px + 4, top + 4 + (i % 4) * 20), name, fill=INK2, font=f_s)
        for pts, color, label in series:
            xy = [(left + (d / DAYS) * (right - left), bottom - (min(v, ymax) / ymax) * height) for d, v in pts]
            dr.line(xy, fill=color, width=3, joint="curve")
            # direct label at the end
            ex, ey = xy[-1]
            dr.text((ex + 6, ey), label, fill=INK, font=f_s, anchor="lm")
        lx = left
        for color, label in legend:
            dr.rounded_rectangle([lx, top - 26, lx + 22, top - 16], radius=2, fill=color)
            dr.text((lx + 30, top - 21), label, fill=INK2, font=f_s, anchor="lm")
            lx += 40 + dr.textlength(label, font=f_s)

    def nice_step(x):
        e = 10 ** math.floor(math.log10(max(x, 1)))
        for m in (1, 2, 2.5, 5, 10):
            if m * e >= x:
                return m * e
        return 10 * e

    rows = careful.rows
    bank = [(r["day"], max(0, r["bank"])) for r in rows]
    cash = [(r["day"], max(0, r["cash"])) for r in rows]
    laund = []
    tot = 0
    for r in rows:
        tot += r["laundered"]
        laund.append((r["day"], r["cap"]))
    ymax1 = max(max(v for _, v in bank), max(v for _, v in cash), max(v for _, v in laund)) * 1.08
    marks = sorted((d, m) for m, d in careful.events.items() if m in MILESTONES and m != "Gunvor won")
    panel(110, 420, "Careful crew (3 players, seed 0): clean bank, dirty cash and laundering cap",
          [(bank, BLUE, "clean bank"), (cash, ORANGE, "dirty cash"), (laund, AQUA, "laundering cap / day")], ymax1, marks,
          [(BLUE, "clean bank (after purchases)"), (ORANGE, "dirty cash on hand"), (AQUA, "laundering cap per day")])

    series = []
    colors = {"careful": BLUE, "careless": ORANGE, "greedy": AQUA}
    ymax2 = 0
    for name, c in crews.items():
        acc = 0
        pts = []
        for r in c.rows:
            acc += r["laundered"]
            pts.append((r["day"], acc))
        ymax2 = max(ymax2, acc)
        series.append((pts, colors[name], name))
    marks2 = [(d, f"{n}: Partner") for n, c in crews.items() for m, d in c.events.items() if m == "Partner"]
    marks2 += [(d, f"{n}: Kvist") for n, c in crews.items() for m, d in c.events.items() if m == "Kvist yard"]
    panel(700, 380, "Money laundered so far, three crews (seed 0): laundering is the gate",
          series, ymax2 * 1.08, sorted(marks2), [(colors[n], n) for n in crews])
    img.save(path)


# --------------------------------------------------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------------------------------------------------
def table(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def show(v):
    if isinstance(v, dict) and "price" in v:
        if "cap" in v:
            before = f", ${v['before']:,}/day before buying" if v["before"] else ""
            return f"${v['price']:,}; cap ${v['cap']:,}/day{before}; ${v['income']}/morning"
        if "plants" in v:
            return f"${v['price']:,}: {v['plants']} plants × {v['per']} g, purity {v['purity']}"
        return f"${v['price']:,}: {v['per_day']}/day, purity {v['purity']}"
    if isinstance(v, list) and any(isinstance(x, dict) and "price" in x for x in v):
        return "; ".join(f"{n}: {show(x)}" for n, x in zip(("S", "M", "L"), v) if x is not None)
    if isinstance(v, dict):
        if all(isinstance(x, (int, float, str, tuple)) for x in v.values()):
            return "; ".join(f"{k}: {show(x)}" for k, x in v.items())
        return "; ".join(f"{k}: {show(x)}" for k, x in v.items())
    if isinstance(v, list):
        if v and all(isinstance(x, tuple) and len(x) == 2 and isinstance(x[1], float) for x in v):
            return ", ".join(f"{a}/{b:g}" for a, b in v)
        if v and isinstance(v[0], tuple) and isinstance(v[0][0], str):
            return " → ".join(f"{a} {b:,}" for a, b in v)
        return ", ".join(show(x) for x in v)
    if isinstance(v, tuple):
        return " / ".join(show(x) for x in v)
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def report(results, sample):
    careful_runs, careful = results["careful"]
    lines = []
    A = lines.append
    A("# Version 1 economy model")
    A("")
    A("Made by `art_src/balance/economy_v1.py` (plain Python, no Godot). **Do not edit by hand**: change the numbers in the "
      "script and run it again; this file and `economy_v1.png` are rewritten. Written 2 December 2026 for the version 1 "
      "decisions (`docs/decisions/2026-12-02-version1-city.md`). Nothing here is in the game yet: numbers marked "
      "**today** are read from `data/` and `scripts/systems/`, numbers marked **proposed** are this model's suggestion.")
    A("")
    A("## What the model is")
    A("")
    A("A day-by-day simulation of a crew. Each day: morning money (front income, upkeep, A-kassan), shopping from a "
      "priority list with clean money, production into storage (dirty supplies), selling to the buyers of each drug "
      "(orders a day, bags per order, purity needs and price limits, trust and word of mouth as in "
      "`scripts/systems/order_rules.gd`), the police (arrests on deliveries, star days and raids), XP and rank, then "
      "laundering in the evening up to the fronts' caps. Expected values with a seeded random part; each crew type is "
      f"run with {SEEDS} seeds and the 10th to 90th percentile is reported as the spread.")
    A("")
    A("**The rule it checks:** income is limited by **demand** and **laundering**, not by production. Production buildings "
      "are bought with clean money (so laundering gates them) and mainly raise purity, which opens pickier and richer "
      "buyers. The share of days each limit was the binding one is in the results.")
    A("")
    A("## Target curve")
    A("")
    A("A sandbox for about four evenings with friends, three hours each. A game day is about 18 real minutes, so an "
      "evening is about 10 game days: evening 1 ends with Vesuvio and tramadol, evening 2 with amphetamine, evening 3 "
      "with cocaine, evening 4 with Partner and the Kvist yard. Play goes on after.")
    A("")
    rows = []
    for m in MILESTONES:
        tgt = TARGETS.get(m)
        r = careful[m]
        ok = "" if tgt is None else ("yes" if tgt[0] <= r["median"] <= tgt[1] else "**no**")
        rows.append([m, "-" if tgt is None else f"{tgt[0]}-{tgt[1]}", fmt_day(r["median"]),
                     f"{fmt_day(r['lo'])}-{fmt_day(r['hi'])}", ok])
    A(table(rows, ["Unlock", "Target day", "Careful crew, median", "10-90%", "On target"]))
    A("")
    A("![Money over time](economy_v1.png)")
    A("")
    A("## Three crews: the spread")
    A("")
    for k, v in STRATEGIES.items():
        A(f"- **{k}**: {v['about']}.")
    A("")
    rows = []
    for m in MILESTONES:
        rows.append([m] + [f"{fmt_day(results[k][1][m]['median'])} ({fmt_day(results[k][1][m]['lo'])}-{fmt_day(results[k][1][m]['hi'])})"
                           + ("" if results[k][1][m]["share"] in (0, 1) else f", {results[k][1][m]['share']:.0%} reach it")
                           for k in STRATEGIES])
    A(table(rows, ["Unlock (median day, 10-90%)"] + list(STRATEGIES)))
    A("")
    rows = []
    for k in STRATEGIES:
        runs = results[k][0]
        def med(f):
            return statistics.median(f(r) for r in runs)
        rows.append([k, money(med(lambda r: r.earned_total)), money(med(lambda r: r.laundered_total)),
                     money(med(lambda r: r.rows[-1]["cash"])), money(med(lambda r: r.rows[-1]["bank"])),
                     f"{med(lambda r: r.raids):g}", f"{med(lambda r: r.arrests):g}",
                     f"{med(lambda r: r.binding['laundering']):g} / {med(lambda r: r.binding['demand']):g} / "
                     f"{med(lambda r: r.binding['production']):g} / {med(lambda r: r.binding['labour']):g}"])
    A(table(rows, [f"Crew (median of {SEEDS}, {DAYS} days)", "Sold for", "Laundered", "Dirty left", "Clean left", "Raids",
                   "Arrests", "Days gated by laundering / demand / production / labour"]))
    A("")
    A("Each day has one gate: **laundering** when dirty cash was left over after the full cap (then more sales or "
      "production would not have bought anything sooner); otherwise **production** or **labour** when orders went "
      "unserved for lack of stock or time; otherwise **demand** (every order served). Production days for the careful "
      "crew are the first three days (one plant), the boiler house's 32 bags a day in the few days between the car wash "
      "and the medium grow, and the three days before the first coca harvest.")
    A("")
    A("## How sensitive the curve is")
    A("")
    A("One change at a time, careful crew, median of 10 seeds. Production barely matters; front caps and the prices of "
      "the higher drugs move the late game.")
    A("")
    sens = sensitivity()
    A(table([[label] + [fmt_day(v) for v in r.values()] for label, r in sens],
            ["Change"] + list(sens[0][1].keys())))
    A("")
    A("## The careful crew day by day (seed 0)")
    A("")
    rows = []
    for r in sample.rows:
        if r["day"] in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 40, 45):
            sold = ", ".join(f"{d} {v}" for d, v in r["sold"].items())
            pur = ", ".join(f"{d} {v}" for d, v in r["purity"].items())
            fronts = ", ".join(f"{k}{'+' if v > 1 else ''}" for k, v in r["fronts"].items()) or "-"
            rows.append([r["day"], r["rank"], r["gate"], money(r["rev"]), money(r["laundered"]), money(r["cap"]), money(r["cash"]),
                         money(r["bank"]), sold, pur, fronts])
    A(table(rows, ["Day", "Rank", "Gate", "Sold for", "Laundered", "Cap", "Dirty", "Clean", "Units sold", "Purity", "Fronts"]))
    A("")
    A("## Every number")
    A("")
    A("**today** = in the game now (file named); **proposed** = new, to be tuned by playing. Buyer lists are "
      "`least purity/price limit`.")
    A("")
    group = None
    rows = []
    order = []
    for g, *_ in REGISTRY:
        if g not in order:
            order.append(g)
    for g, name, value, src, note in sorted(REGISTRY, key=lambda r: order.index(r[0])):
        if g != group:
            if rows:
                A(table(rows, ["Number", "Value", "Source", "Note"]))
                A("")
            A(f"### {g}")
            A("")
            rows = []
            group = g
        rows.append([name, show(value).replace("|", "/"), f"**{src}**" if src == "proposed" else src, note])
    if rows:
        A(table(rows, ["Number", "Value", "Source", "Note"]))
        A("")
    A("Buying order of the careful crew: " + " → ".join(CAREFUL_PLAN) + ". It saves for the next item rather than "
      "buying something further down. The greedy crew: " + " → ".join(GREEDY_PLAN) + ", buying anything it can afford.")
    A("")
    A(RISKS)
    A("")
    A(LONGPLAY)
    return "\n".join(lines) + "\n"


RISKS = """## Risks: where money could run away or stall

1. **Laundering is the gate from day 4 to the car wash (day 21), then demand is.** In that stretch the careful crew
   sells more than it may launder every day and the dirty pile grows to about $10,000 by day 20 (and to about $20,000
   when it saves the yard's dirty part). That is the gate working, but a pile nobody can spend feels broken if it grows
   further in the real game. Keep dirty-cash sinks that are worth it (Gittan's warehouse, bribes that clear a star,
   runners later, the Kvist yard's $15,000 dirty part), and let the phone say "laundering is your limit, buy a front"
   when the pile passes two days' cap. If the pile is still large after the sinks, raise front caps, not prices.
2. **After the car wash, demand is the gate, so the curve is robust.** The sensitivity table shows single changes
   moving the late unlocks by one to three days. The biggest levers are demand itself (weed street price, extra orders
   per player) and the early caps (Vesuvio owned, barber). Production numbers hardly matter: tripling the small lab's
   output changes nothing. Tune caps and street prices; leave production for how a building feels.
3. **Price above the limits.** Every buyer has a personal limit (1.1 to 1.5 times the street price). A crew that prices
   at 1.4x loses most buyers and sells less, but each sale pays more; because laundering binds anyway, a high price
   costs a greedy crew little once its fronts are full. Keep the salty texts and consider limits that fall when a
   buyer has been "dear" for days.
4. **Cocaine can run away late.** One gram is worth four to six weed bags. With the medium site (purity 70) and the baths
   (84) the richest buyers open and coke becomes the largest income; after the Kvist yard the careful crew launders
   $20,000 a day and banks $80,000 by day 45 with nothing left to buy. That is the sandbox after the summit, but it needs
   something to want (the baths at $120,000, the large lab, upgrades, later content). The gate (Senior Associate, the barber,
   five days of amphetamine) and the $28,000 site keep it out of the middle game.
5. **The boiler house caps weed at 32 bags a day (quality build) or 56 (quantity build); weed demand passes 32 around
   day 10.** The careful crew lives with it, because laundering is the gate then: buying the medium grow right after
   tramadol was tried and made amphetamine three days later (the $5,000 was missing for the barber). So production does
   limit weed, but it is not what holds the crew back. Medium and large buildings must buy something besides grams:
   purity (it opens the pickier, richer buyers: the proposed city weed buyers want 55 to 63%), fewer chores. If the real
   game gives bigger buildings only more grams, nobody should buy them. A greedy crew that makes all it can sinks dirty
   cash into stock nobody orders, which is its own punishment.
6. **Early stall.** Day 1 to 3 have almost no money: one plant, $150 severance, A-kassan $30. Today's fix (Zoran's
   packet on credit when stuck) must stay; a crew that is arrested on day 2 with the only harvest is the weakest point.
7. **The spread is wide by design.** All three crews reach Associate on day 7 (XP comes from deals), but a careless crew
   buys Vesuvio about four days later, reaches cocaine around day 41 instead of 24 and does not reach the Kvist yard in
   45 days; a greedy crew that spends on production first gets Partner on day 32 but rarely cocaine (the barber and
   fronts come too late) and never the yard. If friends play carelessly on purpose (fun first), soften raids and broken
   promises (trust lost 15 -> 10) rather than make the numbers easier for everyone.
8. **Raids are rare for careful crews** (no stars, no raids) and come once or twice in 45 days for careless and greedy
   ones, as decided. Raids take goods and plants, never equipment, so they never stall a crew; they cost a few days of
   stock. Arrests hurt more: about 15 in 45 days for careless and greedy crews, each taking half a pocket of cash.
9. **Crew size.** Demand barely grows with players (one extra order a day per drug per extra player, proposed), so a
   crew of four is not much faster than two; labour never binds a careful crew of three. Good for balance, but four
   friends may want more to do: give the extra hands jobs (car thefts, the chop shop, fights) rather than more income."""


LONGPLAY = """## How `tests/tools/longplay.gd` should check the real game later

Today the scripted player plays the weed loop until Vesuvio. To check the real game against this model:

1. **One run per unlock, with targets from this file.** Add `--until=tramadol|amphetamine|cocaine|partner|kvist` and
   print one `LONGPLAY_UNLOCK name=day` line per milestone in the table above; a quick wrapper (Python, like
   `tests/coop/run.py`) compares them with the target ranges and fails outside them. Keep the run off the quick tests
   (it takes minutes); run it after balance changes.
2. **Same buying order as the model.** Replace `_upgrades()` with the careful list (`CAREFUL_PLAN` in the model) read
   from one data file both use, so a change in one shows in both. `--greedy` already exists; add `--careless` (breaks
   one promise in six, forgets laundering half the time, a lower price).
3. **Print the same day line.** Sold per drug, laundered, cap, dirty, clean, rank, XP, buyers known, trust, purity:
   the columns of the day table above, so a diff against the model's careful crew is easy (write it as CSV beside the
   log).
4. **Check the limits.** For each day print which limit bound (unserved orders for lack of stock or time, dirty cash
   over the cap). The run fails if production or labour binds on more than a few days for the careful crew, i.e. if
   income ever comes from making more rather than from more demand or laundering.
5. **Several players.** The bot is one player today. A careful crew of three is the target: either run two or three
   bots through the co-op harness, or scale the bot's time budget (the model gives each player 950 game minutes).
6. **Police.** The careful bot must never be raided (`longplay` already plans this for step 12); a `--wanted` run that
   attacks an officer on two days running must see the warning text and a raid the day after.
7. **Seeds.** Run five market seeds and report the median and range, like the model, so one lucky seed does not decide
   a balance change. Log every number changed, as night plan 3 did."""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = {k: spread(k) for k in STRATEGIES}
    sample = simulate("careful", 0)
    crews = {k: simulate(k, 0) for k in STRATEGIES}
    chart(os.path.join(OUT_DIR, "economy_v1.png"), sample, crews)
    with open(os.path.join(OUT_DIR, "ECONOMY_V1.md"), "w", encoding="utf-8") as f:
        f.write(report(results, sample))
    for k in STRATEGIES:
        print(k, {m: (v["median"], v["lo"], v["hi"]) for m, v in results[k][1].items()})
    if "--print" in sys.argv:
        for r in sample.rows:
            print(r["day"], r["rank"], round(r["xp"]), "rev", round(r["rev"]), "laund", round(r["laundered"]), "cap", r["cap"],
                  "dirty", round(r["cash"]), "clean", round(r["bank"]), r["sold"], r["purity"], r["known"], r["fronts"],
                  {k: v for k, v in r["limited"].items() if v}, "OVER" if r["dirty_over"] else "")


if __name__ == "__main__":
    main()
