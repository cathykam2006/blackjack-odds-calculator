"""Blackjack odds calculator — Streamlit app.

Enter the dealer's up card, your hand and the cards visible at other seats;
get the exact win / push / lose odds and expected return for hit, stand,
double down and split.
"""
import streamlit as st

from blackjack_engine import analyse

st.set_page_config(page_title="Blackjack Odds Calculator", page_icon="🂡", layout="wide")

RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["♠", "♥", "♦", "♣"]


def val(r: str) -> int:
    return 1 if r == "A" else 10 if r in ("10", "J", "Q", "K") else int(r)


def label(cards: list[str]) -> str:
    hard = sum(val(c) for c in cards)
    return f"soft {hard + 10}" if "A" in cards and hard + 10 <= 21 else str(hard)


st.markdown(
    """<style>
    .bj-card{display:inline-flex;align-items:center;justify-content:center;width:38px;height:52px;margin:2px 4px 2px 0;
      border-radius:6px;background:#fff;color:#111;font:700 19px/1 sans-serif;box-shadow:0 2px 6px #0004;position:relative}
    .bj-card.r{color:#c8102e}.bj-card small{position:absolute;bottom:2px;right:4px;font-size:11px}
    .bj-seat{background:#0f5a3e;color:#eef6f0;border-radius:12px;padding:8px 12px;margin-bottom:6px;min-height:68px;
      display:flex;align-items:center;gap:12px;flex-wrap:wrap;border:2px solid transparent}
    .bj-seat.on{border-color:#e9c46a}.bj-who{width:130px;font-weight:600;font-size:14px}
    .bj-tot{margin-left:auto;font-weight:600}
    .bj-big{font-size:64px;font-weight:800;line-height:1;color:#1a9e5c;margin:4px 0}
    .bj-bar{display:flex;height:12px;border-radius:6px;overflow:hidden;margin:6px 0 2px}
    .bj-bar i{display:block}
    </style>""",
    unsafe_allow_html=True,
)

# ---------------- state ----------------
ss = st.session_state
if "spots" not in ss:
    ss.spots = {"dealer": ["10"], "you": ["10", "6"], "s2": ["5", "9"], "s3": ["7", "2"], "seen": []}
    ss.active = "you"

with st.sidebar:
    st.header("Table settings")
    n_players = st.selectbox("Players at table (including you)", list(range(1, 8)), index=2)
    decks = st.selectbox("Decks in the shoe", [1, 2, 4, 6, 8], index=3)
    h17 = st.checkbox("Dealer hits soft 17", value=False)
    das = st.checkbox("Double after split allowed", value=True)
    st.caption(
        "Assumes the dealer has already checked for blackjack and doesn't have it, blackjack pays 3:2, "
        "one split only (split aces get one card), no surrender."
    )


def seats() -> list[tuple[str, str]]:
    s = [("dealer", "Dealer (up card)"), ("you", "You")]
    s += [(f"s{i}", f"Player {i}") for i in range(2, n_players + 1)]
    s.append(("seen", "Other cards seen"))
    return s


SEATS = seats()
keys = [k for k, _ in SEATS]
for k in list(ss.spots):
    if k not in keys:
        del ss.spots[k]
for k in keys:
    ss.spots.setdefault(k, [])
if ss.active not in keys:
    ss.active = "you"


def add_card(r: str) -> None:
    k = ss.active
    if k == "dealer":
        ss.spots[k] = [r]
    else:
        ss.spots[k].append(r)
    order = [x for x in keys if x != "seen"]
    if k == "dealer" or (k != "seen" and len(ss.spots[k]) == 2):
        nxt = next((x for x in order[order.index(k) + 1:] if len(ss.spots[x]) < 2), None)
        ss.active = nxt or ("you" if k != "you" else k)
    ss.seat_pick = dict(SEATS)[ss.active]


def new_round() -> None:
    for k in keys:
        if k != "seen":
            ss.spots["seen"] += ss.spots[k]
            ss.spots[k] = []
    ss.active = "dealer"
    ss.seat_pick = dict(SEATS)["dealer"]


st.title("Blackjack odds calculator")
st.write(
    "Enter the dealer's up card, your hand and the cards you can see at other seats. "
    "It works out the exact odds of every move, taking out every card already on the table."
)

left, right = st.columns([1.1, 1], gap="large")

with left:
    names = [n for _, n in SEATS]
    if "seat_pick" not in ss or ss.seat_pick not in names:
        ss.seat_pick = dict(SEATS)[ss.active]
    pick = st.radio("Next card goes to", names, horizontal=True, key="seat_pick")
    ss.active = keys[names.index(pick)]

    for k, n in SEATS:
        cs = ss.spots[k]
        cards = "".join(
            f'<span class="bj-card {"r" if i % 4 in (1, 2) else ""}">{c}<small>{SUITS[i % 4]}</small></span>'
            for i, c in enumerate(cs)
        ) or '<span style="opacity:.6">No cards</span>'
        tot = f'<span class="bj-tot">{label(cs)}</span>' if k in ("dealer", "you") and cs else ""
        st.markdown(
            f'<div class="bj-seat {"on" if k == ss.active else ""}"><div class="bj-who">{n}</div>{cards}{tot}</div>',
            unsafe_allow_html=True,
        )

    rows = [RANKS[:7], RANKS[7:]]
    for row in rows:
        cols = st.columns(7)
        for c, r in zip(cols, row):
            c.button(r, key=f"add_{r}", on_click=add_card, args=(r,), use_container_width=True)

    b1, b2, b3 = st.columns(3)
    b1.button("Remove last card", on_click=lambda: ss.spots[ss.active] and ss.spots[ss.active].pop(),
              use_container_width=True)
    b2.button("Clear this seat", on_click=lambda: ss.spots.__setitem__(ss.active, []), use_container_width=True)
    b3.button("New round", on_click=new_round, use_container_width=True,
              help="Moves this round's cards into 'Other cards seen' so the shoe keeps track. "
                   "Clear that seat after a shuffle.")


@st.cache_data(show_spinner=False, max_entries=500)
def solve(decks, up, mine, seen, h17, das):
    return analyse(decks, up, list(mine), list(seen), h17, das)


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def money(x: float) -> str:
    return f"{'+' if x >= 0 else '−'}${abs(x):.3f}"


with right:
    dealer, you = ss.spots["dealer"], ss.spots["you"]
    if not dealer or len(you) < 2:
        st.subheader("Waiting for cards")
        st.markdown(
            f'<div class="bj-big" style="font-size:40px">{"Add the dealer’s card" if not dealer else "Add your 2 cards"}</div>',
            unsafe_allow_html=True,
        )
        st.caption("The hit / stand / double / split advice appears as soon as the dealer's up card and your first two cards are in.")
    else:
        seen = tuple(val(c) for k in keys if k not in ("dealer", "you") for c in ss.spots[k])
        with st.spinner("Calculating…"):
            res = solve(decks, val(dealer[0]), tuple(val(c) for c in you), seen, h17, das)
        if res.error:
            st.error(res.error)
        elif res.natural:
            st.markdown('<div class="bj-big">Blackjack!</div>', unsafe_allow_html=True)
            st.write("Nothing to decide: it pays 3:2 (+$1.50 per $1).")
        elif res.bust:
            st.markdown('<div class="bj-big" style="color:#c8102e">Bust</div>', unsafe_allow_html=True)
            st.write("Your hand is over 21. If some of these cards belong to another player, "
                     "remove them from your hand and add them to that player's seat.")
        else:
            acts = sorted(res.actions.items(), key=lambda kv: -kv[1][3])
            best_name, best = acts[0]
            top_win = max(res.actions.items(), key=lambda kv: kv[1][0])[0]
            st.caption(f"Best move with your {'soft ' if res.soft else ''}{res.total}")
            st.markdown(f'<div class="bj-big">{best_name}</div>', unsafe_allow_html=True)
            if best_name in ("Double down", "Split"):
                plain = max((kv for kv in res.actions.items() if kv[0] in ("Hit", "Stand")), key=lambda kv: kv[1][3])[0]
                verb = "double" if best_name == "Double down" else "split"
                st.markdown(f"**If the casino won't let you {verb}: {plain.lower()}.**")
            close = any(best[3] - v[3] < 0.01 for n, v in acts[1:])
            st.write(f"Expected return {money(best[3])} per $1 bet · wins {pct(best[0])} of the time"
                     + (" · very close call" if close else ""))

            for name, (w, p, l, ev) in acts:
                tags = (" ✅ Best return" if name == best_name else "") + (" ⭐ Highest win chance" if name == top_win else "")
                note = " (per hand)" if name == "Split" else " (then best play)" if name == "Hit" else ""
                with st.container(border=True):
                    a, b = st.columns([3, 1])
                    a.markdown(f"**{name}**{tags}")
                    b.markdown(f"<div style='text-align:right;font-weight:700'>{money(ev)}</div>", unsafe_allow_html=True)
                    st.markdown(
                        f'<div class="bj-bar"><i style="width:{w*100}%;background:#1a9e5c"></i>'
                        f'<i style="width:{p*100}%;background:#b9c2bc"></i><i style="width:{l*100}%;background:#e6a3ad"></i></div>',
                        unsafe_allow_html=True,
                    )
                    st.caption(f"Win {pct(w)} · Push {pct(p)} · Lose {pct(l)}{note}")

            st.subheader("Where the dealer ends up")
            cols = st.columns(6)
            for c, lab, q in zip(cols, ["17", "18", "19", "20", "21", "Bust"], res.dealer):
                c.metric(lab, pct(q))

    st.caption(
        "Expected return is the average amount won or lost per $1 bet, including the extra money put out on a "
        "double or split. The best move is the one with the highest expected return; the highest win chance can "
        "be a different move."
    )
