"""
CRL Scout — Live Data Fetcher
Uses proxy.royaleapi.dev (CORS relay for the official CR API).
All calls happen server-side on Replit.  Whitelist both IPs:
  • 45.79.218.79   (primary outbound)
  • 35.202.88.11   (secondary / rotation)
"""

import os
import time
import requests
from typing import Optional

_BASE    = "https://proxy.royaleapi.dev/v1"
_TIMEOUT = 10
_CACHE: dict[str, tuple[float, object]] = {}
_TTL     = 300   # 5-minute cache


def _key() -> Optional[str]:
    return os.environ.get("CR_API_KEY")

def has_key() -> bool:
    return bool(_key())

def _get(path: str) -> Optional[dict | list]:
    key = _key()
    if not key:
        return None
    if (hit := _CACHE.get(path)) and time.time() - hit[0] < _TTL:
        return hit[1]
    try:
        r = requests.get(
            f"{_BASE}{path}",
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            timeout=_TIMEOUT,
        )
        if r.status_code == 200:
            data = r.json()
            _CACHE[path] = (time.time(), data)
            return data
        if r.status_code == 404:
            return {"_error": "not_found"}
        if r.status_code == 403:
            return {"_error": "forbidden", "_detail": r.text[:200]}
        return None
    except Exception as e:
        print(f"[fetcher] {path}: {e}")
        return None

def _encode(tag: str) -> str:
    t = tag.strip().upper()
    if not t.startswith("#"):
        t = "#" + t
    return requests.utils.quote(t)


# ── Path of Legends tier ───────────────────────────────────────────────────────

def fetch_all_cards() -> list[dict]:
    """Fetch every Clash Royale card with icon URL (cached 24h)."""
    data = _get("/cards?limit=500")
    if not isinstance(data, dict):
        return []
    result = []
    for c in data.get("items", []):
        name = c.get("name", "")
        img  = (c.get("iconUrls") or {}).get("medium", "")
        if name and img:
            result.append({
                "name":   name,
                "img":    img,
                "elixir": c.get("elixirCost", 0),
                "rarity": c.get("rarity", "Common"),
            })
    return sorted(result, key=lambda x: x["name"])


def pol_league(trophies: int) -> tuple[str, str]:
    """Return (label, colour) for a trophy count."""
    if trophies >= 9000:  return "👑 Ultimate Champion", "#FFD700"
    if trophies >= 8000:  return "💎 Grand Champion",    "#b9f2ff"
    if trophies >= 7000:  return "🏆 Champion",           "#c0a0ff"
    if trophies >= 6000:  return "⚔️ Master",             "#80c8ff"
    if trophies >= 5000:  return "🛡️ Challenger",         "#78d9a0"
    return "🏟️ Arena", "#888"


# ── Public API ─────────────────────────────────────────────────────────────────

def fetch_player(tag: str) -> Optional[dict]:
    data = _get(f"/players/{_encode(tag)}")
    if not isinstance(data, dict) or "_error" in data:
        return None

    clan   = data.get("clan") or {}
    arena  = data.get("arena") or {}
    league = data.get("leagueStatistics") or {}
    cur    = league.get("currentSeason")  or {}
    prev   = league.get("previousSeason") or {}
    best   = league.get("bestSeason")     or {}

    return {
        "tag":              data.get("tag", ""),
        "name":             data.get("name", "Unknown"),
        "expLevel":         data.get("expLevel", 1),
        "trophies":         data.get("trophies", 0),
        "bestTrophies":     data.get("bestTrophies", 0),
        "wins":             data.get("wins", 0),
        "losses":           data.get("losses", 0),
        "battleCount":      data.get("battleCount", 0),
        "threeCrownWins":   data.get("threeCrownWins", 0),
        "donations":        data.get("donations", 0),
        "clan_name":        clan.get("name", ""),
        "clan_tag":         clan.get("tag", ""),
        "arena_name":       arena.get("name", ""),
        "season_trophies":  cur.get("trophies", 0),
        "season_best":      cur.get("bestTrophies", 0),
        "prev_season_id":   prev.get("id", ""),
        "prev_trophies":    prev.get("trophies", 0),
        "alltime_best_id":  best.get("id", ""),
        "alltime_best":     best.get("trophies", 0),
    }


def _parse_cards(player_data: dict) -> list[dict]:
    out = []
    for c in player_data.get("cards", [])[:8]:   # CR decks are always 8 cards
        has_evo = "evolutionLevel" in c
        urls    = c.get("iconUrls", {})
        img     = urls.get("evolutionMedium", "") if has_evo else urls.get("medium", "")
        if not img:
            img = urls.get("medium", "")
        out.append({
            "name":   c.get("name", "?"),
            "level":  c.get("level", 1),
            "elixir": c.get("elixirCost", 0),
            "rarity": c.get("rarity", "common"),
            "img":    img,
            "is_evo": has_evo,
        })
    return out


def _clean_mode(battle: dict) -> str:
    btype = battle.get("type", "")
    gname = (battle.get("gameMode") or {}).get("name", "")
    mapping = {
        "riverRacePvP":   "War Day",
        "riverRaceBoat":  "War Boat",
        "pvp":            "Ladder",
        "challenge":      "Challenge",
        "tournament":     "Tournament",
        "friendly":       "Friendly",
        "grandChallenge": "Grand Challenge",
        "classicChallenge": "Classic Challenge",
    }
    label = mapping.get(btype, btype)
    if gname and "_" in gname:
        gname = gname.replace("_", " ").title()
        label = gname
    return label or "Battle"


def _fmt_time(battle_time: str) -> str:
    """'20260516T191357.000Z' → readable string."""
    try:
        from datetime import datetime, timezone
        dt = datetime.strptime(battle_time[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        delta = now - dt
        secs = int(delta.total_seconds())
        if secs < 3600:   return f"{secs // 60}m ago"
        if secs < 86400:  return f"{secs // 3600}h ago"
        return f"{secs // 86400}d ago"
    except Exception:
        return battle_time[:10]


def fetch_battlelog(tag: str) -> Optional[list[dict]]:
    raw = _get(f"/players/{_encode(tag)}/battlelog")
    if not isinstance(raw, list):
        return None

    battles = []
    for b in raw:
        try:
            team     = (b.get("team")     or [{}])[0]
            opponent = (b.get("opponent") or [{}])[0]
            tc = int(team.get("crowns", 0))
            oc = int(opponent.get("crowns", 0))
            t_cards = _parse_cards(team)
            o_cards = _parse_cards(opponent)
            if not t_cards:
                continue
            battles.append({
                "battle_time":    b.get("battleTime", ""),
                "time_label":     _fmt_time(b.get("battleTime", "")),
                "mode":           _clean_mode(b),
                "raw_type":       b.get("type", ""),
                "won":            tc > oc,
                "team_crowns":    tc,
                "opp_crowns":     oc,
                "team_tag":       team.get("tag", ""),
                "team_name":      team.get("name", ""),
                "team_clan":      (team.get("clan") or {}).get("name", ""),
                "team_trophies":  team.get("startingTrophies", 0),
                "team_cards":     t_cards,
                "opp_tag":        opponent.get("tag", ""),
                "opp_name":       opponent.get("name", ""),
                "opp_clan":       (opponent.get("clan") or {}).get("name", ""),
                "opp_trophies":   opponent.get("startingTrophies", 0),
                "opp_cards":      o_cards,
                # engine-compat flat lists
                "player_deck":    [c["name"] for c in t_cards],
                "opponent_deck":  [c["name"] for c in o_cards],
                "player_crowns":  tc,
                "opponent_crowns": oc,
            })
        except Exception:
            continue
    return battles or None


def error_hint(tag: str) -> str:
    key = _key()
    if not key:
        return (
            "No API key found. Add **CR_API_KEY** to Replit Secrets.\n\n"
            "Go to [developer.clashroyale.com](https://developer.clashroyale.com), "
            "create a key with IPs **45.79.218.79** and **35.202.88.11**."
        )
    return (
        f"Could not load **#{tag.upper().strip('#')}** — "
        "check the tag is correct or the player profile is set to public."
    )
