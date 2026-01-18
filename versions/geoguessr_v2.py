import streamlit as st
import pandas as pd
import os
import math

# CONFIG
BASE_PATH = "/Users/floranlechauve/Desktop/Geoguessr"
IMAGE_FOLDER = os.path.join(BASE_PATH, "images_geoguessr")
METADATA_FILE = os.path.join(BASE_PATH, "Metadata_geoguessr.xlsx")

# Load metadata
df = pd.read_excel(METADATA_FILE)

# Page config
st.set_page_config(page_title="GeoGuessr Meta Encyclopedia", layout="wide")
st.title("🌍 GeoGuessr Meta Encyclopedia")
st.markdown("Browse your GeoGuessr metas in a compact grid.")

# 🔧 Hide the fullscreen icon on images
st.markdown("""
    <style>
    button[title="View fullscreen"] {
        display: none;
    }
    </style>
""", unsafe_allow_html=True)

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

# Grid display: 3 per row
cols_per_row = 3
rows = math.ceil(len(filtered) / cols_per_row)

for i in range(rows):
    cols = st.columns(cols_per_row)
    for j in range(cols_per_row):
        idx = i * cols_per_row + j
        if idx >= len(filtered):
            break
        row = filtered.iloc[idx]
        img_path = os.path.join(IMAGE_FOLDER, row["image"])

        with cols[j]:
            if os.path.exists(img_path):
                st.image(img_path, use_container_width=True)
            else:
                st.warning(f"Image not found: {row['image']}")

            # Minimal meta info
            st.markdown(f"**{row['country']}** • *{row['categorie']}*")

            # Expand for comment
            with st.expander("📝 View comment"):
                st.markdown(str(row["comment"]), unsafe_allow_html=True)
