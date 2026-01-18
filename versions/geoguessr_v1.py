import streamlit as st
import pandas as pd
import os

# CONFIG
BASE_PATH = r"/Users/floranlechauve/Desktop/Geoguessr"
IMAGE_FOLDER = os.path.join(BASE_PATH, "images_geoguessr")
METADATA_FILE = os.path.join(BASE_PATH, "Metadata_geoguessr.xlsx")

# Load metadata
df = pd.read_excel(METADATA_FILE)

# Page config
st.set_page_config(page_title="GeoGuessr Meta Encyclopedia", layout="wide")
st.title("🌍 GeoGuessr Meta Encyclopedia")
st.markdown("Quickly search and browse visual metas from your personal encyclopedia.")

# Search bar
search_term = st.text_input("🔎 Search (comment, country, category, subcategory)", "")

# Sidebar filters
st.sidebar.header("📁 Filters")
category = st.sidebar.selectbox("Category", ["All"] + sorted(df["meta"].dropna().unique()))
subcategory = st.sidebar.selectbox("Subcategory", ["All"] + sorted(df["categorie"].dropna().unique()))
continent = st.sidebar.selectbox("Continent", ["All"] + sorted(df["continent"].dropna().unique()))
country = st.sidebar.selectbox("Country", ["All"] + sorted(df["country"].dropna().unique()))

# Apply filters
filtered = df.copy()
if category != "All":
    filtered = filtered[filtered["meta"] == category]
if subcategory != "All":
    filtered = filtered[filtered["categorie"] == subcategory]
if continent != "All":
    filtered = filtered[filtered["continent"] == continent]
if country != "All":
    filtered = filtered[filtered["country"] == country]

# Apply search
if search_term.strip():
    filtered = filtered[
        filtered.apply(lambda row: search_term.lower() in str(row["comment"]).lower()
                       or search_term.lower() in str(row["country"]).lower()
                       or search_term.lower() in str(row["categorie"]).lower()
                       or search_term.lower() in str(row["meta"]).lower(), axis=1)
    ]

# Display results
st.markdown(f"### 🔍 {len(filtered)} results found")

for _, row in filtered.iterrows():
    img_path = os.path.join(IMAGE_FOLDER, row["image"])
    cols = st.columns([1, 2])

    with cols[0]:
        if os.path.exists(img_path):
            st.image(img_path, use_container_width=True)
        else:
            st.warning(f"Image not found: {row['image']}")

    with cols[1]:
        st.markdown(f"**Country:** {row['country']}")
        st.markdown(f"**Continent:** {row['continent']}")
        st.markdown(f"**Category:** {row['meta']}")
        st.markdown(f"**Subcategory:** {row['categorie']}")
        st.markdown("---")
        st.markdown(str(row["comment"]), unsafe_allow_html=True)
        st.markdown(" ")

st.markdown("---")
st.caption("Made for GeoGuessr training • Streamlit-powered")
