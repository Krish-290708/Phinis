"""Phinis allocation engine: fixed, auditable rules. No LLM decides money here."""
from dataclasses import dataclass
import numpy as np


@dataclass
class Goal:
    price: float = 120_000
    months: int = 24
    saved: float = 40_000
    monthly: float = 3_000
    inflation: float = 0.05
    risk: float = 0.5          # risk capacity, 0 to 1

    @property
    def target(self):
        return self.price * (1 + self.inflation) ** (self.months / 12)


DEBT, SAVINGS, EQ_MU, EQ_SIGMA, MULT = 0.07, 0.03, 0.10, 0.18, 3.0


def mrate(annual):
    """Monthly rate that compounds to the annual rate (returns compound yearly)."""
    return (1 + annual) ** (1 / 12) - 1


def required_sip(wealth, target, left, debt=DEBT):
    """Monthly saving needed to finish with no equity."""
    if left <= 0:
        return 0.0
    i = mrate(debt)
    need = (target - wealth * (1 + i) ** left) * i / ((1 + i) ** left - 1)
    return float(np.ceil(max(need, 0) * 1.005 / 50) * 50)


def weights(wealth, sip, target, left, debt, risk):
    """Cushion rule: only money you can afford to lose may go to equity."""
    i = mrate(debt)
    pv_target = target / (1 + i) ** left
    pv_sip = sip * (1 - (1 + i) ** -left) / i
    cushion = np.maximum(wealth + pv_sip - pv_target, 0)
    cap = risk * np.clip((left - 6) / 30, 0, 1)        # no equity in last 6 months
    eq = np.minimum(cap, MULT * cushion / np.maximum(wealth, 1))
    eq = np.where(wealth >= pv_target, 0, eq)          # goal funded: lock it
    sav = np.full_like(eq, 1.0 if left <= 1 else 0.0)
    return sav, (1 - sav) * (1 - eq), (1 - sav) * eq


def simulate(g, shock=None, shock_month=0, paths=1, all_equity=False, seed=7):
    rng = np.random.default_rng(seed)
    w = np.full(paths, float(g.saved))
    price, debt, sav_r, sip = g.price, DEBT, SAVINGS, g.monthly
    target = g.target
    rows, hist = [], [w.copy()]
    for m in range(1, g.months + 1):
        if m == shock_month:
            if shock == "Inflation shock":
                target = price * 1.10 * 1.05
            elif shock == "Rate cut":
                debt -= 0.005
            elif shock == "Raise of 20%":
                sip += 700
            elif shock == "GST cut on bikes":
                target *= 0.92
        left = g.months - m + 1
        s, d, e = weights(w, sip, target, left, debt, g.risk)
        if all_equity:
            s, d, e = s * 0, d * 0, np.ones(paths)
        if paths == 1:
            re = np.full(1, mrate(EQ_MU))
        else:
            re = np.exp(rng.normal(np.log(1 + EQ_MU) / 12 - EQ_SIGMA**2 / 24,
                                   EQ_SIGMA / 12**0.5, paths)) - 1
        if shock == "Market rally" and m <= shock_month:
            re = np.full(paths, 1.25 ** (1 / shock_month) - 1)
        if shock == "Market dip" and m == shock_month:
            re = np.full(paths, -0.15)
        paid = 0 if shock == "Job loss (2 months)" and shock_month <= m < shock_month + 2 else sip
        w = w * (s * (1 + mrate(sav_r)) + d * (1 + mrate(debt)) + e * (1 + re)) + paid
        hist.append(w.copy())
        rows.append(dict(month=m, value=float(np.median(w)), target=target,
                         Savings=float(s.mean()), Debt=float(d.mean()),
                         Equity=float(e.mean()), debt_rate=debt, sip=sip))
    return rows, np.array(hist), target


SHOCKS = {"Market dip": 18, "Market rally": 12, "Inflation shock": 12,
          "Rate cut": 6, "Raise of 20%": 12, "Job loss (2 months)": 12,
          "GST cut on bikes": 12}
