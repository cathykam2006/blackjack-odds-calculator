# Blackjack Odds Calculator

A single-page web app that tells you the best move in blackjack (**hit, stand, double down or split**) from the cards on the table.

Enter the dealer's up card, your hand and the cards you can see at the other seats (1–7 players). The app removes every visible card from the shoe and calculates the exact probability of winning, pushing and losing for each move, plus the expected return per $1 bet.

## Features

- Choose the number of players at the table (1–7) and the number of decks (1, 2, 4, 6 or 8)
- Rule options: dealer hits soft 17, double after split
- Exact, composition-dependent calculation (no simulation): the cards you can see change the odds
- Win / push / lose percentages and expected return for every legal move
- Fallback advice when the casino doesn't allow doubling or splitting
- Dealer final-total distribution (17–21, bust)
- "New round" keeps track of cards already played until you clear them after a shuffle
- Keyboard input: `A`, `2`–`9`, `T`/`J`/`Q`/`K`, `Backspace`

## How to use

**Web version:** open `index.html` in any browser, or use the live site at https://cathykam2006.github.io/blackjack-odds-calculator/. It has no dependencies or build step and works offline.

**Streamlit version:** `streamlit_app.py` is the same calculator as a Streamlit app, with the odds engine in Python (`blackjack_engine.py`).

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Assumptions

- The dealer has already checked for blackjack and doesn't have it
- Blackjack pays 3:2
- One split only; split aces get one card each
- No surrender or insurance

In the web version the calculation runs in a Web Worker, so the page stays responsive on hands that need deeper search. In the Streamlit version results are cached, so revisiting a hand is instant.
