"""Learn, Markets, News reels and Community pages. Sample data until V1 adds API keys."""
import json, re, time, urllib.request
import streamlit as st

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:wght@600&family=Public+Sans:wght@400;600&display=swap');
html, body, p, li, label, button, input, textarea {font-family:'Public Sans',sans-serif;}
h1,h2,h3 {font-family:'Source Serif 4',serif !important;}
h1 {border-bottom:3px solid #B8860B; padding-bottom:.3rem;}
[data-testid="stMetric"] {border-top:2px solid #0B2545; padding-top:.6rem;}
</style>"""


def style():
    st.markdown(CSS, unsafe_allow_html=True)


def feed(name, sample):
    """V1: set NAME_URL (with your key) in Secrets; it must return JSON shaped like the sample."""
    try:
        with urllib.request.urlopen(st.secrets[f"{name}_URL"], timeout=5) as r:
            return json.load(r), True
    except Exception:
        return sample, False


LESSONS = {
    "1. Emergency fund first": "Keep 3 to 6 months of expenses aside for job loss or illness. Do this before investing for a goal.",
    "2. Why prices matter": "Inflation means things get costlier. At 5% a year, a ₹1,20,000 bike costs ₹1,32,300 after two years.",
    "3. Savings account": "Easy to take out any time and low in risk, but it grows slowly.",
    "4. FD and RD": "You lock money with a bank at a fixed rate. FD is one lump sum, RD is monthly. Breaking early can cost you.",
    "5. Debt fund": "A fund that lends to governments and companies. Usually steadier than shares, but returns are not guaranteed.",
    "6. Equity fund": "A fund that buys company shares. It can grow more, and it can also fall sharply just when you need the money.",
    "7. SIP": "A fixed amount invested every month automatically. It builds the habit. It does not remove risk.",
    "8. Compounding": "Your returns earn returns. ₹100 at 7% becomes ₹107, then about ₹114.50.",
    "9. Gold": "Its price swings too. It is not a safe place for money you need on a fixed date.",
    "10. Spot a bad tip": "Be wary of 'guaranteed returns', 'act today' and paid groups. Check advisers on the SEBI website.",
}


def learn():
    st.title("Learn money basics")
    st.write("Short lessons in plain language. Open one at a time.")
    for title, body in LESSONS.items():
        with st.expander(title):
            st.write(body)
    st.subheader("Someone told you to…")
    tip = st.radio("Pick one", ["Move everything to equity", "Exit now, the market is falling"])
    if tip.startswith("Move"):
        st.info("Ask: what if it falls 20% just before your date? For a near goal, a big fall may not recover in time.")
    else:
        st.info("First check how much of your goal money is in equity and when you need it. "
                "Selling in panic locks in a loss. Money needed soon should already be in safer options.")


def markets():
    st.title("Markets, explained")
    data, live = feed("MARKET", [
        {"name": "Nifty 50 (large companies)", "value": "25,000", "change": 0.4},
        {"name": "Sensex (30 big companies)", "value": "82,000", "change": 0.3},
        {"name": "Gold, 10 g", "value": "₹1,00,000", "change": -0.2}])
    if not live:
        st.warning("Sample numbers for the demo. These are not real prices.")
    for col, x in zip(st.columns(len(data)), data):
        col.metric(x["name"], x["value"], f"{x['change']}%")
    st.caption("An index is the average movement of a group of shares. Green means up, red means down.")
    st.subheader("What Phinis watches")
    st.table([
        {"Signal": "Share market falls or rises", "Why you care": "Changes equity value", "Phinis response": "Recheck your safety cushion"},
        {"Signal": "Prices (inflation)", "Why you care": "Your goal gets costlier", "Phinis response": "Recalculate the monthly amount"},
        {"Signal": "RBI repo rate", "Why you care": "Can change FD and debt returns", "Phinis response": "Recalculate the projection"},
        {"Signal": "Tax on your goal item (GST)", "Why you care": "Changes the price", "Phinis response": "Update the target"}])


def reels():
    st.title("News in short")
    news, live = feed("NEWS", [
        {"title": "RBI lowers the repo rate", "what": "Borrowing may get cheaper.", "you": "New FD rates may dip. Recheck your plan."},
        {"title": "Markets fall sharply in a day", "what": "Share prices drop.", "you": "If your goal is near, check how much is in equity."},
        {"title": "Vehicle prices are revised", "what": "Makers change list prices.", "you": "Update your target price."}])
    if not live:
        st.warning("Made-up example stories to show how reels work. This is not current news.")
    play = st.toggle("Auto-play")

    @st.fragment(run_every=2 if play else None)
    def card():
        S = st.session_state
        S.setdefault("reel", 0)
        S.setdefault("tick", time.time())
        if play and time.time() - S.tick > 6:
            S.reel, S.tick = S.reel + 1, time.time()
        a, b = st.columns(2)
        if a.button("Previous"):
            S.reel, S.tick = S.reel - 1, time.time()
        if b.button("Next"):
            S.reel, S.tick = S.reel + 1, time.time()
        i = S.reel % len(news)
        with st.container(border=True, height=330):
            st.caption(f"Story {i + 1} of {len(news)}")
            st.header(news[i]["title"])
            st.write("**What happened:** " + news[i]["what"])
            st.write("**What it means for you:** " + news[i]["you"])

    card()


@st.cache_resource
def board():
    """Shared by all visitors until the app restarts. V1 needs a database and login."""
    return [{"name": "Sample member", "text": "I named my RD 'Laptop fund' so I don't touch it."}]


def community():
    st.title("Community")
    st.write("Share goals and habits. No stock or fund tips, and no phone numbers.")
    with st.form("post", clear_on_submit=True):
        name = st.text_input("Nickname", max_chars=20)
        text = st.text_area("Your question or win", max_chars=300)
        if st.form_submit_button("Post") and name.strip() and text.strip():
            if re.search(r"guarantee|multibagger|telegram|whatsapp|http|www\.|\d{10}", f"{name} {text}", re.I):
                st.error("Not posted. Remove tips, links or contact details.")
            else:
                board().append({"name": name, "text": text})
    for p in reversed(board()[-30:]):
        with st.container(border=True):
            st.text(f"{p['name']}\n{p['text']}")


PAGES = {"Learn": learn, "Markets": markets, "News reels": reels, "Community": community}
