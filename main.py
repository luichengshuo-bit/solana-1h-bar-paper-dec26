import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

HIST = {}        # symbol -> list of (o, h, l, c) ints
EMA = {}         # symbol -> EMA5 float
ENTRY = {}       # symbol -> entry price (open of fill bar)
PEAK = {}        # symbol -> high-water close since entry
HBARS = {}       # symbol -> bars held
MODE = {}        # symbol -> "bull" | "bear" | "probe"
BUY_MODE = {}    # symbol -> intended mode for pending buy
PEND_BUY = set()
PEND_SELL = set()
FILLED = [0]
PEAK_EQ = [0]
LAST_BEAR = [-100]
PROBE_ACTIVE = [False]


def on_hello(state):
    for d in (HIST, EMA, ENTRY, PEAK, HBARS, MODE, BUY_MODE):
        d.clear()
    PEND_BUY.clear()
    PEND_SELL.clear()
    FILLED[0] = 0
    PEAK_EQ[0] = int(state.equity)
    LAST_BEAR[0] = -100
    PROBE_ACTIVE[0] = False


def on_batch(state, batch):
    for bar in sorted(batch["bars"], key=lambda b: b["symbol"]):
        sym = bar["symbol"]
        o, h, l, c = int(bar["o"]), int(bar["h"]), int(bar["l"]), int(bar["c"])
        HIST.setdefault(sym, []).append((o, h, l, c))
        if c > 0:
            prev = EMA.get(sym)
            EMA[sym] = float(c) if prev is None else prev + (float(c) - prev) * (2.0 / 6.0)

    just_bought = set()
    for f in batch.get("fills", []):
        sym = f.get("symbol")
        side = f.get("side")
        if side == "buy":
            PEND_BUY.discard(sym)
            mode = BUY_MODE.pop(sym, None)
            if f.get("status") == "filled":
                FILLED[0] += 1
                just_bought.add(sym)
                hist = HIST.get(sym, [])
                ep = hist[-1][0] if hist and hist[-1][0] > 0 else (state.close(sym) or 1)
                ENTRY[sym] = ep
                PEAK[sym] = ep
                HBARS[sym] = 0
                MODE[sym] = mode or "bull"
            elif mode == "probe":
                PROBE_ACTIVE[0] = False
        elif side == "sell":
            PEND_SELL.discard(sym)
            if f.get("status") == "filled":
                FILLED[0] += 1
                if MODE.get(sym) == "probe":
                    PROBE_ACTIVE[0] = False
                for d in (ENTRY, PEAK, HBARS, MODE):
                    d.pop(sym, None)

    if state.equity > PEAK_EQ[0]:
        PEAK_EQ[0] = state.equity
    for sym in sorted(state.positions):
        if state.positions[sym].qty > 0 and sym not in just_bought:
            HBARS[sym] = HBARS.get(sym, 0) + 1

    if state.warming_up:
        return []

    cap = int(state.hello["caps"]["max_orders_per_bar"])
    max_open = int(state.hello["caps"].get("max_open_positions", 10))
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    syms = sorted(state.symbols)

    r6s, n_pos4, scores = [], 0, {}
    for sym in syms:
        hist = HIST.get(sym, [])
        if not hist:
            continue
        c = hist[-1][3]
        if len(hist) >= 7 and hist[-7][3] > 0:
            r6s.append(c / hist[-7][3] - 1.0)
        if len(hist) >= 5 and hist[-5][3] > 0 and c > hist[-5][3]:
            n_pos4 += 1
        r3 = (c / hist[-4][3] - 1.0) if len(hist) >= 4 and hist[-4][3] > 0 else 0.0
        r8 = (c / hist[-9][3] - 1.0) if len(hist) >= 9 and hist[-9][3] > 0 else r3
        o, h, l, _ = hist[-1]
        clv = ((c - l) / (h - l)) if h > l else 0.0
        scores[sym] = 0.45 * r3 + 0.35 * r8 + 0.20 * clv

    univ6 = (sum(r6s) / len(r6s)) if len(r6s) >= 5 else 0.0
    bear = univ6 < -0.012
    bull = (univ6 > 0.006) and (n_pos4 >= 4)
    ordered = sorted(scores, key=lambda s: (-scores[s], s))
    rank = {s: i for i, s in enumerate(ordered)}
    n_ranked = len(ordered)

    sells, buys, sold = [], [], set()
    dd_shield = PEAK_EQ[0] > 0 and state.equity * 100 < PEAK_EQ[0] * 86
    scored_k = state.seq - state.warmup_bars

    for sym in sorted(state.positions):
        held = state.positions[sym]
        if held.qty <= 0 or sym in PEND_SELL or sym in sold:
            continue
        hist = HIST.get(sym, [])
        if not hist:
            continue
        c = hist[-1][3]
        PEAK[sym] = max(PEAK.get(sym, c), c)
        m = MODE.get(sym, "bull")
        do_exit = False
        if m == "probe":
            do_exit = True
        elif m == "bear":
            e = ENTRY.get(sym, c)
            if c * 100 >= e * 102 or c * 1000 <= e * 987 or HBARS.get(sym, 0) >= 4:
                do_exit = True
        else:
            ema = EMA.get(sym)
            r = rank.get(sym)
            if (ema is not None and c < ema * 997 // 1000) or (n_ranked >= 5 and r is not None and r >= n_ranked - 2):
                do_exit = True
            elif c * 1000 <= PEAK[sym] * 975:
                do_exit = True
        if do_exit:
            sells.append({"side": "sell", "symbol": sym, "qty": held.qty, "max_slippage_bps": 300})
            sold.add(sym)
            PEND_SELL.add(sym)

    avail = state.cash
    gross = sum(state.value(s, h.qty) for s, h in state.positions.items())

    def add_buy(sym, target, mode, max_gross):
        nonlocal avail, gross
        if sym in state.positions or sym in PEND_BUY or sym in PEND_SELL or sym in sold:
            return False
        if len(state.positions) + len(PEND_BUY) >= max_open:
            return False
        if len(sells) + len(buys) >= cap:
            return False
        if gross + target > max_gross:
            target = max(0, max_gross - gross)
        room = state.weight_room(sym) * 98 // 100
        amt = min(target, avail, room)
        if amt < min_notional:
            return False
        imp = state.impact_bps(sym, amt)
        while imp is not None and imp > 15 and amt * 3 // 4 >= min_notional:
            amt = amt * 3 // 4
            imp = state.impact_bps(sym, amt)
        if imp is None or imp > 15 or amt < min_notional:
            return False
        buys.append({"side": "buy", "symbol": sym, "notional_quote_units": int(amt), "max_slippage_bps": 150})
        avail -= amt
        gross += amt
        PEND_BUY.add(sym)
        BUY_MODE[sym] = mode
        return True

    if not dd_shield:
        if bull:
            entries = 0
            max_gross = state.equity * 36 // 100
            for sym in ordered:
                if entries >= 2:
                    break
                if rank.get(sym, 99) >= 2 or scores.get(sym, 0.0) <= 0.004:
                    continue
                c = HIST.get(sym, [(0, 0, 0, 0)])[-1][3]
                ema = EMA.get(sym)
                if ema is None or c <= ema:
                    continue
                if add_buy(sym, state.equity * 16 // 100, "bull", max_gross):
                    entries += 1
        elif bear and scored_k - LAST_BEAR[0] >= 10:
            has_bear = "bear" in MODE.values() or "bear" in BUY_MODE.values()
            if not has_bear:
                for sym in ordered:
                    hist = HIST.get(sym, [])
                    if len(hist) < 2:
                        continue
                    o, h, l, c = hist[-1]
                    if o <= 0 or h <= l:
                        continue
                    if c * 1000 <= o * 955 and (c - l) * 100 >= (h - l) * 50:
                        if add_buy(sym, state.equity * 6 // 100, "bear", state.equity * 8 // 100):
                            LAST_BEAR[0] = scored_k
                            break

    if scored_k >= 18:
        need = min(8, scored_k // 7 + 1)
        if FILLED[0] < need and not PROBE_ACTIVE[0]:
            for sym in ("SOL", "WETH", "JITOSOL"):
                if sym in state.symbols and sym not in state.positions and sym not in PEND_BUY:
                    if add_buy(sym, 15_000_000, "probe", state.equity * 5 // 100):
                        PROBE_ACTIVE[0] = True
                        break

    return (sells + buys)[:cap]


if __name__ == "__main__":
    makefun_bars.run(on_batch, on_hello=on_hello)
