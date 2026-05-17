import streamlit as st
from collections import defaultdict
import fetcher
import engine
from translations import t, LANGUAGES

st.set_page_config(
    page_title="CRL Scout",
    page_icon="⚔️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Global CSS ──────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&display=swap');
html,body,[class*="css"]{font-family:'Inter',sans-serif}
#MainMenu,footer,header{visibility:hidden}
.block-container{padding:0 1rem 2rem 1rem;max-width:100%!important}
section[data-testid="stSidebar"]{display:none}

:root{
  --bg:#0a0b10;--card:#13141f;--card2:#1a1c2e;--border:#252840;
  --gold:#f0a820;--gold2:#ffd060;--win:#2ecc71;--loss:#e74c3c;
  --text:#e0e0f0;--muted:#6b6d88;--elixir:#c060f0;--cyan:#00d4ff;
  --blue:#1a6aff;--blue2:#0d4aaa;
}
body{background:var(--bg)!important;color:var(--text)}

/* ── Header ── */
.crl-topbar{background:linear-gradient(135deg,#0f1020 0%,#1a1c30 100%);
  border-bottom:2px solid var(--gold);padding:.65rem 1.2rem;margin-bottom:1rem}
.crl-logo{font-size:1.35rem;font-weight:900;color:var(--gold);margin:0}
.crl-logo span{color:#fff}
.crl-sub{font-size:.7rem;color:var(--muted);margin:2px 0 0 0}
.status-pill{font-size:.7rem;font-weight:700;letter-spacing:1px;padding:3px 11px;
  border-radius:20px;text-transform:uppercase;white-space:nowrap}
.pill-live{background:#0a2e1a;color:var(--win);border:1px solid var(--win)}
.pill-sim{background:#1a2030;color:#60a0f0;border:1px solid #60a0f0}

/* ── Language dropdown ── */
div[data-testid="stSelectbox"]>div>div{
  background:#1a1c2e!important;border:1px solid #252840!important;
  border-radius:8px!important;color:var(--gold)!important;
  font-size:.8rem!important;font-weight:700!important;
  min-height:34px!important;padding:0 4px!important}
div[data-testid="stSelectbox"] label{display:none!important}

/* ── Stat boxes ── */
.stat-box{background:var(--card2);border:1px solid var(--border);
  border-radius:10px;padding:.9rem 1rem;text-align:center}
.stat-val{font-size:1.55rem;font-weight:800;line-height:1}
.stat-lbl{font-size:.68rem;text-transform:uppercase;letter-spacing:1.2px;
  color:var(--muted);margin-top:4px}

/* ── Profile ── */
.profile-card{background:linear-gradient(135deg,#13141f 0%,#1e2040 100%);
  border:1px solid var(--border);border-radius:16px;padding:1.5rem 2rem;
  margin-bottom:1rem;position:relative;overflow:hidden}
.profile-card::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;
  background:linear-gradient(90deg,var(--gold),var(--gold2),var(--gold))}
.player-name{font-size:2rem;font-weight:900;color:#fff;margin:0;line-height:1.1}
.player-tag{color:var(--muted);font-size:.85rem;margin-top:4px}
.clan-badge{display:inline-block;background:#252840;border:1px solid var(--border);
  border-radius:6px;padding:3px 10px;font-size:.8rem;color:var(--gold);margin-top:6px}
.trophy-big{font-size:2.8rem;font-weight:900;color:var(--gold);line-height:1}
.trophy-sub{font-size:.72rem;color:var(--muted);text-transform:uppercase;letter-spacing:1px}
.league-badge{display:inline-block;border-radius:8px;padding:6px 16px;
  font-size:.9rem;font-weight:700;margin-top:8px}
.arena-label{color:var(--muted);font-size:.8rem;margin-top:6px}
.xp-badge{display:inline-block;background:#2a1e40;border:1px solid #5030a0;
  border-radius:6px;padding:2px 10px;font-size:.78rem;color:#c080ff}

/* ── Battle row ── */
.battle-wrap{background:var(--card);border:1px solid var(--border);
  border-radius:12px;margin-bottom:.7rem;overflow:hidden}
.battle-header{display:flex;align-items:center;justify-content:space-between;
  padding:.5rem 1rem;font-size:.75rem;font-weight:700;
  text-transform:uppercase;letter-spacing:.8px}
.battle-header-win{background:#0d2e1a;border-bottom:1px solid #1a4a28;color:var(--win)}
.battle-header-loss{background:#2e0d0d;border-bottom:1px solid #4a1a1a;color:var(--loss)}
.battle-body{padding:.7rem 1rem .9rem 1rem}
.battle-vs{display:grid;grid-template-columns:1fr auto 1fr;gap:.5rem;align-items:start}
.player-side{min-width:0}
.p-name{font-weight:700;font-size:.9rem;white-space:nowrap;
  overflow:hidden;text-overflow:ellipsis}
.p-info{font-size:.72rem;color:var(--muted);margin-top:1px}
.score-box{text-align:center;padding:4px 10px;background:#0e0f1a;
  border-radius:8px;border:1px solid var(--border);min-width:52px}
.score-val{font-size:1.1rem;font-weight:900}
.score-lbl{font-size:.62rem;color:var(--muted);text-transform:uppercase}

/* ── Card grids ── */
.deck-grid{display:flex;flex-wrap:wrap;gap:4px;margin-top:6px}
.card-slot{background:#0e0f1a;border:1px solid #252840;border-radius:6px;
  overflow:hidden;width:46px;position:relative;flex-shrink:0}
.card-slot img{width:46px;height:46px;object-fit:cover;display:block}
.card-elixir{position:absolute;bottom:0;right:0;background:var(--elixir);color:#fff;
  font-size:.6rem;font-weight:800;padding:1px 4px;border-radius:3px 0 0 0}
.card-evo-dot{position:absolute;top:2px;left:2px;background:var(--cyan);
  border-radius:50%;width:6px;height:6px}
.card-name-only{background:#181828;border:1px solid #252840;border-radius:6px;
  padding:4px 5px;font-size:.6rem;text-align:center;width:52px;flex-shrink:0;
  color:var(--text);line-height:1.2;display:flex;align-items:center;
  justify-content:center;min-height:46px;word-break:break-word}
.counter-card-slot{background:linear-gradient(135deg,#0e1a2e,#152038);
  border:1px solid #304878;border-radius:6px;width:52px;min-height:52px;
  flex-shrink:0;padding:4px 3px;font-size:.58rem;text-align:center;
  color:var(--cyan);line-height:1.2;display:flex;align-items:center;
  justify-content:center;word-break:break-word}
.counter-card-slot img{width:52px;height:52px;object-fit:cover;display:block;border-radius:4px}

/* ── Counter deck panel ── */
.counter-panel{background:linear-gradient(135deg,#0b1220 0%,#101a30 100%);
  border:1px solid #2060a0;border-radius:12px;padding:1rem 1.2rem;
  position:relative;overflow:hidden}
.counter-panel::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;
  background:linear-gradient(90deg,#0080ff,var(--cyan),#0080ff)}
.counter-panel-b{background:linear-gradient(135deg,#120b20 0%,#201030 100%);
  border:1px solid #7040a0}
.counter-panel-b::before{background:linear-gradient(90deg,#8040ff,#c060ff,#8040ff)}
.counter-arch-chip{background:#0a2040;border:1px solid #2060a0;border-radius:6px;
  padding:3px 10px;font-size:.68rem;font-weight:700;letter-spacing:1px;
  text-transform:uppercase;color:var(--cyan);display:inline-block}
.counter-arch-chip-b{background:#200a40;border-color:#7040a0;color:#c080ff}
.win-prob-pct{font-size:1.8rem;font-weight:900;line-height:1}
.win-prob-bar{height:4px;border-radius:2px;margin-top:4px;background:#1a2030;overflow:hidden}
.win-prob-fill{height:100%;border-radius:2px}
.counter-strategy{font-size:.76rem;color:#a0b8d0;line-height:1.5;background:#0d1828;
  border-radius:8px;padding:.5rem .8rem;border-left:3px solid #2060a0;margin-top:.6rem}
.counter-strategy-b{border-left-color:#7040a0}
.target-chips{display:flex;gap:5px;flex-wrap:wrap;margin-top:.4rem}
.target-chip{background:#2e0a0a;border:1px solid #7a1a1a;border-radius:20px;
  padding:2px 9px;font-size:.65rem;font-weight:700;color:#ff6060}

/* ── AI Room layout ── */
.deck-analysis-card{background:var(--card);border:1px solid var(--border);
  border-radius:14px;padding:1rem 1.2rem;margin-bottom:1.4rem;overflow:hidden}
.deck-analysis-header{display:flex;align-items:center;gap:.8rem;margin-bottom:.7rem}
.deck-num-badge{background:var(--gold);color:#000;font-size:.78rem;font-weight:900;
  padding:3px 10px;border-radius:20px;white-space:nowrap}
.deck-wr-chip{font-size:.72rem;color:var(--muted)}

/* ── Excluded card bank ── */
.card-bank-wrap{background:#0d0e18;border:1px solid #1e2038;border-radius:12px;
  padding:.8rem 1rem;margin-bottom:1rem;max-height:180px;overflow-y:auto}
.excluded-chip{display:inline-flex;align-items:center;gap:4px;
  background:#2e0a0a;border:1px solid #7a1a1a;border-radius:20px;
  padding:3px 10px;font-size:.7rem;font-weight:700;color:#ff8080;margin:2px}
.filter-strip{background:#0d1a2e;border:1px solid #1a3060;border-radius:8px;
  padding:6px 14px;font-size:.72rem;color:#6090c0;margin-bottom:1rem}

/* ── Section label ── */
.sec-label{font-size:.7rem;text-transform:uppercase;letter-spacing:1.5px;
  color:var(--muted);margin:1.2rem 0 .5rem 0;border-bottom:1px solid var(--border);padding-bottom:6px}
.sec-label-ai{font-size:.68rem;text-transform:uppercase;letter-spacing:1.5px;
  color:#4060a0;margin:.8rem 0 .4rem 0;border-bottom:1px solid #1e2840;padding-bottom:4px}

/* ── Signature deck ── */
.sig-deck{background:var(--card);border:1px solid var(--border);
  border-radius:12px;padding:1rem 1.2rem;margin-bottom:.8rem}
.sig-rank{font-size:.72rem;color:var(--muted);text-transform:uppercase;letter-spacing:1px;margin-bottom:4px}
.sig-stats{display:flex;gap:1.5rem;margin-top:.6rem;flex-wrap:wrap}
.sig-stat-val{font-size:1.1rem;font-weight:800}
.sig-stat-lbl{font-size:.68rem;color:var(--muted);text-transform:uppercase;letter-spacing:.8px}
.wr-high{color:var(--win)}.wr-mid{color:var(--gold)}.wr-low{color:var(--loss)}

/* ── Tabs ── */
button[data-baseweb="tab"]{font-weight:700!important;font-size:.82rem!important}
button[data-baseweb="tab"][aria-selected="true"]{
  color:var(--gold)!important;border-bottom-color:var(--gold)!important}

/* ── Mobile ── */
@media(max-width:640px){
  .player-name{font-size:1.4rem}.trophy-big{font-size:2rem}
  .battle-vs{grid-template-columns:1fr auto 1fr;gap:.2rem}
  .p-name{font-size:.76rem}.profile-card{padding:1rem}
  .win-prob-pct{font-size:1.4rem}
  .card-slot,.counter-card-slot{width:38px;min-height:38px}
  .card-slot img,.counter-card-slot img{width:38px;height:38px}
  .counter-panel{padding:.8rem .8rem}
}
</style>
""", unsafe_allow_html=True)


# ── Helpers ────────────────────────────────────────────────────────────────────

def deck_html(cards: list[dict]) -> str:
    slots = ""
    for c in cards[:8]:
        evo = '<div class="card-evo-dot"></div>' if c.get("is_evo") else ""
        eli = f'<div class="card-elixir">{c["elixir"]}</div>' if c.get("elixir") else ""
        if c.get("img"):
            slots += (
                f'<div class="card-slot" title="{c["name"]}">'
                f'{evo}<img src="{c["img"]}" alt="{c["name"]}" loading="lazy">{eli}</div>'
            )
        else:
            slots += f'<div class="card-name-only">{c["name"]}</div>'
    return f'<div class="deck-grid">{slots}</div>'


def counter_deck_html(names: list[str], img_cache: dict[str, str], excluded: set[str]) -> str:
    slots = ""
    for name in names[:8]:
        img = img_cache.get(name, "")
        is_exc = name in excluded
        border = "border:2px solid #e74c3c!important" if is_exc else ""
        title  = f"{name} ⚠ EXCLUDED" if is_exc else name
        if img:
            slots += (
                f'<div class="counter-card-slot" title="{title}" style="{border}">'
                f'<img src="{img}" alt="{name}" loading="lazy"></div>'
            )
        else:
            color = "#ff6060" if is_exc else "var(--cyan)"
            slots += (
                f'<div class="counter-card-slot" title="{title}" '
                f'style="color:{color};{border}">{name}</div>'
            )
    return f'<div class="deck-grid">{slots}</div>'


def card_bank_html(all_cards: list[dict], excluded: set[str]) -> str:
    """Full card bank grid — excluded cards dimmed with ✕ overlay."""
    slots = ""
    for c in all_cards:
        is_exc  = c["name"] in excluded
        opacity = "0.22" if is_exc else "1"
        border  = "border:2px solid #e74c3c;" if is_exc else ""
        overlay = (
            '<div style="position:absolute;inset:0;background:rgba(200,30,30,.55);'
            'display:flex;align-items:center;justify-content:center;'
            'font-size:.9rem;color:#fff;font-weight:900">✕</div>'
        ) if is_exc else ""
        slots += (
            f'<div title="{c["name"]}" '
            f'style="position:relative;width:44px;flex-shrink:0;opacity:{opacity};{border}'
            f'border-radius:5px;overflow:hidden">'
            f'<img src="{c["img"]}" width="44" height="44" '
            f'style="display:block;object-fit:cover">'
            f'{overlay}</div>'
        )
    return (
        '<div style="display:flex;flex-wrap:wrap;gap:3px;'
        f'max-height:170px;overflow-y:auto">{slots}</div>'
    )


def stat_box(value: str, label: str, color: str = "#e0e0f0") -> str:
    return (
        f'<div class="stat-box">'
        f'<div class="stat-val" style="color:{color}">{value}</div>'
        f'<div class="stat-lbl">{label}</div></div>'
    )


def wr_cls(wr: float) -> str:
    return "wr-high" if wr >= 55 else ("wr-mid" if wr >= 45 else "wr-low")


def prob_color(p: float) -> str:
    return "#2ecc71" if p >= 57 else ("#f0a820" if p >= 50 else "#e74c3c")


def bar_width(p: float) -> int:
    return max(0, min(100, int((p - 40) / 40 * 100)))


# ── Constants ──────────────────────────────────────────────────────────────────

CRL_TYPES = {"riverRacePvP", "tournament", "grandChallenge", "classicChallenge"}


# ── Session state init ─────────────────────────────────────────────────────────
if "lang"           not in st.session_state: st.session_state["lang"]           = "EN"
if "excluded_cards" not in st.session_state: st.session_state["excluded_cards"] = []


# ── Header ─────────────────────────────────────────────────────────────────────
live     = fetcher.has_key()
pill_cls = "pill-live" if live else "pill-sim"

hdr_l, hdr_r = st.columns([7, 1], gap="small")
with hdr_l:
    pill_txt = t("pill_live" if live else "pill_sim", st.session_state["lang"])
    st.markdown(
        f'<div class="crl-topbar">'
        f'<p class="crl-logo">⚔️ CRL <span>SCOUT</span> '
        f'<span class="status-pill {pill_cls}" '
        f'style="font-size:.65rem;padding:3px 9px;vertical-align:middle">{pill_txt}</span></p>'
        f'<p class="crl-sub">{t("app_subtitle", st.session_state["lang"])}</p></div>',
        unsafe_allow_html=True,
    )

with hdr_r:
    opts   = list(LANGUAGES.keys())
    labels = list(LANGUAGES.values())
    chosen = st.selectbox(
        "Language", options=labels,
        index=opts.index(st.session_state["lang"]),
        label_visibility="collapsed", key="lang_sel",
    )
    new_lang = opts[labels.index(chosen)]
    if new_lang != st.session_state["lang"]:
        st.session_state["lang"] = new_lang
        st.rerun()

lang = st.session_state["lang"]


# ── Search bar ─────────────────────────────────────────────────────────────────
tag_input = st.text_input(
    "Player Tag", placeholder=t("search_placeholder", lang),
    label_visibility="collapsed", key="scout_tag",
)

if not tag_input:
    st.markdown(f"""
<div style="text-align:center;padding:3rem 1rem">
  <div style="font-size:3rem">⚔️</div>
  <div style="font-size:1rem;font-weight:700;margin:.5rem 0;color:#555">CRL SCOUT</div>
  <div style="font-size:.85rem;color:#3a3a4a">{t("empty_state", lang)}</div>
</div>""", unsafe_allow_html=True)
    st.stop()

if len(tag_input.strip().lstrip("#")) < 3:
    st.warning(t("tag_too_short", lang))
    st.stop()


# ── Fetch ──────────────────────────────────────────────────────────────────────
with st.spinner(t("loading", lang)):
    player  = fetcher.fetch_player(tag_input)   if live else None
    battles = fetcher.fetch_battlelog(tag_input) if live else None

if live and player is None:
    st.error(fetcher.error_hint(tag_input))
    st.stop()

if not live:
    st.info(t("sim_mode_info", lang))

# Build image cache from battles (card name → img URL)
card_img_cache: dict[str, str] = {}
if battles:
    for _b in battles:
        for _c in _b.get("team_cards", []) + _b.get("opp_cards", []):
            if _c.get("name") and _c.get("img") and _c["name"] not in card_img_cache:
                card_img_cache[_c["name"]] = _c["img"]

# Fetch all cards for the bank (once per session)
if "all_cards" not in st.session_state:
    if live:
        cards_raw = fetcher.fetch_all_cards()
        st.session_state["all_cards"] = cards_raw
    else:
        st.session_state["all_cards"] = []

# Supplement cache with all-card images
for _c in st.session_state["all_cards"]:
    if _c.get("name") and _c.get("img") and _c["name"] not in card_img_cache:
        card_img_cache[_c["name"]] = _c["img"]

# All card names for exclusion multiselect
_template_card_names = sorted(
    {c for templates in engine.DECK_TEMPLATES.values() for t_ in templates for c in t_}
)
_api_card_names = [c["name"] for c in st.session_state["all_cards"]]
_battle_names   = list(card_img_cache.keys())
all_known_names = sorted(set(_template_card_names + _api_card_names + _battle_names))

# Current excluded set
excluded_cards: set[str] = set(st.session_state.get("excluded_cards", []))


# ── Tabs ───────────────────────────────────────────────────────────────────────
tab_overview, tab_history, tab_ai, tab_sigs = st.tabs([
    t("tab_overview",     lang),
    t("tab_crl_history",  lang),
    t("tab_ai_room",      lang),
    t("tab_sig_decks",    lang),
])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — PROFILE & LAST 50 BATTLES
# ══════════════════════════════════════════════════════════════════════════════

with tab_overview:

    # ── Profile card ──────────────────────────────────────────────────────────
    if player:
        p         = player
        wins      = p["wins"]
        losses    = p["losses"]
        bat_ct    = p["battleCount"]
        wr        = round(wins / bat_ct * 100, 1) if bat_ct else 0
        clan_html = (
            f'<span class="clan-badge">🏰 {p["clan_name"]}</span>' if p.get("clan_name")
            else f'<span class="clan-badge" style="color:#444">{t("no_clan", lang)}</span>'
        )
        pol_cur, pol_color = fetcher.pol_league(p["season_trophies"])

        st.markdown(f"""
<div class="profile-card">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:1rem">
    <div>
      <p class="player-name">{p["name"]}</p>
      <p class="player-tag">#{p["tag"].lstrip("#")}</p>
      {clan_html}
      <div style="margin-top:6px"><span class="xp-badge">Lv {p["expLevel"]}</span></div>
      {'<div class="arena-label">🏟️ ' + p["arena_name"] + '</div>' if p.get("arena_name") else ''}
    </div>
    <div style="text-align:right">
      <div class="trophy-sub">{t("current_trophies", lang)}</div>
      <div class="trophy-big">🏆 {p["trophies"]:,}</div>
      <span class="league-badge"
            style="background:#1a1030;border:1px solid {pol_color};color:{pol_color}">
        {pol_cur}
      </span>
    </div>
  </div>
</div>""", unsafe_allow_html=True)

        st.markdown(f'<p class="sec-label">{t("sec_combat", lang)}</p>', unsafe_allow_html=True)
        c1, c2, c3, c4, c5 = st.columns(5)
        wr_col = "#2ecc71" if wr >= 52 else ("#f0a820" if wr >= 48 else "#e74c3c")
        c1.markdown(stat_box(f"{wins:,}",               t("wins",         lang), "#2ecc71"), unsafe_allow_html=True)
        c2.markdown(stat_box(f"{losses:,}",             t("losses",       lang), "#e74c3c"), unsafe_allow_html=True)
        c3.markdown(stat_box(f"{wr}%",                  t("win_rate",     lang), wr_col),    unsafe_allow_html=True)
        c4.markdown(stat_box(f"{p['threeCrownWins']:,}", t("three_crown", lang), "#f0a820"), unsafe_allow_html=True)
        c5.markdown(stat_box(f"{bat_ct:,}",             t("total_battles",lang)),            unsafe_allow_html=True)

        st.markdown(f'<p class="sec-label">{t("sec_pol", lang)}</p>', unsafe_allow_html=True)
        p1, p2, p3, p4 = st.columns(4)
        prev_lbl = f"{t('prev_season', lang)} {p['prev_season_id']}" if p.get("prev_season_id") else t("prev_season", lang)
        p1.markdown(stat_box(f"{p['season_trophies']:,}", t("current_season", lang), pol_color), unsafe_allow_html=True)
        p2.markdown(stat_box(f"{p['season_best']:,}",    t("season_best",    lang), "#ffd060"), unsafe_allow_html=True)
        p3.markdown(stat_box(f"{p['bestTrophies']:,}",   t("alltime_best",   lang), "#c0a0ff"), unsafe_allow_html=True)
        p4.markdown(stat_box(f"{p['prev_trophies']:,}",  prev_lbl,              "#888"),         unsafe_allow_html=True)

        if p.get("donations") or p.get("clan_name"):
            st.markdown(f'<p class="sec-label">{t("sec_clan", lang)}</p>', unsafe_allow_html=True)
            d1, d2, d3 = st.columns(3)
            d1.markdown(stat_box(p.get("clan_name", "—"),      t("clan_name", lang), "#f0a820"), unsafe_allow_html=True)
            d2.markdown(stat_box(f"{p.get('donations', 0):,}", t("donations", lang)),            unsafe_allow_html=True)
            d3.markdown(stat_box(p.get("clan_tag", "—"),       t("clan_tag",  lang), "#888"),    unsafe_allow_html=True)
    else:
        st.info(t("no_profile_sim", lang))

    # ── Last 50 battles ───────────────────────────────────────────────────────
    st.markdown(f'<p class="sec-label">{t("battle_log_section", lang)}</p>', unsafe_allow_html=True)

    if not battles:
        st.info(t("no_battles_sim" if not live else "no_battles_live", lang))
    else:
        total_b = len(battles)
        wins_b  = sum(1 for b in battles if b["won"])
        wr_b    = round(wins_b / total_b * 100, 1) if total_b else 0
        wr_col  = "#2ecc71" if wr_b >= 52 else ("#f0a820" if wr_b >= 48 else "#e74c3c")
        s1, s2, s3, s4 = st.columns(4)
        s1.markdown(stat_box(str(total_b),            t("matches_loaded", lang)),             unsafe_allow_html=True)
        s2.markdown(stat_box(str(wins_b),             t("wins",           lang), "#2ecc71"),  unsafe_allow_html=True)
        s3.markdown(stat_box(str(total_b - wins_b),   t("losses",         lang), "#e74c3c"),  unsafe_allow_html=True)
        s4.markdown(stat_box(f"{wr_b}%",              t("win_rate",       lang), wr_col),     unsafe_allow_html=True)

        vic_txt = t("victory", lang)
        def_txt = t("defeat",  lang)
        for b in battles[:50]:
            won       = b["won"]
            hdr_cls   = "battle-header-win" if won else "battle-header-loss"
            score_col = "#2ecc71" if won else "#e74c3c"
            tc, oc    = b.get("team_crowns", 0), b.get("opp_crowns", 0)
            t_clan_s  = f"🏰 {b.get('team_clan', '')} · " if b.get("team_clan") else ""
            o_clan_s  = f"🏰 {b.get('opp_clan', '')} · "  if b.get("opp_clan")  else ""
            st.markdown(
                f'<div class="battle-wrap">'
                f'<div class="battle-header {hdr_cls}">'
                f'<span>{vic_txt if won else def_txt} · {b.get("mode","Battle")}</span>'
                f'<span style="color:#6b6d88;font-weight:400">{b.get("time_label","")}</span></div>'
                f'<div class="battle-body"><div class="battle-vs">'
                f'<div class="player-side"><div class="p-name">{b.get("team_name","?")}</div>'
                f'<div class="p-info">{t_clan_s}🏆 {b.get("team_trophies",0):,}</div>'
                f'{deck_html(b.get("team_cards",[]))}</div>'
                f'<div class="score-box">'
                f'<div class="score-val" style="color:{score_col}">{tc}</div>'
                f'<div class="score-lbl">vs</div>'
                f'<div class="score-val" style="color:#e74c3c">{oc}</div>'
                f'<div class="score-lbl">👑</div></div>'
                f'<div class="player-side" style="text-align:right">'
                f'<div class="p-name" style="text-align:right">{b.get("opp_name","?")}</div>'
                f'<div class="p-info" style="text-align:right">{o_clan_s}🏆 {b.get("opp_trophies",0):,}</div>'
                f'{deck_html(b.get("opp_cards",[]))}</div>'
                f'</div></div></div>',
                unsafe_allow_html=True,
            )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — TOURNAMENT HISTORY
# ══════════════════════════════════════════════════════════════════════════════

with tab_history:
    if not battles:
        st.info(t("no_battles_sim" if not live else "no_battles_live", lang))
    else:
        crl_b = [b for b in battles if b.get("raw_type", "") in CRL_TYPES]
        st.markdown(
            f'<div class="filter-strip">🏆 {t("crl_filter_info", lang)}</div>',
            unsafe_allow_html=True,
        )
        if not crl_b:
            st.markdown(f"""
<div style="text-align:center;padding:2.5rem 1rem;background:var(--card);
  border:1px solid var(--border);border-radius:12px">
  <div style="font-size:2.5rem">🏆</div>
  <div style="margin-top:.8rem;color:#555;font-size:.9rem">{t("no_crl_matches", lang)}</div>
</div>""", unsafe_allow_html=True)
        else:
            crl_wins = sum(1 for b in crl_b if b["won"])
            wr_c     = round(crl_wins / len(crl_b) * 100, 1)
            wr_col   = "#2ecc71" if wr_c >= 52 else ("#f0a820" if wr_c >= 48 else "#e74c3c")
            h1, h2, h3, h4 = st.columns(4)
            h1.markdown(stat_box(str(len(crl_b)),              t("matches_loaded", lang)),             unsafe_allow_html=True)
            h2.markdown(stat_box(str(crl_wins),                t("wins",           lang), "#2ecc71"),  unsafe_allow_html=True)
            h3.markdown(stat_box(str(len(crl_b) - crl_wins),   t("losses",         lang), "#e74c3c"),  unsafe_allow_html=True)
            h4.markdown(stat_box(f"{wr_c}%",                   t("win_rate",       lang), wr_col),     unsafe_allow_html=True)

            st.markdown(f'<p class="sec-label">{t("match_history_label", lang)}</p>', unsafe_allow_html=True)
            vic_txt = t("victory", lang)
            def_txt = t("defeat",  lang)
            for b in crl_b:
                won       = b["won"]
                hdr_cls   = "battle-header-win" if won else "battle-header-loss"
                score_col = "#2ecc71" if won else "#e74c3c"
                tc, oc    = b.get("team_crowns", 0), b.get("opp_crowns", 0)
                t_clan_s  = f"🏰 {b.get('team_clan', '')} · " if b.get("team_clan") else ""
                o_clan_s  = f"🏰 {b.get('opp_clan', '')} · "  if b.get("opp_clan")  else ""
                st.markdown(
                    f'<div class="battle-wrap">'
                    f'<div class="battle-header {hdr_cls}">'
                    f'<span>{vic_txt if won else def_txt} · {b.get("mode","Battle")}</span>'
                    f'<span style="color:#6b6d88;font-weight:400">{b.get("time_label","")}</span></div>'
                    f'<div class="battle-body"><div class="battle-vs">'
                    f'<div class="player-side"><div class="p-name">{b.get("team_name","?")}</div>'
                    f'<div class="p-info">{t_clan_s}🏆 {b.get("team_trophies",0):,}</div>'
                    f'{deck_html(b.get("team_cards",[]))}</div>'
                    f'<div class="score-box">'
                    f'<div class="score-val" style="color:{score_col}">{tc}</div>'
                    f'<div class="score-lbl">vs</div>'
                    f'<div class="score-val" style="color:#e74c3c">{oc}</div>'
                    f'<div class="score-lbl">👑</div></div>'
                    f'<div class="player-side" style="text-align:right">'
                    f'<div class="p-name" style="text-align:right">{b.get("opp_name","?")}</div>'
                    f'<div class="p-info" style="text-align:right">{o_clan_s}🏆 {b.get("opp_trophies",0):,}</div>'
                    f'{deck_html(b.get("opp_cards",[]))}</div>'
                    f'</div></div></div>',
                    unsafe_allow_html=True,
                )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — AI COUNTER ROOM
# ══════════════════════════════════════════════════════════════════════════════

with tab_ai:
    if not battles:
        st.info(t("no_battles_sim" if not live else "no_battles_live", lang))
    else:
        # ── STEP 4: Visual Card Bank + Excluded Cards ─────────────────────────
        st.markdown(
            f'<p class="sec-label">{t("excluded_cards_title", lang)}</p>',
            unsafe_allow_html=True,
        )

        # Render visual card bank (HTML only — excluded shown dimmed)
        all_cards_for_bank = st.session_state.get("all_cards", [])
        if all_cards_for_bank:
            st.markdown(
                f'<div style="font-size:.65rem;color:#3a5080;letter-spacing:1px;'
                f'text-transform:uppercase;margin-bottom:.4rem">'
                f'{t("card_bank_label", lang)}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="card-bank-wrap">'
                f'{card_bank_html(all_cards_for_bank, excluded_cards)}'
                f'</div>',
                unsafe_allow_html=True,
            )

        # Multiselect exclusion (primary interaction)
        col_exc, col_clr = st.columns([8, 1], gap="small")
        with col_exc:
            new_excluded = st.multiselect(
                t("excluded_cards_title", lang),
                options=all_known_names,
                default=list(excluded_cards),
                placeholder=t("excluded_search_ph", lang),
                label_visibility="collapsed",
                key="exc_multiselect",
            )
        with col_clr:
            if st.button(t("clear_excluded_btn", lang), use_container_width=True):
                st.session_state["excluded_cards"] = []
                st.rerun()

        # Sync exclusion state
        if set(new_excluded) != excluded_cards:
            st.session_state["excluded_cards"] = new_excluded
            excluded_cards = set(new_excluded)
            st.rerun()

        # Show excluded chips
        if excluded_cards:
            chips = "".join(f'<span class="excluded-chip">✕ {c}</span>' for c in sorted(excluded_cards))
            st.markdown(f'<div style="margin:.4rem 0">{chips}</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                f'<div style="font-size:.72rem;color:#2a4060;margin:.3rem 0">'
                f'{t("no_excluded_note", lang)}</div>',
                unsafe_allow_html=True,
            )

        st.markdown("<hr style='border-color:#1e2038;margin:1rem 0'>", unsafe_allow_html=True)

        # ── STEPS 1–3: Top 5 tournament decks + dual counter decks ───────────
        st.markdown(
            f'<p class="sec-label">{t("top5_section_label", lang)}</p>',
            unsafe_allow_html=True,
        )

        # Identify source battles (CRL first, fallback to all battles)
        crl_battles_ai = [b for b in battles if b.get("raw_type", "") in CRL_TYPES]
        source_battles = crl_battles_ai if crl_battles_ai else battles
        if not crl_battles_ai:
            st.info(t("no_tourn_for_ai", lang))

        # Build deck frequency map from player's OWN decks
        deck_map_ai: dict[tuple, dict] = {}
        for b in source_battles:
            cards = b.get("team_cards", [])
            if not cards:
                continue
            key = tuple(sorted(c["name"] for c in cards))
            if key not in deck_map_ai:
                deck_map_ai[key] = {
                    "cards":  cards,
                    "names":  [c["name"] for c in cards],
                    "count":  0,
                    "wins":   0,
                }
            deck_map_ai[key]["count"] += 1
            deck_map_ai[key]["wins"]  += int(b["won"])

        top5 = sorted(deck_map_ai.values(), key=lambda x: x["count"], reverse=True)[:5]

        if not top5:
            st.warning("No deck data available.")
        else:
            lbl_a    = t("counter_deck_a_label",  lang)
            lbl_b    = t("counter_deck_b_label",  lang)
            lbl_arch = t("counter_arch_label",    lang)
            lbl_opp  = t("opp_arch_label",        lang)
            lbl_prob = t("win_prob_label",         lang)
            lbl_cdl  = t("counter_deck_label",    lang)
            lbl_tgt  = t("key_targets_label",     lang)
            lbl_str  = t("counter_strategy_label",lang)
            lbl_warn = t("excluded_in_deck_warn", lang)
            lbl_tp   = t("times_played_label",    lang)
            lbl_dp   = t("deck_rank_prefix",      lang)
            lbl_wr   = t("win_rate",              lang)

            for idx, dk in enumerate(top5, 1):
                g    = dk["count"]
                w    = dk["wins"]
                wr   = round(w / g * 100, 1) if g else 0.0
                wc   = wr_cls(wr)

                # Generate dual counter decks with exclusion awareness
                result = engine.generate_dual_counter_decks(
                    dk["names"], excluded_cards=excluded_cards
                )
                deck_a  = result["deck_a"]
                deck_b  = result["deck_b"]
                opp_arc = result["opponent_arch"]
                targets = result["key_targets"]

                # Outer card — player's deck
                st.markdown(
                    f'<div class="deck-analysis-card">'
                    f'<div class="deck-analysis-header">'
                    f'<span class="deck-num-badge">{lbl_dp} #{idx}</span>'
                    f'<span style="font-size:.78rem;font-weight:700;color:#fff">'
                    f'</span>'
                    f'<span class="deck-wr-chip">{g} {lbl_tp} · '
                    f'<span class="{wc}" style="font-weight:800">{wr}% {lbl_wr}</span></span>'
                    f'<span style="background:#1e2030;border:1px solid #252840;'
                    f'border-radius:6px;padding:2px 10px;font-size:.68rem;'
                    f'color:#8090b0;font-weight:700">{lbl_opp}: {opp_arc}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(deck_html(dk["cards"]), unsafe_allow_html=True)

                # Key targets row
                if targets:
                    chips = "".join(f'<span class="target-chip">⚠ {c}</span>' for c in targets)
                    st.markdown(
                        f'<div style="margin:.5rem 0">'
                        f'<div style="font-size:.62rem;color:var(--muted);'
                        f'text-transform:uppercase;letter-spacing:1px;margin-bottom:3px">'
                        f'{lbl_tgt}</div>'
                        f'<div class="target-chips">{chips}</div></div>',
                        unsafe_allow_html=True,
                    )

                # Two counter decks side by side
                col_a, col_b = st.columns(2, gap="small")

                def render_counter(col, deck_info: dict, label: str, panel_cls: str, arch_cls: str, strategy_cls: str, accent_color: str):
                    with col:
                        prob  = deck_info["win_probability"]
                        bw    = bar_width(prob)
                        pc    = prob_color(prob)
                        excl  = deck_info.get("excluded_in_deck", [])

                        st.markdown(
                            f'<div class="{panel_cls}">'
                            f'<div style="display:flex;align-items:center;justify-content:space-between;'
                            f'flex-wrap:wrap;gap:.5rem;margin-bottom:.6rem">'
                            f'<div>'
                            f'<div style="font-size:.62rem;color:#405080;text-transform:uppercase;'
                            f'letter-spacing:1.2px;margin-bottom:3px">{label}</div>'
                            f'<div class="{arch_cls}">{deck_info["counter_arch"]}</div>'
                            f'</div>'
                            f'<div style="text-align:right">'
                            f'<div style="font-size:.6rem;color:var(--muted);text-transform:uppercase;'
                            f'letter-spacing:1px">{lbl_prob}</div>'
                            f'<div class="win-prob-pct" style="color:{pc}">{int(prob)}%</div>'
                            f'<div class="win-prob-bar"><div class="win-prob-fill" '
                            f'style="width:{bw}%;background:{pc}"></div></div>'
                            f'</div></div>',
                            unsafe_allow_html=True,
                        )

                        st.markdown(
                            f'<div style="font-size:.62rem;color:{accent_color};'
                            f'text-transform:uppercase;letter-spacing:1px;margin-bottom:3px">'
                            f'{lbl_cdl}</div>',
                            unsafe_allow_html=True,
                        )
                        st.markdown(
                            counter_deck_html(deck_info["counter_deck"], card_img_cache, excluded_cards),
                            unsafe_allow_html=True,
                        )

                        st.markdown(
                            f'<div class="{strategy_cls}">'
                            f'<strong style="color:{accent_color}">{lbl_str}:</strong> '
                            f'{deck_info["reasoning"]}</div>',
                            unsafe_allow_html=True,
                        )

                        if excl:
                            st.markdown(
                                f'<div style="font-size:.65rem;color:#e74c3c;margin-top:.4rem">'
                                f'{lbl_warn}: {", ".join(excl)}</div>',
                                unsafe_allow_html=True,
                            )

                        st.markdown('</div>', unsafe_allow_html=True)

                render_counter(
                    col_a, deck_a, lbl_a,
                    "counter-panel", "counter-arch-chip", "counter-strategy", "var(--cyan)",
                )
                render_counter(
                    col_b, deck_b, lbl_b,
                    "counter-panel counter-panel-b", "counter-arch-chip counter-arch-chip-b",
                    "counter-strategy counter-strategy-b", "#c080ff",
                )

                # Close outer card div
                st.markdown("</div>", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — SIGNATURE DECKS
# ══════════════════════════════════════════════════════════════════════════════

with tab_sigs:
    if not battles:
        st.info(t("no_sig_sim" if not live else "no_sig_live", lang))
    else:
        deck_map: dict[tuple, dict] = {}
        for b in battles:
            cards = b.get("team_cards", [])
            if not cards:
                continue
            key = tuple(sorted(c["name"] for c in cards))
            if key not in deck_map:
                deck_map[key] = {"cards": cards, "games": 0, "wins": 0}
            deck_map[key]["games"] += 1
            deck_map[key]["wins"]  += int(b["won"])

        ranked      = sorted(deck_map.values(), key=lambda x: x["games"], reverse=True)
        total_games = len(battles)
        wins_games  = sum(1 for b in battles if b["won"])

        st.markdown(f"""
<div style="display:flex;gap:1rem;margin-bottom:1rem;flex-wrap:wrap">
  <div class="stat-box" style="flex:1;min-width:110px">
    <div class="stat-val">{len(ranked)}</div>
    <div class="stat-lbl">{t("unique_decks", lang)}</div>
  </div>
  <div class="stat-box" style="flex:1;min-width:110px">
    <div class="stat-val">{total_games}</div>
    <div class="stat-lbl">{t("total_battles", lang)}</div>
  </div>
  <div class="stat-box" style="flex:1;min-width:110px">
    <div class="stat-val" style="color:#2ecc71">
      {round(wins_games / total_games * 100, 1) if total_games else 0}%
    </div>
    <div class="stat-lbl">{t("overall_wr", lang)}</div>
  </div>
</div>
""", unsafe_allow_html=True)

        st.markdown(f'<p class="sec-label">{t("sig_section_label", lang)}</p>', unsafe_allow_html=True)

        for rank, dk in enumerate(ranked[:15], 1):
            g   = dk["games"]
            w   = dk["wins"]
            wr  = round(w / g * 100, 1) if g else 0.0
            wc  = wr_cls(wr)
            upc = round(g / total_games * 100) if total_games else 0
            st.markdown(f"""
<div class="sig-deck">
  <div class="sig-rank">#{rank} {t("sig_deck_rank", lang)} · {upc}% {t("of_battles", lang)}</div>
  {deck_html(dk["cards"])}
  <div class="sig-stats">
    <div><div class="sig-stat-val {wc}">{wr}%</div>
         <div class="sig-stat-lbl">{t("win_rate", lang)}</div></div>
    <div><div class="sig-stat-val">{g}</div>
         <div class="sig-stat-lbl">{t("games", lang)}</div></div>
    <div><div class="sig-stat-val" style="color:#2ecc71">{w}</div>
         <div class="sig-stat-lbl">{t("wins", lang)}</div></div>
    <div><div class="sig-stat-val" style="color:#e74c3c">{g - w}</div>
         <div class="sig-stat-lbl">{t("losses", lang)}</div></div>
  </div>
</div>
""", unsafe_allow_html=True)
