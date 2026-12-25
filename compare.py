"""Visible, editable comparison of ways to split goal money."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

rs = lambda x: f"₹{x:,.0f}"
NAMES = ["Savings account", "Bank RD/FD", "Debt fund", "Equity fund"]
CHOICES = {"Savings only": (100, 0, 0, 0), "Bank RD/FD": (0, 100, 0, 0), "Debt fund": (0, 0, 100, 0),
           "Mostly debt, some equity": (0, 0, 80, 20), "Half and half": (0, 0, 50, 50),
           "All equity": (0, 0, 0, 100)}


def futures(g, mix, rates, swing, protect, n=3000):
    """Final money = A + monthly amount x B, worked out for each imagined future."""
    rng = np.random.default_rng(7)
    A, B = np.full(n, float(g.saved)), np.zeros(n)
    fixed = [(1 + r) ** (1 / 12) - 1 for r in rates[:3]]
    for m in range(g.months):
        s, r, d, e = [x / 100 for x in mix]
        if protect and g.months - m <= 6:
            d, e = d + e, 0
        eq = np.exp(rng.normal(np.log(1 + rates[3]) / 12 - swing**2 / 24, swing / 12**0.5, n))
        grow = s * (1 + fixed[0]) + r * (1 + fixed[1]) + d * (1 + fixed[2]) + e * eq
        A, B = A * grow, B * grow + 1
    return A, B


def render(g, log):
    st.write("Each row is a different way to keep the same money. Change anything below.")
    with st.expander("Assumed yearly returns (you can change these)"):
        rates = [st.slider(f"{n} (%)", 0.0, 20.0, v) / 100 for n, v in zip(NAMES, [3.0, 6.5, 7.0, 10.0])]
        swing = st.slider("How much equity swings (%)", 5, 35, 18) / 100
    protect = st.checkbox("Move equity into debt for the last 6 months", value=True)
    sure = st.slider("How sure do you want to be of reaching the goal? (%)", 50, 95, 90)
    with st.expander("Make your own mix"):
        s = st.slider("Savings account share (%)", 0, 100, 0, 5)
        r = st.slider("RD/FD share (%)", 0, 100, 0, 5)
        e = st.slider("Equity share (%)", 0, 100, 10, 5)
    choices = dict(CHOICES)
    if s + r + e <= 100:
        choices["My own mix"] = (s, r, 100 - s - r - e, e)
        st.caption(f"Your own mix puts the remaining {100 - s - r - e}% in a debt fund.")
    else:
        st.error("Your own mix is over 100%. Lower one of the shares.")

    table, result = [], {}
    for name, mix in choices.items():
        A, B = futures(g, mix, rates, swing, protect)
        end = A + g.monthly * B
        need = float(np.ceil(np.quantile(np.maximum(g.target - A, 0) / B, sure / 100) / 50) * 50)
        result[name] = dict(mix=mix, A=A, B=B, need=need, mid=np.median(end), low=np.percentile(end, 5))
        risk = "High" if mix[3] > 25 else "Medium" if mix[3] else "Low"
        table.append({"Choice": name, "Risk": risk, "Likely finish": rs(np.median(end)),
                      "Bad case": rs(np.percentile(end, 5)), "Chance": f"{(end >= g.target).mean():.0%}",
                      f"Monthly for {sure}% sure": rs(need)})
    st.markdown(f"**If you add {rs(g.monthly)} a month, aiming for {rs(g.target)}:**")
    st.dataframe(table, hide_index=True)
    st.caption("Risk means how far equity can move your result. Savings, RD/FD and debt are treated as "
               "steady here; in real life rates change and debt funds can dip. Taxes and fees are ignored.")

    fig = go.Figure([go.Bar(x=list(result), y=[v["mid"] for v in result.values()], name="Likely finish"),
                     go.Bar(x=list(result), y=[v["low"] for v in result.values()], name="Bad case")])
    fig.add_hline(y=g.target, annotation_text="Target")
    st.plotly_chart(fig.update_layout(barmode="group", yaxis_title="Money at the end (₹)"))
    st.info("**How to read this:** taller bars mean more money. A bar that reaches the Target line is enough. "
            "A big gap between the two bars of a choice means its result is less certain.")

    allowed = [n for n, mix in choices.items() if mix[3] <= g.risk * 60]
    best = min(allowed, key=lambda n: result[n]["need"])
    st.success(f"**Suggested starting point: {best}.** Of the choices within your risk limit "
               f"(equity up to {g.risk * 60:.0f}%), it needs the smallest monthly amount "
               f"({rs(result[best]['need'])}) to be {sure}% sure. Not an approved recommendation.")

    st.subheader("Build your plan")
    pick = st.selectbox("Choose a mix", list(choices), index=list(choices).index(best))
    v = result[pick]
    amount = st.number_input("Monthly amount (₹)", 0, 10_000_000, int(max(v["need"], g.monthly)), 100)
    end = v["A"] + amount * v["B"]
    parts = [(n, p) for n, p in zip(NAMES, v["mix"]) if p]
    st.markdown("**Every month:** " + ", ".join(f"{rs(amount * p / 100)} in {n}" for n, p in parts))
    st.markdown(f"**Money you already have ({rs(g.saved)}):** "
                + ", ".join(f"{rs(g.saved * p / 100)} in {n}" for n, p in parts))
    st.write(f"Likely finish {rs(np.median(end))}, bad case {rs(np.percentile(end, 5))}, "
             f"chance of reaching {(end >= g.target).mean():.0%}.")
    if v["mix"][3] > g.risk * 60:
        st.warning("This has more equity than your risk answers allow. A fall could delay your purchase.")
    st.markdown("**Your checklist**\n1. Set up the monthly transfer just after payday.\n"
                "2. Check the price and your balance every 3 months.\n"
                + (f"3. From month {max(g.months - 5, 1)}, move equity money into debt."
                   if protect and v["mix"][3] else "3. Keep this money only for this goal."))
    if st.button("Save this as my plan"):
        summary = f"{pick}: {rs(amount)} a month for {g.months} months"
        st.session_state.chosen = (g, summary)
        log(f"Chose plan - {summary}")
    chosen = st.session_state.get("chosen")
    if chosen and chosen[0] == g:
        st.write(f"**Saved plan:** {chosen[1]}. You can change it and save again. No money is moved.")
