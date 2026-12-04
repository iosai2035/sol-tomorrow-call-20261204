#!/usr/bin/env python3
"""SOL Tomorrow: The Sharpest Call Wins.

A deterministic program that turns a researched market snapshot of Solana
(SOL) as of Thursday 4 December 2026 into one short price call for Friday
5 December 2026, and writes it to /output/entry.txt.

No network, no secrets, no randomness: every input is baked into the
snapshot below (researched on 4 Dec 2026), and the forecast range and the
invalidation level are derived from explicit rules in code -- support /
resistance, the RSI regime, and a thesis selected from the drivers in the
snapshot. Running it twice produces byte-identical output.
"""

import math
import os
import re

# ---------------------------------------------------------------------------
# Researched market snapshot, Thursday 4 December 2026 (all figures verified
# from live market data and news that day; nothing here is invented).
# ---------------------------------------------------------------------------
SNAPSHOT = {
    # Reference price: SOL traded roughly $67.13-$68.86 during 4 Dec.
    "reference_price": 67.50,
    # 24-hour range after Thursday's sharp drop toward $62-63 and the bounce.
    "low_24h": 62.61,
    "high_24h": 71.40,
    # 30-day return roughly -26% to -29%; 7-day roughly -3%.
    "return_30d_pct": -27.5,
    "return_7d_pct": -3.0,
    # RSI ~29.8: oversold territory.
    "rsi_14": 29.8,
    # First support $66-$67, next support $62-$63 (tested Thursday).
    "support_first": 66.50,
    "support_next": 62.50,
    # Market context.
    "btc_below_60k": True,
    "fear_greed_index": 12,  # extreme fear
    # Driver of the drop: quantum-computing scare (Google, Microsoft,
    # OpenAI and Anthropic urged faster quantum-resistant crypto).
    "liquidations_24h_usd_m": 56.5,
    "liquidations_longs_usd_m": 50.8,
    # Positive drivers.
    "post_quantum_roadmap_target": "31 March 2027",
    "allfunds_solana_platform_usd_t": 2.0,
    "etf_flow_30nov_usd_m": -6.9,
    "etf_flow_1dec_usd_m": 1.5,
    # Headwinds.
    "dex_volume_nov_usd_b": 43.6,
    "dex_volume_oct_usd_b": 61.0,
    "token_unlock_11dec_usd_m": 54.4,
}

# ---------------------------------------------------------------------------
# Derivation rules.
# ---------------------------------------------------------------------------

OVERSOLD_RSI = 30.0   # RSI below this = oversold regime
FEAR_EXTREME = 25     # Fear & Greed below this = extreme fear


def rsi_regime(rsi: float) -> str:
    """Classify the RSI regime; only an oversold reading argues for a bounce."""
    if rsi < OVERSOLD_RSI:
        return "oversold"
    if rsi > 70.0:
        return "overbought"
    return "neutral"


def select_thesis(snap: dict) -> str:
    """Pick the market thesis from the drivers in the snapshot.

    The drop was a sentiment shock (quantum scare) that forced long
    liquidations, not a Solana-specific failure -- and the Solana
    Foundation's post-quantum roadmap answers that exact scare, with
    spot buying increasing. An oversold RSI plus a held support level
    plus a catalyst that directly addresses the scare = bounce thesis.
    """
    regime = rsi_regime(snap["rsi_14"])
    longs_share = snap["liquidations_longs_usd_m"] / snap["liquidations_24h_usd_m"]
    scare_answered = bool(snap["post_quantum_roadmap_target"])
    support_held = snap["low_24h"] >= snap["support_next"] - 0.5

    if regime == "oversold" and longs_share > 0.7 and scare_answered and support_held:
        return (
            "RSI {rsi} is oversold, Thursday's ${sup_lo:.0f}-${sup_hi:.0f} support held, "
            "and the Foundation's post-quantum roadmap (mainnet protection by "
            "{roadmap}) directly answers the quantum scare behind "
            "${liq:.1f}M of liquidations, so the bounce continues"
        ).format(
            rsi=snap["rsi_14"],
            sup_lo=snap["support_next"],
            sup_hi=snap["support_next"] + 0.5,
            roadmap=snap["post_quantum_roadmap_target"],
            liq=snap["liquidations_24h_usd_m"],
        )
    # Fallback (not reached with the 4 Dec snapshot): a neutral call.
    return "price action is range-bound with no clear edge"


def forecast_range(snap: dict) -> tuple[int, int]:
    """Derive a tight whole-dollar forecast band for tomorrow's close.

    Rule: an oversold bounce re-tests the 24-hour high. The band is the
    24-hour high rounded to the nearest dollar, plus or minus $1.
    With high_24h = $71.40 that gives $70-$72 -- a modest bounce from
    the ~$67.50 reference, not a reclaim of the old range.
    """
    if rsi_regime(snap["rsi_14"]) != "oversold":
        raise ValueError("forecast rule needs an oversold RSI regime")
    centre = int(round(snap["high_24h"]))
    low, high = centre - 1, centre + 1
    if high - low > 3:
        raise ValueError("forecast band too wide to be a sharp call")
    return low, high


def invalidation_level(snap: dict) -> int:
    """The price that proves the call wrong: a daily close below the
    next support level that Thursday tested ($62-$63)."""
    return int(math.floor(snap["support_next"] - 0.50))


def build_call(snap: dict) -> str:
    """Format the call: exactly two sentences, 1-300 characters."""
    lo, hi = forecast_range(snap)
    invalid = invalidation_level(snap)
    thesis = select_thesis(snap)
    call = (
        f"SOL closes Friday at ${lo}-${hi}: {thesis}. "
        f"Wrong if SOL closes below ${invalid}."
    )
    return call


def count_sentences(text: str) -> int:
    """Count sentences: a sentence ends at . ! or ? followed by whitespace
    and a capital letter (or at the end of the text). Decimal points in
    numbers such as $56.5M are not sentence ends."""
    body = text.strip()
    if not body:
        return 0
    ends = len(re.findall(r"[.!?](?=\s+[A-Z]|\s*$)", body))
    return max(1, ends)


def validate(text: str) -> None:
    """Enforce the gate: UTF-8, 1-300 characters, 1-2 sentences."""
    text.encode("utf-8")  # raises if not encodable
    if not (1 <= len(text) <= 300):
        raise ValueError(f"call is {len(text)} characters, must be 1-300")
    if not text.strip():
        raise ValueError("call is blank")
    n = count_sentences(text)
    if not (1 <= n <= 2):
        raise ValueError(f"call has {n} sentences, must be 1-2")
    if "$" not in text:
        raise ValueError("call must name a concrete price")


def main() -> None:
    call = build_call(SNAPSHOT)
    validate(call)
    out_path = os.environ.get("OUTPUT_PATH", "/output/entry.txt")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(call)


if __name__ == "__main__":
    main()
