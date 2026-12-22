import os
import random
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

try:
    from groq import Groq
except ImportError:
    Groq = None

# --------------------------- PAGE + THEME ---------------------------
st.set_page_config(page_title="Outfit Muse | AI Style Studio", page_icon="🪷", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');
html, body, [class*="css"] {font-family:'DM Sans',sans-serif;}
.stApp {background:linear-gradient(145deg,#fffaf8 0%,#f8f0f2 52%,#f4f1ed 100%);}
h1,h2,h3 {font-family:'Playfair Display',serif!important;color:#503642;}
.hero {padding:30px 34px;border-radius:24px;background:linear-gradient(115deg,#5c3d4b,#9b687a);color:white;margin:4px 0 22px 0;}
.hero h1 {color:white!important;font-size:42px!important;margin:0;}
.hero p {color:#f8eaf0;font-size:16px;margin:8px 0 0 0;}
.eyebrow {letter-spacing:2px;text-transform:uppercase;font-size:11px;font-weight:700;color:#f4cbd8;}
.small-muted {color:#806d75;font-size:13px;}
.pill {display:inline-block;background:#f3e4e9;color:#714b5b;border-radius:30px;padding:5px 10px;font-size:12px;margin:2px;}
div.stButton>button {border-radius:12px;border:1px solid #c69aaa;font-weight:600;}
div.stButton>button[kind="primary"] {background:#704b5b;color:white;border:0;}
[data-testid="stMetric"] {background:#fff;border:1px solid #f0e2e7;padding:13px;border-radius:16px;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:18px!important;border-color:#ead9df!important;background:rgba(255,255,255,.76);}
section[data-testid="stSidebar"] {background:#fbf4f5;}
</style>
""", unsafe_allow_html=True)

ROOT = Path(__file__).parent
DATA_FILE = ROOT / "dataset.csv"
DB_FILE = ROOT / "outfit_muse.db"

# --------------------------- DATA + DATABASE ---------------------------
@st.cache_data
def load_outfits():
    data = pd.read_csv(DATA_FILE)
    data["price"] = pd.to_numeric(data["price"], errors="coerce").fillna(0).astype(int)
    return data

df = load_outfits()

def db():
    with sqlite3.connect(DB_FILE) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS favourites(
            outfit_id INTEGER PRIMARY KEY, outfit_name TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS feedback(
            id INTEGER PRIMARY KEY AUTOINCREMENT, outfit_id INTEGER, reaction TEXT)""")

def favourites():
    with sqlite3.connect(DB_FILE) as con:
        return {r[0] for r in con.execute("SELECT outfit_id FROM favourites").fetchall()}

def toggle_favourite(row):
    with sqlite3.connect(DB_FILE) as con:
        exists = con.execute("SELECT 1 FROM favourites WHERE outfit_id=?", (int(row["id"]),)).fetchone()
        if exists:
            con.execute("DELETE FROM favourites WHERE outfit_id=?", (int(row["id"]),))
            return False
        con.execute("INSERT INTO favourites(outfit_id,outfit_name) VALUES(?,?)",
                    (int(row["id"]), str(row["name"])))
        return True

def react(outfit_id, reaction):
    with sqlite3.connect(DB_FILE) as con:
        con.execute("INSERT INTO feedback(outfit_id,reaction) VALUES(?,?)",
                    (int(outfit_id), reaction))

db()

# --------------------------- HELPERS ---------------------------
WEATHER = ["Sunny", "Hot", "Warm", "Humid", "Cloudy", "Rainy", "Windy", "Cool", "Cold", "Snowy"]
CATEGORIES = ["Any", "Everyday", "University", "Workwear", "Party", "Formal", "Travel", "Athleisure"]
CLOTHING = ["Any", "Abaya", "Co-ord set", "Dress", "Kurta set", "Maxi skirt", "Pants outfit", "Shalwar kameez", "Tunic"]
SHOES = ["Any", "Sneakers", "Flats", "Loafers", "Sandals", "Heels", "Boots", "Traditional khussa"]
COUNTRIES = ["Any"] + sorted(df["country"].dropna().unique().tolist())
STYLES = ["Any"] + sorted(df["style"].dropna().unique().tolist())
MOODS = ["Any", "Comfortable", "Confident", "Elegant", "Relaxed", "Creative", "Festive", "Minimal"]
SEASONS = ["Any", "Spring", "Summer", "Autumn", "Winter"]

def image_for(row):
    return str(row.get("image_url", ""))

def render_outfit(row, index, show_actions=True):
    left, right = st.columns([1, 1.35], gap="medium")
    with left:
        url = image_for(row)
        if url and url.startswith("http"):
            st.image(url, use_container_width=True)
        else:
            st.markdown("### 🪷 Outfit inspiration")
    with right:
        st.markdown(f"### {row['name']}")
        st.caption(f"{row['country']} inspiration · {row['style']} · {row['season']}")
        st.write(row["description"])
        st.markdown(f"**Clothing:** {row['clothing']}  ·  **Shoes:** {row['shoes']}")
        st.markdown(f"**Occasion:** {row['occasion']}  ·  **Weather:** {row['weather']}")
        st.markdown(f"**Estimated budget:** PKR {int(row['price']):,}")
        st.markdown(f"**Finishing touches:** {row['accessories']}")
        if show_actions:
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("♡ Save", key=f"fav_{row['id']}_{index}"):
                    added = toggle_favourite(row)
                    st.toast("Added to favourites!" if added else "Removed from favourites.")
                    st.rerun()
            with c2:
                if st.button("👍 Like", key=f"like_{row['id']}_{index}"):
                    react(row["id"], "like")
                    st.toast("Thanks! Your style feedback is saved.")
            with c3:
                if st.button("👎 Not for me", key=f"dislike_{row['id']}_{index}"):
                    react(row["id"], "dislike")
                    st.toast("Feedback saved.")
    st.divider()

def score_results(data, style, mood, weather, season, clothing, shoes):
    data = data.copy()
    data["match_score"] = 0
    checks = [("style", style), ("mood", mood), ("weather", weather),
              ("season", season), ("clothing", clothing), ("shoes", shoes)]
    for col, val in checks:
        if val != "Any":
            data.loc[data[col].astype(str).str.casefold() == val.casefold(), "match_score"] += 2
    return data.sort_values(["match_score", "price"], ascending=[False, True])

def groq_key():
    try:
        return st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY", ""))
    except Exception:
        return os.getenv("GROQ_API_KEY", "")

def ask_ai(prompt, context):
    key = groq_key()
    if not key:
        return None, "Add GROQ_API_KEY to .streamlit/secrets.toml to enable the AI stylist."
    if Groq is None:
        return None, "Groq package is not installed. Run: python -m pip install groq"
    try:
        client = Groq(api_key=key)
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role":"system","content":"You are Outfit Muse, a friendly modest-fashion stylist. Give practical, respectful outfit ideas. Never judge body shape or appearance. Respect the user's coverage preferences and budget. Do not claim trends are live or verified."},
                {"role":"user","content":f"{context}\n\nUser request: {prompt}"}
            ],
            temperature=0.7,
            max_tokens=2000
        )
        return response.choices[0].message.content, None
    except Exception as exc:
        return None, f"AI request could not be completed: {exc}"

# --------------------------- HEADER ---------------------------
st.markdown("""
<div class="hero">
  <div class="eyebrow">YOUR PERSONAL STYLE COMPANION</div>
  <h1>Outfit Muse 🪷</h1>
  <p>Discover looks, mix your pieces, and let your style tell your story.</p>
</div>
""", unsafe_allow_html=True)

fav_ids = favourites()
m1, m2, m3, m4 = st.columns(4)
m1.metric("Outfit ideas", f"{len(df)}+")
m2.metric("Countries", df["country"].nunique())
m3.metric("Style moods", df["mood"].nunique())
m4.metric("Saved looks", len(fav_ids))

pages = st.tabs(["✨ Discover", "🧵 Outfit Builder", "🌍 Country Edit", "🤖 AI Stylist", "🎲 Style Play", "♡ Favourites"])

# --------------------------- DISCOVER ---------------------------
with pages[0]:
    st.subheader("Find a look that feels like you")
    st.caption("Choose your preferences, then press Apply filters. Every selected filter affects the results.")
    with st.form("filter_form"):
        x1, x2, x3 = st.columns(3)
        with x1:
            country = st.selectbox("Country inspiration", COUNTRIES)
            style = st.selectbox("Style aesthetic", STYLES)
            occasion = st.selectbox("Where are you going?", ["Any"] + sorted(df["occasion"].unique()))
        with x2:
            weather = st.selectbox("Weather", ["Any"] + WEATHER)
            season = st.selectbox("Season", SEASONS)
            mood = st.selectbox("Your mood", MOODS)
        with x3:
            clothing = st.selectbox("Outfit type", CLOTHING)
            shoes = st.selectbox("Shoes", SHOES)
            modest = st.selectbox("Coverage preference", ["Any coverage", "Prefer modest / covered"])
        p1, p2 = st.columns(2)
        with p1:
            min_price, max_price = st.slider("Budget range (PKR)", 1000, 50000, (2000, 18000), step=500)
        with p2:
            count = st.slider("How many ideas?", 2, 12, 6)
        submitted = st.form_submit_button("✨ Apply filters", type="primary", use_container_width=True)

    if submitted:
        # Budget and coverage are strict; the other choices rank the results
        results = df[(df["price"] >= min_price) & (df["price"] <= max_price)].copy()
        if modest == "Prefer modest / covered":
            results = results[results["modest"].astype(str).str.lower().isin(["true", "1", "yes"])]
        choices = [("occasion", occasion, 4), ("country", country, 3), ("clothing", clothing, 3),
                   ("weather", weather, 2), ("season", season, 2), ("style", style, 2),
                   ("mood", mood, 2), ("shoes", shoes, 1)]
        results["match_score"] = 0
        exact = pd.Series(True, index=results.index)
        for col, val, weight in choices:
            if val != "Any":
                same = results[col].astype(str).str.casefold() == val.casefold()
                results.loc[same, "match_score"] += weight
                exact &= same
        if exact.any():
            results, is_exact = results[exact], True
        else:
            is_exact = False
        results = results.sort_values(["match_score", "price"], ascending=[False, True])
        st.session_state["filtered_results"] = results.head(count)
        st.session_state["exact_match"] = is_exact
        st.session_state["active_filters"] = True

    if st.session_state.get("active_filters"):
        results = st.session_state.get("filtered_results", pd.DataFrame())
        if results.empty:
            st.warning("No outfits fit this budget and coverage choice. Try widening your budget.")
        else:
            if st.session_state.get("exact_match"):
                st.success(f"{len(results)} matching look(s) found.")
            else:
                st.info(f"No exact match, so here are the {len(results)} closest look(s).")
            for i, (_, row) in enumerate(results.iterrows()):
                with st.container(border=True):
                    render_outfit(row, i)
    else:
        st.markdown("#### Trending style directions to explore")
        st.caption("Editorial inspiration themes, not live sales or real-time trend rankings.")
        trend_cols = st.columns(3)
        trends = [
            ("Soft neutrals", "Cream, taupe and warm beige layers.", "https://images.unsplash.com/photo-1483985988355-763728e1935b?w=900"),
            ("Modern traditional", "Classic silhouettes with fresh details.", "https://images.unsplash.com/photo-1539109136881-3be0616acf4b?w=900"),
            ("Relaxed layering", "Long outer layers and comfortable separates.", "https://images.unsplash.com/photo-1490481651871-ab68de25d43d?w=900"),
        ]
        for col, (title, desc, url) in zip(trend_cols, trends):
            with col:
                st.image(url, use_container_width=True)
                st.markdown(f"**{title}**")
                st.caption(desc)

# --------------------------- OUTFIT BUILDER ---------------------------
with pages[1]:
    st.subheader("Build a complete look")
    st.write("Mix clothing, shoes and accessories into a coordinated outfit idea.")
    b1, b2, b3 = st.columns(3)
    with b1:
        builder_country = st.selectbox("Inspiration", COUNTRIES, key="builder_country")
        builder_clothes = st.selectbox("Main clothing", CLOTHING[1:], key="builder_clothes")
    with b2:
        builder_shoes = st.selectbox("Shoes", SHOES[1:], key="builder_shoes")
        builder_color = st.selectbox("Colour mood", ["Soft neutrals", "Earth tones", "Pastels", "Monochrome", "Jewel tones"], key="builder_color")
    with b3:
        builder_bag = st.selectbox("Bag / accessory", ["Tote bag", "Crossbody bag", "Structured handbag", "Mini shoulder bag", "No bag"], key="builder_bag")
        builder_budget = st.select_slider("Budget", options=[3000,5000,8000,12000,18000,25000,35000], value=12000, format_func=lambda x:f"PKR {x:,}")
    if st.button("🪄 Create my outfit", type="primary"):
        st.session_state["built_look"] = {
            "country": builder_country, "clothing": builder_clothes, "shoes": builder_shoes,
            "colour": builder_color, "bag": builder_bag, "budget": builder_budget
        }
    if "built_look" in st.session_state:
        look = st.session_state["built_look"]
        st.success("Your outfit combination is ready!")
        st.markdown(f"### {look['colour']} · {look['clothing']}")
        st.write(f"**Country inspiration:** {look['country']}  |  **Shoes:** {look['shoes']}")
        st.write(f"**Bag:** {look['bag']}  |  **Budget limit:** PKR {look['budget']:,}")
        st.image("https://images.unsplash.com/photo-1490481651871-ab68de25d43d?w=1200", use_container_width=True)
        if st.button("🔀 Shuffle colour mood"):
            st.session_state["built_look"]["colour"] = random.choice(["Soft neutrals","Earth tones","Pastels","Monochrome","Jewel tones"])
            st.rerun()

# --------------------------- COUNTRY EDIT ---------------------------
with pages[2]:
    st.subheader("The Country Edit")
    st.caption("A small inspiration guide to outfit aesthetics from different places. These are style ideas, not claims about every person's fashion.")
    trend_country = st.selectbox("Choose a country", sorted(df["country"].unique()), key="country_edit")
    country_df = df[df["country"] == trend_country]
    st.markdown(f"### Style inspiration from {trend_country}")
    st.write(f"Explore {len(country_df)} outfit ideas in this collection.")
    for i, (_, row) in enumerate(country_df.head(8).iterrows()):
        with st.container(border=True):
            render_outfit(row, f"country_{i}")

# --------------------------- AI STYLIST ---------------------------
with pages[3]:
    st.subheader("Ask your AI stylist")
    st.write("Describe an event, your preferred coverage, colours or clothes you already own.")
    with st.form("ai_form"):
        ai_prompt = st.text_area("What would you like help styling?", placeholder="Example: I need a comfortable modest university outfit for warm weather under PKR 6,000.")
        ai_country = st.selectbox("Country inspiration", COUNTRIES, key="ai_country")
        ai_budget = st.number_input("Maximum budget (PKR)", min_value=1000, max_value=100000, value=8000, step=500)
        ai_submit = st.form_submit_button("🤖 Ask Outfit Muse", type="primary")
    if ai_submit:
        if not ai_prompt.strip():
            st.warning("Please write what kind of outfit you need.")
        else:
            with st.spinner("Your stylist is thinking..."):
                answer, error = ask_ai(ai_prompt, f"Country inspiration: {ai_country}. Maximum budget: PKR {ai_budget:,}.")
            if error: st.warning(error)
            if answer: st.markdown(answer)
    with st.expander("How to enable the AI stylist"):
        st.write("Add your own Groq API key to `.streamlit/secrets.toml`. Never paste your API key into this chat or publish it on GitHub.")
        st.code('GROQ_API_KEY = "paste-your-own-key-here"', language="toml")

# --------------------------- STYLE PLAY ---------------------------
with pages[4]:
    st.subheader("Style Play 🎲")
    st.write("A quick style game. Pick your vibe and discover a matching outfit.")
    q1, q2 = st.columns(2)
    with q1:
        vibe = st.radio("Pick your style mood", ["Soft & elegant", "Comfy & casual", "Bold & creative", "Classic & polished"])
        plans = st.radio("Your plan today", ["University / study", "Friends / outing", "Family event", "Travel day"])
    with q2:
        colour_vibe = st.selectbox("Choose a colour palette", ["Pastels", "Neutrals", "Earth tones", "Monochrome", "Bright colours"])
        footwear_vibe = st.selectbox("Your shoe mood", SHOES[1:])
    if st.button("🎯 Reveal my style match", type="primary"):
        style_map = {"Soft & elegant":"Elegant", "Comfy & casual":"Casual", "Bold & creative":"Creative", "Classic & polished":"Classic"}
        occ_map = {"University / study":"University", "Friends / outing":"Daily", "Family event":"Party", "Travel day":"Travel"}
        candidates = df.copy()
        if style_map[vibe] in candidates["style"].values:
            candidates = candidates[candidates["style"] == style_map[vibe]]
        if occ_map[plans] in candidates["occasion"].values:
            candidates = candidates[candidates["occasion"] == occ_map[plans]]
        if candidates.empty: candidates = df
        pick = candidates.sample(1).iloc[0]
        st.session_state["game_pick"] = pick.to_dict()
        st.success(f"Your style direction: {vibe} · {colour_vibe} · {footwear_vibe}")
    if "game_pick" in st.session_state:
        pick = pd.Series(st.session_state["game_pick"])
        with st.container(border=True):
            render_outfit(pick, "game")

# --------------------------- FAVOURITES ---------------------------
with pages[5]:
    st.subheader("Your favourite looks ♡")
    saved = favourites()
    saved_df = df[df["id"].isin(saved)]
    if saved_df.empty:
        st.info("No saved looks yet. Go to Discover and tap ♡ Save on an outfit you like.")
    else:
        st.caption(f"You have saved {len(saved_df)} look(s).")
        for i, (_, row) in enumerate(saved_df.iterrows()):
            with st.container(border=True):
                render_outfit(row, f"saved_{i}")
