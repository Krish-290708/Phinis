import hashlib, json, re
from dataclasses import replace
from datetime import datetime
import numpy as np
import plotly.graph_objects as go
import streamlit as st
import compare
import extras
from engine import Goal, SHOCKS, simulate, required_sip, weights, mrate

st.set_page_config(page_title="Phinis", layout="wide")
extras.style()
S = st.session_state
defaults = dict(price=120000, months=24, saved=40000, monthly=3000, infl=5,
                risk=0.5, stability="Steady salary", emergency=True)
for k, v in defaults.items():
    S[k] = S.get(k, v)          # keeps your inputs when you change pages
S.setdefault("ledger", [])
COL = {"Savings": "#8AA6A3", "Debt": "#1F6F78", "Equity": "#B8860B"}
rs = lambda x: f"₹{x:,.0f}"
NOTE = ("**Please note:** nothing here is an officially approved recommendation. Phinis is a prototype "
        "for learning, not SEBI-registered investment advice. Returns are assumed, not promised.")


def parse_goal(text):
    """AI or patterns only read the goal. The money maths is in engine.py."""
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])
        r = client.messages.create(
            model="claude-haiku-5-5", max_tokens=1000,
            system="Extract a savings goal. Reply with JSON only, keys price, months, saved, "
                   "monthly (integers). Omit unknowns.",
            messages=[{"role": "user", "content": text}])
        raw = "".join(b.text for b in r.content if b.type == "text")
        return json.loads(re.search(r"\{.*\}", raw, re.S).group())
    except Exception:
        out, t = {}, text.lower().replace(",", "")
        for key, pat in [("months", r"(\d+)\s*(?:months?|mahine)"),
                         ("price", r"(?:costs?|price|worth)\D{0,8}(\d+)"),
                         ("saved", r"(?:have|saved)\D{0,8}(\d+)"),
                         ("monthly", r"(\d+)\s*(?:a|per|every)\s*month")]:
            if m := re.search(pat, t):
                out[key] = int(m.group(1))
        return out


def log(action):
    prev = S.ledger[-1]["hash"] if S.ledger else "start"
    e = dict(time=datetime.now().isoformat(timespec="seconds"), action=action, prev=prev)
    e["hash"] = hashlib.sha256(json.dumps(e).encode()).hexdigest()[:16]
    S.ledger.append(e)


st.title("Phinis")
page = st.radio("Menu", ["My goal", *extras.PAGES], horizontal=True, label_visibility="collapsed")
st.divider()
if page != "My goal":
    extras.PAGES[page]()
    st.caption(NOTE)
    st.stop()

st.info(NOTE)
form, guide = st.columns([3, 2], gap="large")
with form:
    st.subheader("Your money tracker")
    text = st.text_input("Type your goal in one line (optional)",
                         placeholder="Bike costs 120000, I have 40000, 3000 a month, 24 months")
    if st.button("Fill the boxes for me"):
        found = parse_goal(text)
        limits = dict(price=(1000, 5000000), months=(6, 36), saved=(0, 5000000), monthly=(0, 500000))
        for k, (lo, hi) in limits.items():
            if isinstance(found.get(k), (int, float)):
                S[k] = int(min(max(found[k], lo), hi))
        st.caption("Please check the boxes below." if found else "I couldn’t read that. Fill the boxes below.")
    with st.container(border=True):
        st.markdown("**Step 1. What do you want to buy?**")
        a, b = st.columns(2)
        a.number_input("Price today (₹)", 1000, 5000000, step=1000, key="price")
        b.slider("Months until you buy", 6, 36, key="months")
        st.slider("Expected price rise each year (%)", 0, 15, key="infl")
    with st.container(border=True):
        st.markdown("**Step 2. What can you put in?**")
        a, b = st.columns(2)
        a.number_input("Already saved for this (₹)", 0, 5000000, step=1000, key="saved")
        b.number_input("You can add every month (₹)", 0, 500000, step=100, key="monthly")
    with st.container(border=True):
        st.markdown("**Step 3. How safe do you need to be?**")
        st.slider("Loss you can handle (0 none, 1 high)", 0.0, 1.0, key="risk")
        st.selectbox("Your income", ["Steady salary", "Changes month to month", "Uncertain"], key="stability")
        st.checkbox("I keep a separate emergency fund", key="emergency")
with guide:
    st.subheader("What each box means")
    for term, meaning in [
        ("Price today", "What the item costs if you buy it now."),
        ("Months until you buy", "Time left before you need the money."),
        ("Price rise", "Also called inflation. Things usually get costlier over time."),
        ("Already saved", "Money already set aside only for this goal."),
        ("Monthly amount", "What you can add each month without struggling."),
        ("Loss you can handle", "How much of a fall you could cope with. Choose low if unsure."),
        ("Your income", "Less steady income means less risk is taken."),
        ("Emergency fund", "Separate money for job loss or illness. Without it, Phinis uses no equity."),
        ("Equity", "Money in company shares. Can rise or fall sharply."),
        ("Debt fund", "Money lent to governments and companies. Usually steadier, not guaranteed."),
        ("Savings account", "Easy to withdraw, grows slowly.")]:
        st.markdown(f"**{term}:** {meaning}")

factor = {"Steady salary": 1.0, "Changes month to month": 0.5, "Uncertain": 0.0}[S.stability]
g = Goal(S.price, S.months, S.saved, S.monthly, S.infl / 100, S.risk * factor * S.emergency)
if S.get("goal") != g:
    S.goal, S.approved = g, None
need = required_sip(g.saved, g.target, g.months)
safe_end = simulate(replace(g, risk=0))[1][-1, 0]

st.subheader("Where you stand")
st.progress(min(g.saved / g.target, 1.0), text=f"Saved {rs(g.saved)} of {rs(g.target)}")
a, b, c = st.columns(3)
a.metric("Price on the day you buy", rs(g.target))
b.metric("You’ll have, without equity", rs(safe_end), f"{safe_end - g.target:,.0f}")
c.metric("Monthly amount needed", rs(need))

choose_tab, plan_tab, odds_tab, test_tab, log_tab = st.tabs(
    ["Choose your plan", "Phinis auto plan", "Chances", "What if", "My approvals"])
sip = S.approved or g.monthly
plan = replace(g, monthly=sip)
rows, hist, _ = simulate(plan)

with choose_tab:
    compare.render(g, log)

with plan_tab:
    if safe_end < g.target and not S.approved:
        st.warning(f"At {rs(g.monthly)} a month you may fall short. You can save {rs(need)} a month, "
                   "buy later, or choose a cheaper model. Taking more risk is not the fix.")
    f = rows[0]
    st.write(f"This month: savings {f['Savings']:.0%}, debt fund {f['Debt']:.0%}, "
             f"equity {f['Equity']:.0%}. You save {rs(sip)}.")
    new_sip = max(g.monthly, need)
    if st.button(f"Approve plan at {rs(new_sip)} a month"):
        S.approved = new_sip
        log(f"Approved {rs(new_sip)} a month towards {rs(g.target)}")
        st.rerun()
    fig = go.Figure([go.Scatter(x=[r["month"] for r in rows], y=[r[n] * 100 for r in rows],
                                name=n, stackgroup="a", line=dict(color=COL[n])) for n in COL])
    st.plotly_chart(fig.update_layout(title="Where your money sits", xaxis_title="Month from today",
                                      yaxis_title="Share of your money (%)"))
    st.info("**How to read this:** move left to right to go from now to your buying date. "
            "Each colour is a place your money is kept, and a thicker band means more money there. "
            "The bands always add up to 100%. Near the end, money moves to safer places.")

with odds_tab:
    mine = simulate(plan, paths=3000)[1]
    risky = simulate(plan, paths=3000, all_equity=True)[1]
    st.info("**How to read this:** both sides save the same amount. The left follows Phinis; "
            "the right puts everything in equity.\n\n"
            "**Chance of reaching:** out of 100 possible futures, how many reach your target.\n\n"
            "**Bad case:** only about 5 in 100 futures end with less than this.")
    for col, name, h in zip(st.columns(2), ["Phinis plan", "Everything in equity"], [mine, risky]):
        col.metric(f"{name}: chance of reaching", f"{(h[-1] >= g.target).mean():.0%}")
        col.metric(f"{name}: bad case (1 in 20)", rs(np.percentile(h[-1], 5)))
    st.write(f"Your target is **{rs(g.target)}**. In the bad case, Phinis is short by "
             f"**{rs(max(g.target - np.percentile(mine[-1], 5), 0))}** and all equity is short by "
             f"**{rs(max(g.target - np.percentile(risky[-1], 5), 0))}**. "
             "Look at how much you miss by, not only how often.")
    st.caption("Based on 3,000 imagined futures: equity averages 10% a year and swings 18%.")

with test_tab:
    name = st.selectbox("What if this happens?", list(SHOCKS))
    m = min(SHOCKS[name], g.months - 2)
    r2, h2, target = simulate(plan, name, m)
    d = m + 1 if name.startswith("Job") else m
    now, left, rate, pay = h2[d, 0], g.months - d, r2[d - 1]["debt_rate"], r2[d - 1]["sip"]
    eq = float(weights(np.array([now]), pay, target, left, rate, g.risk)[2][0])
    before = r2[d - 1]["Equity"]
    ask = required_sip(now, target, left, rate)
    if now >= target / (1 + mrate(rate)) ** left:
        verdict = "Lock the goal in the debt fund"
    elif h2[-1, 0] < target:
        verdict = f"Add more: {rs(ask)} a month"
    elif abs(eq - before) > 0.05:
        verdict = f"Move equity to {eq:.0%}"
    else:
        verdict = "Hold. Change nothing"
    st.subheader(verdict)
    st.write(f"At month {m}, you would have {rs(now)}. Equity {before:.0%} → {eq:.0%}. "
             f"Likely finish {rs(h2[-1, 0])} against {rs(target)}.")
    a, b = st.columns(2)
    if a.button("Approve"):
        log(f"{name}: approved '{verdict}'")
        st.success("Recorded. No money is moved.")
    if b.button("Not now"):
        log(f"{name}: declined '{verdict}'")
        st.info("Recorded. Your plan stays the same.")
    fig = go.Figure()
    fig.add_scatter(y=hist[:, 0], name="Your plan")
    fig.add_scatter(y=h2[:, 0], name="If this happens")
    fig.add_hline(y=target, annotation_text="Target")
    st.plotly_chart(fig.update_layout(title="Your savings over time", xaxis_title="Month from today",
                                      yaxis_title="Money you have (₹)"))
    st.info("**How to read this:** 'Your plan' is the expected growth if nothing unusual happens. "
            "'If this happens' shows the event you picked. The flat 'Target' line is the amount you need. "
            "If a savings line ends at or above it, you can buy on time. "
            "If the two savings lines overlap, the event barely changes your money, "
            "though it may change the target.")

with log_tab:
    if S.ledger:
        st.dataframe(S.ledger)
    else:
        st.write("Nothing approved yet.")
