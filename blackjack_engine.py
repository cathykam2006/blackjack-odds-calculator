"""Exact, composition-dependent blackjack odds.

Ranks are 1..10 (1 = Ace, 10 = any ten-value card). A shoe is a tuple of 11
counts: index 0 is the total number of cards, 1..10 the count of each rank.
Assumes the dealer has peeked and does not have blackjack, blackjack pays 3:2,
one split only (split aces get one card), no surrender.
"""
from __future__ import annotations

from dataclasses import dataclass

LOSE = (0.0, 0.0, 1.0, -1.0)  # (win, push, lose, expected return)


def make_shoe(decks: int) -> list[int]:
    s = [0] * 11
    for r in range(1, 10):
        s[r] = 4 * decks
    s[10] = 16 * decks
    s[0] = 52 * decks
    return s


def hand_value(cards: list[int]) -> tuple[int, bool, int, bool]:
    hard = sum(cards)
    ace = 1 in cards
    soft = ace and hard + 10 <= 21
    return hard, ace, hard + 10 if soft else hard, soft


def _draw(shoe: tuple, r: int) -> tuple:
    s = list(shoe)
    s[r] -= 1
    s[0] -= 1
    return tuple(s)


class _Solver:
    def __init__(self, up: int, h17: bool, das: bool):
        self.up, self.h17, self.das = up, h17, das
        self.dealer_memo: dict = {}
        self.drec_memo: dict = {}
        self.play_memo: dict = {}

    # ---- dealer -------------------------------------------------------
    def _dealer_rec(self, shoe: tuple, hard: int, ace: bool) -> tuple:
        """Distribution of dealer finals [17,18,19,20,21,bust] from this state."""
        if hard > 21:
            return (0, 0, 0, 0, 0, 1)
        soft = ace and hard + 10 <= 21
        best = hard + 10 if soft else hard
        if best >= 17 and not (self.h17 and soft and best == 17):
            out = [0.0] * 6
            out[best - 17] = 1.0
            return tuple(out)
        key = (shoe, hard, ace)
        hit = self.drec_memo.get(key)
        if hit is not None:
            return hit
        n = shoe[0]
        acc = [0.0] * 6
        for r in range(1, 11):
            c = shoe[r]
            if not c:
                continue
            q = c / n
            sub = self._dealer_rec(_draw(shoe, r), hard + r, ace or r == 1)
            for i in range(6):
                acc[i] += q * sub[i]
        res = tuple(acc)
        self.drec_memo[key] = res
        return res

    def dealer_probs(self, shoe: tuple) -> tuple:
        hit = self.dealer_memo.get(shoe)
        if hit is not None:
            return hit
        up = self.up
        allowed = [r for r in range(1, 11) if shoe[r]
                   and not ((up == 1 and r == 10) or (up == 10 and r == 1))]
        tot = sum(shoe[r] for r in allowed)
        acc = [0.0] * 6
        for r in allowed:
            q = shoe[r] / tot
            sub = self._dealer_rec(_draw(shoe, r), up + r, up == 1 or r == 1)
            for i in range(6):
                acc[i] += q * sub[i]
        res = tuple(acc)
        self.dealer_memo[shoe] = res
        return res

    # ---- player -------------------------------------------------------
    def stand(self, shoe: tuple, total: int) -> tuple:
        if total > 21:
            return LOSE
        d = self.dealer_probs(shoe)
        w, p, l = d[5], 0.0, 0.0
        for t in range(17, 22):
            q = d[t - 17]
            if total > t:
                w += q
            elif total == t:
                p += q
            else:
                l += q
        return (w, p, l, w - l)

    def best_play(self, shoe: tuple, hard: int, ace: bool) -> tuple:
        if hard > 21:
            return LOSE
        key = (shoe, hard, ace)
        hit = self.play_memo.get(key)
        if hit is not None:
            return hit
        total = hard + 10 if ace and hard + 10 <= 21 else hard
        out = self.stand(shoe, total)
        if total < 21:
            h = self.hit(shoe, hard, ace)
            if h[3] > out[3]:
                out = h
        self.play_memo[key] = out
        return out

    def _mix(self, shoe: tuple, fn) -> tuple:
        n = shoe[0]
        acc = [0.0] * 4
        for r in range(1, 11):
            c = shoe[r]
            if not c:
                continue
            q = c / n
            sub = fn(_draw(shoe, r), r)
            for i in range(4):
                acc[i] += q * sub[i]
        return tuple(acc)

    def hit(self, shoe: tuple, hard: int, ace: bool) -> tuple:
        return self._mix(shoe, lambda s, r: self.best_play(s, hard + r, ace or r == 1))

    def double(self, shoe: tuple, hard: int, ace: bool) -> tuple:
        def f(s, r):
            h, a = hard + r, ace or r == 1
            w, p, l, ev = self.stand(s, h + 10 if a and h + 10 <= 21 else h)
            return (w, p, l, 2 * ev)
        return self._mix(shoe, f)

    def split(self, shoe: tuple, c: int) -> tuple:
        def f(s, r):
            h, a = c + r, c == 1 or r == 1
            if c == 1:  # split aces get one card
                return self.stand(s, h + 10 if a and h + 10 <= 21 else h)
            best = self.best_play(s, h, a)
            if self.das:
                d = self.double(s, h, a)
                if d[3] > best[3]:
                    best = d
            return best
        w, p, l, ev = self._mix(shoe, f)
        return (w, p, l, 2 * ev)  # two hands


@dataclass
class Result:
    error: str | None = None
    natural: bool = False
    bust: bool = False
    total: int = 0
    soft: bool = False
    actions: dict | None = None  # name -> (win, push, lose, ev)
    dealer: tuple | None = None  # [17,18,19,20,21,bust]


def analyse(decks: int, up: int, mine: list[int], seen: list[int],
            h17: bool = False, das: bool = True) -> Result:
    shoe = make_shoe(decks)
    for c in [up, *mine, *seen]:
        if shoe[c] <= 0:
            name = "Aces" if c == 1 else "10-value cards" if c == 10 else f"{c}s"
            return Result(error=f"More {name} entered than the shoe holds.")
        shoe[c] -= 1
        shoe[0] -= 1
    shoe_t = tuple(shoe)
    hard, ace, total, soft = hand_value(mine)
    res = Result(total=total, soft=soft)
    if len(mine) == 2 and total == 21:
        res.natural = True
        return res
    if hard > 21:
        res.bust = True
        return res
    sv = _Solver(up, h17, das)
    acts = {"Stand": sv.stand(shoe_t, total)}
    if total < 21:
        acts["Hit"] = sv.hit(shoe_t, hard, ace)
    if len(mine) == 2:
        acts["Double down"] = sv.double(shoe_t, hard, ace)
        if mine[0] == mine[1]:
            acts["Split"] = sv.split(shoe_t, mine[0])
    res.actions = acts
    res.dealer = sv.dealer_probs(shoe_t)
    return res
