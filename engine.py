"""
CRL Scout — Analytics Engine v4
• Accepts real battle data from fetcher.py when a CR_API_KEY is present.
• Falls back to a deterministic 25-battle simulation keyed on the player tag.
• All stats (win rates, win conditions, blind spots, bans) are computed
  bottom-up from the battle list — real or simulated — so the pipeline is
  identical in both modes.
"""

import hashlib
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional

# ─────────────────────────────────────────────────────────────
# TAXONOMY
# ─────────────────────────────────────────────────────────────

ARCHETYPES = ["Beatdown", "Cycle", "Control", "Siege", "Bridge Spam", "Bait", "Graveyard"]

CHAMPIONS: set[str] = {
    "Golden Knight", "Skeleton King", "Archer Queen",
    "Mighty Miner", "Monk", "Little Prince",
}
EVOLUTIONS: set[str] = {
    "Evo Goblin Barrel", "Evo Barbarians", "Evo Skeleton Army",
    "Evo Royal Giant", "Evo Bats", "Evo Giant Skeleton",
    "Evo Ice Spirit", "Evo Firecracker", "Evo Valkyrie",
    "Evo Mortar", "Evo Tesla", "Evo Bomber",
}

def card_type(name: str) -> str:
    if name in CHAMPIONS:  return "Champion"
    if name in EVOLUTIONS: return "Evolution"
    return "Card"

# ─────────────────────────────────────────────────────────────
# DECK TEMPLATES (simulation)
# ─────────────────────────────────────────────────────────────

DECK_TEMPLATES: dict[str, list[list[str]]] = {
    "Beatdown": [
        ["Golem","Night Witch","Baby Dragon","Mega Minion","Lumberjack","Elixir Collector","Lightning","Zap"],
        ["Golem","Baby Dragon","Mega Minion","Evo Barbarians","Lumberjack","Elixir Collector","Lightning","Zap"],
        ["Lava Hound","Balloon","Mega Minion","Inferno Dragon","Tombstone","Evo Bats","Arrows","Golden Knight"],
        ["Lava Hound","Balloon","Baby Dragon","Minion Horde","Evo Bats","Tombstone","Arrows","Skeleton King"],
        ["Golem","Night Witch","Mega Minion","Evo Giant Skeleton","Elixir Collector","Lightning","Zap","Archer Queen"],
    ],
    "Cycle": [
        ["Hog Rider","Musketeer","Evo Ice Spirit","Cannon","Log","Fireball","Skeletons","Knight"],
        ["Hog Rider","Musketeer","Ice Spirit","Cannon","Log","Fireball","Skeletons","Mighty Miner"],
        ["Hog Rider","Valkyrie","Evo Ice Spirit","Tesla","Log","Fireball","Skeletons","Archer Queen"],
        ["Miner","Wall Breakers","Evo Ice Spirit","Cannon","Log","Fireball","Skeletons","Musketeer"],
        ["Hog Rider","Evo Ice Spirit","Cannon","Skeletons","Log","Fireball","Ice Golem","Little Prince"],
    ],
    "Control": [
        ["Graveyard","Ice Golem","Guards","Tornado","Dark Prince","Poison","Inferno Tower","Archer Queen"],
        ["Graveyard","Ice Golem","Guards","Tornado","Knight","Poison","Inferno Tower","Monk"],
        ["Graveyard","Ice Golem","Guards","Tornado","Dark Prince","Freeze","Inferno Tower","Skeleton King"],
        ["X-Bow","Tesla","Evo Ice Spirit","Log","Archers","Knight","Fireball","Archer Queen"],
    ],
    "Siege": [
        ["X-Bow","Tesla","Evo Tesla","Log","Fireball","Archers","Knight","Evo Ice Spirit"],
        ["Evo Mortar","Tesla","Log","Fireball","Archers","Evo Barbarians","Knight","Evo Ice Spirit"],
        ["X-Bow","Tesla","Log","Fireball","Archers","Knight","Evo Ice Spirit","Little Prince"],
        ["Mortar","Evo Mortar","Tesla","Log","Fireball","Archers","Evo Barbarians","Skeleton King"],
    ],
    "Bridge Spam": [
        ["Ram Rider","Hog Rider","Dark Prince","Electro Wizard","Zap","Fireball","Evo Bats","Golden Knight"],
        ["Ram Rider","Battle Ram","Dark Prince","Bandit","Zap","Fireball","Evo Bats","Skeleton King"],
        ["Hog Rider","Ram Rider","Dark Prince","Electro Wizard","Zap","Fireball","Evo Bats","Little Prince"],
        ["Ram Rider","Hog Rider","Bandit","Dark Prince","Zap","Fireball","Evo Bats","Archer Queen"],
    ],
    "Bait": [
        ["Goblin Barrel","Princess","Goblin Gang","Minion Horde","Rocket","Tornado","Inferno Tower","Evo Skeleton Army"],
        ["Evo Goblin Barrel","Princess","Goblin Gang","Minion Horde","Rocket","Tornado","Inferno Tower","Skeleton King"],
        ["Goblin Barrel","Princess","Goblin Gang","Barbarian Barrel","Rocket","Tornado","Inferno Tower","Archer Queen"],
        ["Goblin Barrel","Evo Goblin Barrel","Princess","Minion Horde","Rocket","Tornado","Inferno Tower","Little Prince"],
    ],
    "Graveyard": [
        ["Graveyard","Balloon","Ice Golem","Dark Prince","Tornado","Poison","Lumberjack","Monk"],
        ["Graveyard","Balloon","Ice Golem","Guards","Tornado","Freeze","Lumberjack","Archer Queen"],
        ["Graveyard","Balloon","Ice Golem","Dark Prince","Tornado","Poison","Lumberjack","Skeleton King"],
        ["Graveyard","Ice Golem","Guards","Tornado","Dark Prince","Poison","Inferno Tower","Monk"],
    ],
}

ARCH_WIN_CONDITIONS: dict[str, list[str]] = {
    "Beatdown":    ["Golem","Lava Hound","Balloon","Giant","Night Witch"],
    "Cycle":       ["Hog Rider","Miner","Wall Breakers","Ram Rider"],
    "Control":     ["Graveyard","X-Bow","Archer Queen","Inferno Tower"],
    "Siege":       ["X-Bow","Mortar","Evo Mortar","Royal Giant","Evo Royal Giant"],
    "Bridge Spam": ["Ram Rider","Hog Rider","Battle Ram","Bandit"],
    "Bait":        ["Goblin Barrel","Evo Goblin Barrel","Princess"],
    "Graveyard":   ["Graveyard","Balloon"],
}

ARCH_SUPPORT_CARDS: dict[str, list[str]] = {
    "Beatdown":    ["Baby Dragon","Mega Minion","Lumberjack","Elixir Collector","Lightning","Tombstone","Inferno Dragon"],
    "Cycle":       ["Ice Spirit","Evo Ice Spirit","Log","Cannon","Musketeer","Skeletons","Valkyrie"],
    "Control":     ["Tornado","Freeze","Lightning","Guards","Zap","Ice Golem","Poison","Dark Prince"],
    "Siege":       ["Tesla","Evo Tesla","Archers","Evo Barbarians","Log","Knight"],
    "Bridge Spam": ["Dark Prince","Electro Wizard","Zap","Fireball","Evo Bats","Bandit"],
    "Bait":        ["Goblin Gang","Minion Horde","Rocket","Tornado","Barbarian Barrel","Evo Skeleton Army"],
    "Graveyard":   ["Poison","Ice Golem","Guards","Tornado","Dark Prince","Lumberjack","Freeze"],
}

STRUCTURAL_COUNTERS: dict[str, list[dict]] = {
    "Beatdown":    [{"archetype":"Control",     "reason":"Inferno Tower + spell cycle negates tank push"},
                   {"archetype":"Siege",        "reason":"Defensive buildings absorb tank while chipping"}],
    "Cycle":       [{"archetype":"Bait",        "reason":"Swarm units overwhelm low-cost cycle defences"},
                   {"archetype":"Bridge Spam",  "reason":"Relentless dual-lane pressure disrupts cycle rhythm"}],
    "Control":     [{"archetype":"Graveyard",   "reason":"Poison + Graveyard burns through control spells"},
                   {"archetype":"Bait",         "reason":"Multiple threat types exhaust the spell rotation"}],
    "Siege":       [{"archetype":"Beatdown",    "reason":"High-HP tank soaks chip damage while counter-pushing"},
                   {"archetype":"Bridge Spam",  "reason":"Fast split-lane pressure bypasses defensive buildings"}],
    "Bridge Spam": [{"archetype":"Control",     "reason":"Single-target point defences shut down individual units"},
                   {"archetype":"Beatdown",     "reason":"Tank absorbs damage and enables lethal counter-push"}],
    "Bait":        [{"archetype":"Cycle",       "reason":"Consistent cheap spells remove bait units efficiently"},
                   {"archetype":"Siege",        "reason":"Out-of-reach chip bypasses bait trigger windows"}],
    "Graveyard":   [{"archetype":"Control",     "reason":"AOE spells instantly clear Graveyard skeleton spawns"},
                   {"archetype":"Bridge Spam",  "reason":"Continuous aggression prevents Graveyard placement"}],
}

MATCHUP_MATRIX: dict[str, dict[str, float]] = {
    "Beatdown":    {"Beatdown":50,"Cycle":57,"Control":40,"Siege":43,"Bridge Spam":54,"Bait":46,"Graveyard":61},
    "Cycle":       {"Beatdown":43,"Cycle":50,"Control":53,"Siege":56,"Bridge Spam":45,"Bait":42,"Graveyard":52},
    "Control":     {"Beatdown":60,"Cycle":47,"Control":50,"Siege":58,"Bridge Spam":62,"Bait":43,"Graveyard":41},
    "Siege":       {"Beatdown":57,"Cycle":44,"Control":42,"Siege":50,"Bridge Spam":47,"Bait":55,"Graveyard":54},
    "Bridge Spam": {"Beatdown":46,"Cycle":55,"Control":38,"Siege":53,"Bridge Spam":50,"Bait":56,"Graveyard":48},
    "Bait":        {"Beatdown":54,"Cycle":58,"Control":57,"Siege":45,"Bridge Spam":44,"Bait":50,"Graveyard":47},
    "Graveyard":   {"Beatdown":39,"Cycle":48,"Control":59,"Siege":46,"Bridge Spam":52,"Bait":53,"Graveyard":50},
}

META_WEIGHTS = {
    "Beatdown":0.20,"Cycle":0.19,"Control":0.14,
    "Graveyard":0.15,"Bridge Spam":0.13,"Bait":0.11,"Siege":0.08,
}

SYNERGY_PAIRS: list[tuple[str,str,float]] = [
    ("Golem","Night Witch",0.88), ("Golem","Baby Dragon",0.80),
    ("Lava Hound","Balloon",0.96), ("Lava Hound","Inferno Dragon",0.76),
    ("Hog Rider","Evo Ice Spirit",0.72), ("Goblin Barrel","Princess",0.83),
    ("Evo Goblin Barrel","Princess",0.91), ("Graveyard","Poison",0.89),
    ("Graveyard","Freeze",0.82), ("X-Bow","Evo Tesla",0.79),
    ("Evo Mortar","Mortar",0.95), ("Ram Rider","Hog Rider",0.70),
    ("Balloon","Freeze",0.86), ("Balloon","Lumberjack",0.77),
    ("Ram Rider","Golden Knight",0.74), ("Monk","Graveyard",0.79),
    ("Archer Queen","Graveyard",0.73),
]

# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────

def tag_rng(tag: str) -> np.random.Generator:
    h = hashlib.sha256(tag.upper().strip("#").encode()).hexdigest()
    return np.random.default_rng(int(h, 16) % (2**31))


def classify_deck(card_names: list[str]) -> str:
    """Map a real 8-card deck to the closest archetype."""
    scores: dict[str, float] = {a: 0.0 for a in ARCHETYPES}
    card_set = set(card_names)
    for arch, wcs in ARCH_WIN_CONDITIONS.items():
        for c in wcs:
            if c in card_set:
                scores[arch] += 3.0
    for arch, supports in ARCH_SUPPORT_CARDS.items():
        for c in supports:
            if c in card_set:
                scores[arch] += 1.0
    return max(scores, key=lambda k: scores[k])


# ─────────────────────────────────────────────────────────────
# SIMULATION (fallback)
# ─────────────────────────────────────────────────────────────

def _player_arch_probs(rng: np.random.Generator) -> tuple[str, str, np.ndarray]:
    conc = np.ones(len(ARCHETYPES)) * 0.3
    pi = int(rng.integers(0, len(ARCHETYPES)))
    si = int((pi + rng.integers(1, 3)) % len(ARCHETYPES))
    conc[pi] = 5.0
    conc[si] = 2.2
    return ARCHETYPES[pi], ARCHETYPES[si], rng.dirichlet(conc)


def simulate_battles(tag: str, n: int = 25) -> tuple[list[dict], str, str]:
    rng  = tag_rng(tag)
    prim, sec, arch_probs = _player_arch_probs(rng)
    skill = float(rng.uniform(0.40, 0.66))
    opp_archs   = list(META_WEIGHTS.keys())
    meta_wts    = list(META_WEIGHTS.values())

    battles = []
    for i in range(n):
        pa = str(rng.choice(ARCHETYPES, p=arch_probs))
        pt = DECK_TEMPLATES[pa][int(rng.integers(0, len(DECK_TEMPLATES[pa])))]
        oa = str(rng.choice(opp_archs, p=meta_wts))
        ot = DECK_TEMPLATES[oa][int(rng.integers(0, len(DECK_TEMPLATES[oa])))]

        wp = float(np.clip(MATCHUP_MATRIX[pa][oa]/100*0.55 + skill*0.45, 0.18, 0.88))
        won = bool(rng.random() < wp)
        if won:
            pc = int(rng.choice([1,2,3], p=[0.25,0.45,0.30]))
            oc = int(rng.integers(0, pc))
        else:
            oc = int(rng.choice([1,2,3], p=[0.25,0.45,0.30]))
            pc = int(rng.integers(0, oc))

        battles.append({"battle_num":i+1,"player_arch":pa,"player_deck":list(pt),
                         "opponent_arch":oa,"opponent_deck":list(ot),
                         "won":won,"player_crowns":pc,"opponent_crowns":oc,
                         "result":"Win" if won else "Loss"})
    return battles, prim, sec


def enrich_real_battles(raw: list[dict]) -> tuple[list[dict], str, str]:
    """Convert fetched battles to our internal format and detect primary arch."""
    enriched = []
    for i, b in enumerate(raw):
        pa = classify_deck(b["player_deck"])
        oa = classify_deck(b["opponent_deck"])
        enriched.append({
            "battle_num":     i + 1,
            "player_arch":    pa,
            "player_deck":    b["player_deck"],
            "opponent_arch":  oa,
            "opponent_deck":  b["opponent_deck"],
            "won":            b["won"],
            "player_crowns":  b["player_crowns"],
            "opponent_crowns":b["opponent_crowns"],
            "result":         "Win" if b["won"] else "Loss",
        })

    # Primary = most-used archetype
    from collections import Counter
    arch_counts = Counter(b["player_arch"] for b in enriched)
    primary   = arch_counts.most_common(1)[0][0]
    secondary = arch_counts.most_common(2)[1][0] if len(arch_counts) > 1 else primary
    return enriched, primary, secondary


# ─────────────────────────────────────────────────────────────
# STAT COMPUTATION (bottom-up, same for real + simulated)
# ─────────────────────────────────────────────────────────────

def compute_stats(battles: list[dict], primary_arch: str) -> dict:
    total = len(battles)
    wins  = sum(1 for b in battles if b["won"])

    # Archetype breakdown
    arch_data: dict[str,dict] = {}
    for b in battles:
        a = b["player_arch"]
        arch_data.setdefault(a, {"games":0,"wins":0})
        arch_data[a]["games"] += 1
        arch_data[a]["wins"]  += int(b["won"])
    arch_rows = [{"Archetype":a,"Games":d["games"],"Wins":d["wins"],
                  "Win Rate %":round(d["wins"]/d["games"]*100,1),
                  "Share %":round(d["games"]/total*100,1),
                  "IsPrimary":a==primary_arch}
                 for a,d in arch_data.items()]
    df_arch = pd.DataFrame(arch_rows).sort_values("Games",ascending=False).reset_index(drop=True)

    # Card stats
    all_wcs = {c for wcs in ARCH_WIN_CONDITIONS.values() for c in wcs}
    card_data: dict[str,dict] = {}
    for b in battles:
        for card in b["player_deck"]:
            card_data.setdefault(card,{"apps":0,"wins":0})
            card_data[card]["apps"] += 1
            card_data[card]["wins"] += int(b["won"])

    wc_rows, card_rows = [], []
    for card, d in card_data.items():
        if d["apps"] < 2: continue
        wr    = round(d["wins"]/d["apps"]*100,1)
        usage = round(d["apps"]/total*100,1)
        ctype = card_type(card)
        card_rows.append({"Card":card,"Usage %":usage,"Win Rate %":wr,"Type":ctype})
        if card in all_wcs or ctype in ("Champion","Evolution"):
            wc_rows.append({"Win Condition":card,"Games":d["apps"],"Win Rate %":wr,
                            "Type":ctype,
                            "Threat":"🔴 High" if wr>=62 else("🟡 Medium" if wr>=52 else"🟢 Low")})

    df_wc    = pd.DataFrame(wc_rows).sort_values("Win Rate %",ascending=False).reset_index(drop=True)
    df_cards = pd.DataFrame(card_rows).sort_values("Usage %",ascending=False).reset_index(drop=True)

    # Blind spots
    opp_data: dict[str,dict] = {}
    for b in battles:
        o = b["opponent_arch"]
        opp_data.setdefault(o,{"games":0,"losses":0})
        opp_data[o]["games"]  += 1
        opp_data[o]["losses"] += int(not b["won"])
    blind_rows = []
    for ct in STRUCTURAL_COUNTERS.get(primary_arch,[]):
        arch = ct["archetype"]
        d    = opp_data.get(arch,{"games":1,"losses":0})
        lr   = round(d["losses"]/max(d["games"],1)*100,1)
        anc  = round(lr*0.6+(100-MATCHUP_MATRIX[primary_arch][arch])*0.4,1)
        blind_rows.append({"Counter Archetype":arch,"Loss Rate %":anc,
                           "Games vs":d["games"],"Why":ct["reason"],
                           "Threat":"🔴 Critical" if anc>=62 else"🟡 Significant"})

    # Counter cards (in opponent deck when player lost)
    cc: dict[str,int] = {}
    for b in battles:
        if not b["won"]:
            for card in b["opponent_deck"]:
                cc[card] = cc.get(card,0)+1
    df_counters = (pd.DataFrame([{"Card":c,"Times Appeared in Losses":n,"Type":card_type(c)}
                                  for c,n in cc.items() if n>=2])
                     .sort_values("Times Appeared in Losses",ascending=False)
                     .head(10).reset_index(drop=True))

    return {
        "total":total,"wins":wins,"losses":total-wins,
        "overall_wr":round(wins/total*100,1) if total else 0,
        "df_arch":df_arch,"df_wc":df_wc,"df_cards":df_cards,
        "blind_spots":blind_rows,"df_counters":df_counters,
        "recent_form":["W" if b["won"] else "L" for b in battles[-10:]],
    }


# ─────────────────────────────────────────────────────────────
# BAN ENGINE
# ─────────────────────────────────────────────────────────────

def _syn(card:str, deck:list[str]) -> float:
    b=0.0
    for a,bb,s in SYNERGY_PAIRS:
        if card==a and bb in deck: b+=s*14
        elif card==bb and a in deck: b+=s*11
    return b

def compute_bans(stats:dict, all_played:list[str]) -> list[dict]:
    scores: dict[str,float] = {}
    for _,row in stats["df_wc"].iterrows():
        card=row["Win Condition"]; wr=row["Win Rate %"]; g=row["Games"]
        mult=1.6 if row["Type"]=="Champion" else(1.4 if row["Type"]=="Evolution" else 1.0)
        scores[card]=scores.get(card,0)+(wr-50)*2.8*mult+g*0.8
    for _,row in stats["df_cards"].iterrows():
        card=row["Card"]; wr=row["Win Rate %"]; us=row["Usage %"]
        mult=1.4 if row["Type"]=="Champion" else(1.25 if row["Type"]=="Evolution" else 1.0)
        scores[card]=scores.get(card,0)+((wr-50)*1.5+us*0.4)*mult
    for card in list(scores): scores[card]+=_syn(card,all_played)
    ranked=sorted(scores.items(),key=lambda x:x[1],reverse=True)
    top=ranked[0][1] if ranked else 1.0
    out=[]
    for card,score in ranked[:8]:
        ctype=card_type(card)
        wr_r=stats["df_cards"][stats["df_cards"]["Card"]==card]
        wc_r=stats["df_wc"][stats["df_wc"]["Win Condition"]==card]
        wr=float(wr_r["Win Rate %"].values[0]) if not wr_r.empty else(
           float(wc_r["Win Rate %"].values[0]) if not wc_r.empty else 0.0)
        us=float(wr_r["Usage %"].values[0]) if not wr_r.empty else 0.0
        conf=round(score/top*100)
        pri="🔴 MUST BAN" if conf>=85 else("🟡 STRONG BAN" if conf>=60 else"🟢 CONSIDER")
        syn=_syn(card,all_played)
        reasons=[]
        if wr>=60: reasons.append(f"{wr}% win rate")
        if us>=70:  reasons.append(f"{us}% deck presence")
        if ctype in("Champion","Evolution"): reasons.append(f"{ctype}-tier")
        if syn>5:
            partners=[b for a,b,_ in SYNERGY_PAIRS if a==card and b in all_played]
            partners+=[a for a,b,_ in SYNERGY_PAIRS if b==card and a in all_played]
            if partners: reasons.append(f"breaks synergy with {partners[0]}")
        out.append({"Card":card,"Type":ctype,"Raw Score":round(score,1),
                    "Confidence":conf,"Win Rate %":round(wr,1),"Usage %":round(us,1),
                    "Priority":pri,"Key Reasons":" · ".join(reasons) or "Structural threat"})
    return out


# ─────────────────────────────────────────────────────────────
# PUBLIC PIPELINE
# ─────────────────────────────────────────────────────────────

def analyse_tag(tag: str,
                real_player: Optional[dict] = None,
                real_battles: Optional[list[dict]] = None) -> dict:
    """
    If real_player / real_battles are provided (from fetcher.py), use them.
    Otherwise generate deterministic simulation from the tag.
    """
    tag_clean = tag.upper().strip("#")
    rng       = tag_rng(tag_clean)
    data_source = "live"

    if real_battles and len(real_battles) >= 5:
        battles, primary, secondary = enrich_real_battles(real_battles)
    else:
        battles, primary, secondary = simulate_battles(tag_clean)
        data_source = "simulated"

    if real_player:
        trophies = real_player["trophies"]
        pb       = real_player["bestTrophies"]
        name     = real_player.get("name","")
        total_b  = real_player["battleCount"]
        total_w  = real_player["wins"]
        total_l  = real_player["losses"]
    else:
        skill    = sum(1 for b in battles if b["won"]) / len(battles)
        trophies = int(6500 + skill*3000 + int(rng.integers(-300,300)))
        pb       = trophies + int(rng.integers(50,700))
        name     = ""
        total_b  = len(battles)
        total_w  = sum(1 for b in battles if b["won"])
        total_l  = total_b - total_w

    stats    = compute_stats(battles, primary)
    all_played = [c for b in battles for c in b["player_deck"]]
    bans     = compute_bans(stats, all_played)

    return {
        "tag": tag_clean, "name": name,
        "trophies": trophies, "pb": pb,
        "primary_arch": primary, "secondary_arch": secondary,
        "battles": battles, "bans": bans,
        "data_source": data_source,
        "total_battles_career": total_b,
        "career_wins": total_w, "career_losses": total_l,
        **stats,
    }


# ─────────────────────────────────────────────────────────────
# HEAD-TO-HEAD
# ─────────────────────────────────────────────────────────────

def head_to_head(d1: dict, d2: dict) -> dict:
    """Compare two analysed profiles and return a structured matchup report."""
    p1, p2 = d1["primary_arch"], d2["primary_arch"]

    raw_wr1 = MATCHUP_MATRIX[p1][p2]
    raw_wr2 = MATCHUP_MATRIX[p2][p1]

    # Adjust for each player's actual win rate vs. expected
    skill1 = d1["overall_wr"] - 50
    skill2 = d2["overall_wr"] - 50
    adj1   = round(raw_wr1 + skill1*0.3 - skill2*0.3, 1)
    adj2   = round(100 - adj1, 1)
    adj1   = round(max(20, min(80, adj1)), 1)
    adj2   = round(100 - adj1, 1)

    # Which archetype is favoured?
    counters_p1 = [c["archetype"] for c in STRUCTURAL_COUNTERS.get(p1,[])]
    counters_p2 = [c["archetype"] for c in STRUCTURAL_COUNTERS.get(p2,[])]

    advantage = "Even"
    if adj1 >= 55: advantage = f"#{d1['tag']} favoured"
    elif adj2 >= 55: advantage = f"#{d2['tag']} favoured"

    # Ban advice: for each player, top 2 bans from opponent's profile
    bans_vs_p2 = d2["bans"][:3]   # what p1 should ban from p2's kit
    bans_vs_p1 = d1["bans"][:3]   # what p2 should ban from p1's kit

    # Key battlegrounds: cards both players use → likely to clash
    deck1 = {c for b in d1["battles"] for c in b["player_deck"]}
    deck2 = {c for b in d2["battles"] for c in b["player_deck"]}
    shared = deck1 & deck2

    return {
        "tag1": d1["tag"], "tag2": d2["tag"],
        "arch1": p1,       "arch2": p2,
        "wr1": adj1,       "wr2": adj2,
        "advantage": advantage,
        "bans_for_p1": bans_vs_p2,
        "bans_for_p2": bans_vs_p1,
        "shared_cards": list(shared)[:8],
        "p1_counter_weaknesses": counters_p1,
        "p2_counter_weaknesses": counters_p2,
        "matchup_reason": (
            STRUCTURAL_COUNTERS.get(p1,[{}]+[{}])[0].get("reason","") if p2 in counters_p1
            else STRUCTURAL_COUNTERS.get(p2,[{}]+[{}])[0].get("reason","")
        ),
    }


# ─────────────────────────────────────────────────────────────
# META SNAPSHOT
# ─────────────────────────────────────────────────────────────

META_WIN_RATES: dict[str,float] = {
    "Beatdown":50.8,"Cycle":51.2,"Control":52.1,
    "Siege":50.3,"Bridge Spam":49.7,"Bait":51.8,"Graveyard":50.5,
}

TOP_META_CARDS = [
    {"Card":"Goblin Barrel","Usage %":38,"Win Rate %":55.2,"Archetype":"Bait","Type":"Card"},
    {"Card":"Hog Rider",    "Usage %":35,"Win Rate %":53.8,"Archetype":"Cycle","Type":"Card"},
    {"Card":"Archer Queen", "Usage %":31,"Win Rate %":54.1,"Archetype":"Control","Type":"Champion"},
    {"Card":"Golem",        "Usage %":28,"Win Rate %":52.4,"Archetype":"Beatdown","Type":"Card"},
    {"Card":"Ram Rider",    "Usage %":25,"Win Rate %":51.9,"Archetype":"Bridge Spam","Type":"Card"},
    {"Card":"Evo Ice Spirit","Usage %":42,"Win Rate %":52.6,"Archetype":"Cycle","Type":"Evolution"},
    {"Card":"Evo Goblin Barrel","Usage %":22,"Win Rate %":56.1,"Archetype":"Bait","Type":"Evolution"},
    {"Card":"Graveyard",    "Usage %":29,"Win Rate %":53.3,"Archetype":"Graveyard","Type":"Card"},
    {"Card":"X-Bow",        "Usage %":18,"Win Rate %":51.7,"Archetype":"Siege","Type":"Card"},
    {"Card":"Lava Hound",   "Usage %":20,"Win Rate %":53.0,"Archetype":"Beatdown","Type":"Card"},
    {"Card":"Golden Knight","Usage %":27,"Win Rate %":52.8,"Archetype":"Bridge Spam","Type":"Champion"},
    {"Card":"Monk",         "Usage %":24,"Win Rate %":53.6,"Archetype":"Graveyard","Type":"Champion"},
    {"Card":"Evo Barbarians","Usage %":33,"Win Rate %":51.4,"Archetype":"Siege","Type":"Evolution"},
    {"Card":"Princess",     "Usage %":30,"Win Rate %":53.9,"Archetype":"Bait","Type":"Card"},
    {"Card":"Skeleton King","Usage %":19,"Win Rate %":51.1,"Archetype":"Beatdown","Type":"Champion"},
]

TOP_BANNED_CARDS = [
    {"Card":"Goblin Barrel","Bans":87,"Archetype":"Bait"},
    {"Card":"Archer Queen", "Bans":76,"Archetype":"Control"},
    {"Card":"Evo Goblin Barrel","Bans":71,"Archetype":"Bait"},
    {"Card":"Golem",        "Bans":65,"Archetype":"Beatdown"},
    {"Card":"Graveyard",    "Bans":62,"Archetype":"Graveyard"},
    {"Card":"Hog Rider",    "Bans":58,"Archetype":"Cycle"},
    {"Card":"Ram Rider",    "Bans":54,"Archetype":"Bridge Spam"},
    {"Card":"Golden Knight","Bans":49,"Archetype":"Bridge Spam"},
    {"Card":"X-Bow",        "Bans":44,"Archetype":"Siege"},
    {"Card":"Monk",         "Bans":41,"Archetype":"Graveyard"},
]


# ─────────────────────────────────────────────────────────────
# COUNTER DECK GENERATOR
# ─────────────────────────────────────────────────────────────

# Cards that specifically counter common win conditions
_HARD_COUNTERS: dict[str, list[str]] = {
    "Golem":           ["Inferno Tower","Inferno Dragon","Electro Wizard","Mega Knight"],
    "Lava Hound":      ["Inferno Tower","Inferno Dragon","Electro Wizard","Arrows"],
    "Balloon":         ["Inferno Dragon","Minion Horde","Mega Minion","Electro Wizard"],
    "Hog Rider":       ["Cannon","Tesla","Tombstone","Inferno Tower"],
    "Ram Rider":       ["Cannon","Tesla","Tombstone","Inferno Tower"],
    "X-Bow":           ["Giant","Golem","Ram Rider","Balloon"],
    "Mortar":          ["Giant","Golem","Balloon","Ram Rider"],
    "Evo Mortar":      ["Giant","Golem","Balloon","Ram Rider"],
    "Goblin Barrel":   ["Log","Arrows","Tornado","Zap"],
    "Evo Goblin Barrel":["Log","Arrows","Tornado","Zap"],
    "Graveyard":       ["Poison","Tornado","Arrows","Zap"],
    "Miner":           ["Tesla","Cannon","Goblin Cage","Tombstone"],
    "Battle Ram":      ["Cannon","Tesla","Tombstone","Dark Prince"],
    "Bandit":          ["Ice Spirit","Zap","Cannon","Tesla"],
    "Princess":        ["Log","Arrows","Zap","Fireball"],
}

def _template_counter_score(template: list[str], opp_cards: list[str], opp_arch: str) -> float:
    """Score a deck template by how well it counters a specific opponent deck."""
    t_set   = set(template)
    opp_set = set(opp_cards)
    score   = 0.0

    # Points for having hard counters to opponent win conditions
    for wc in ARCH_WIN_CONDITIONS.get(opp_arch, []):
        if wc in opp_set:
            for counter in _HARD_COUNTERS.get(wc, []):
                if counter in t_set:
                    score += 4.0

    # Points for synergy disruption (if we have a card that breaks an opp synergy)
    for a, b, strength in SYNERGY_PAIRS:
        if a in opp_set and b in opp_set:          # active synergy in opp deck
            # Either card in our deck means we can pressure/disrupt
            if a in t_set or b in t_set:
                score += strength * 3

    # Penalise if we share the same weakness as opponent (mirror bad matchup)
    opp_counters = {c["archetype"] for c in STRUCTURAL_COUNTERS.get(opp_arch, [])}
    for my_arch, templates in DECK_TEMPLATES.items():
        if template in templates:
            my_counters = {c["archetype"] for c in STRUCTURAL_COUNTERS.get(my_arch, [])}
            if opp_arch in my_counters:
                score -= 5.0   # our arch is structurally weak to opponent's

    return score


def _best_template_for_arch(
    arch: str,
    opp_names: list[str],
    opp_arch: str,
    excluded: set[str],
) -> list[str]:
    """Pick best template for arch, preferring templates free of excluded cards."""
    templates = DECK_TEMPLATES[arch]
    clean = [t for t in templates if not excluded.intersection(t)]
    pool  = clean if clean else sorted(templates, key=lambda t: len(excluded.intersection(t)))
    return max(pool[:4], key=lambda tpl: _template_counter_score(tpl, opp_names, opp_arch))


def generate_dual_counter_decks(
    opponent_card_names: list[str],
    excluded_cards: set[str] | None = None,
) -> dict:
    """
    Given an opponent's 8-card deck and an optional excluded-card set,
    return two DISTINCT counter deck options (A = primary, B = alternative).

    Returns:
        opponent_arch  str  — classified archetype
        key_targets    list — win conditions to disrupt
        deck_a         dict — {counter_arch, counter_deck, win_probability, reasoning}
        deck_b         dict — {counter_arch, counter_deck, win_probability, reasoning}
    """
    excluded = excluded_cards or set()
    opp_arch = classify_deck(opponent_card_names)

    # Score all candidate counter archetypes
    arch_scores: dict[str, float] = {}
    for arch in ARCHETYPES:
        arch_scores[arch] = float(MATCHUP_MATRIX[arch][opp_arch])
    for ct in STRUCTURAL_COUNTERS.get(opp_arch, []):
        arch_scores[ct["archetype"]] = arch_scores.get(ct["archetype"], 50.0) + 9.0

    # Remove opponent's own archetype when alternatives exist
    if len(arch_scores) > 2:
        arch_scores.pop(opp_arch, None)

    sorted_archs = sorted(arch_scores, key=lambda k: arch_scores[k], reverse=True)
    arch_a = sorted_archs[0] if len(sorted_archs) > 0 else "Control"
    arch_b = sorted_archs[1] if len(sorted_archs) > 1 else "Bait"

    def _build(arch: str) -> dict:
        template   = _best_template_for_arch(arch, opponent_card_names, opp_arch, excluded)
        base_wr    = MATCHUP_MATRIX[arch][opp_arch]
        struct_bon = 4.0 if any(
            ct["archetype"] == arch for ct in STRUCTURAL_COUNTERS.get(opp_arch, [])
        ) else 0.0
        win_prob = round(min(max(base_wr + struct_bon * 0.6, 45.0), 72.0), 1)
        reason   = next(
            (ct["reason"] for ct in STRUCTURAL_COUNTERS.get(opp_arch, []) if ct["archetype"] == arch),
            f"{arch} applies consistent pressure that outpaces {opp_arch} strategies.",
        )
        excluded_in_deck = [c for c in template if c in excluded]
        return {
            "counter_arch":      arch,
            "counter_deck":      list(template),
            "win_probability":   win_prob,
            "reasoning":         reason,
            "excluded_in_deck":  excluded_in_deck,   # cards that couldn't be removed
        }

    opp_set    = set(opponent_card_names)
    key_wcs    = [c for c in ARCH_WIN_CONDITIONS.get(opp_arch, []) if c in opp_set]
    key_targets = key_wcs[:3] if key_wcs else list(opponent_card_names)[:2]

    return {
        "opponent_arch":  opp_arch,
        "key_targets":    key_targets,
        "deck_a":         _build(arch_a),
        "deck_b":         _build(arch_b),
    }


def generate_counter_deck(opponent_card_names: list[str]) -> dict:
    """
    Given an opponent's 8-card deck, generate the best counter deck.

    Returns:
        opponent_arch   str   — classified archetype of the opponent deck
        counter_arch    str   — recommended archetype to play
        counter_deck    list  — 8 recommended card names
        win_probability float — estimated win % (45–72)
        reasoning       str   — short strategic explanation
        key_targets     list  — 2–3 specific cards to focus on disrupting
    """
    opp_arch = classify_deck(opponent_card_names)

    # Score every candidate counter archetype
    arch_scores: dict[str, float] = {}
    for arch in ARCHETYPES:
        base = float(MATCHUP_MATRIX[arch][opp_arch])
        arch_scores[arch] = base

    # Boost archetypes listed as structural counters
    for ct in STRUCTURAL_COUNTERS.get(opp_arch, []):
        arch_scores[ct["archetype"]] = arch_scores.get(ct["archetype"], 50.0) + 9.0

    # Remove exact same archetype as opponent (avoid mirror if possible)
    if len(arch_scores) > 1:
        arch_scores.pop(opp_arch, None)

    best_arch = max(arch_scores, key=lambda k: arch_scores[k])
    base_wr   = MATCHUP_MATRIX[best_arch][opp_arch]

    # Pick the template from the best arch that scores highest vs this specific deck
    templates    = DECK_TEMPLATES[best_arch]
    best_template = max(
        templates,
        key=lambda tpl: _template_counter_score(tpl, opponent_card_names, opp_arch)
    )

    # Win probability: base matchup + small structural bonus, capped realistically
    struct_bonus = 4.0 if any(
        ct["archetype"] == best_arch for ct in STRUCTURAL_COUNTERS.get(opp_arch, [])
    ) else 0.0
    win_prob = round(min(max(base_wr + struct_bonus * 0.6, 45.0), 72.0), 1)

    # Reasoning
    counter_reasons = STRUCTURAL_COUNTERS.get(opp_arch, [])
    reason = next(
        (ct["reason"] for ct in counter_reasons if ct["archetype"] == best_arch),
        f"{best_arch} applies consistent pressure that outpaces {opp_arch} strategies.",
    )

    # Key targets: opponent win conditions that must be answered
    opp_set   = set(opponent_card_names)
    key_wcs   = [c for c in ARCH_WIN_CONDITIONS.get(opp_arch, []) if c in opp_set]
    key_targets = key_wcs[:3] if key_wcs else opponent_card_names[:2]

    return {
        "opponent_arch":   opp_arch,
        "counter_arch":    best_arch,
        "counter_deck":    list(best_template),
        "win_probability": win_prob,
        "reasoning":       reason,
        "key_targets":     key_targets,
    }
