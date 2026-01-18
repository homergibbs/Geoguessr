import streamlit as st
import sqlite3
import pandas as pd
import os
import uuid
import shutil
import base64


# === CONFIG ===
BASE_PATH = "/Users/floranlechauve/Desktop/Geoguessr"
DB_PATH = os.path.join(BASE_PATH, "geoguessr.db")
IMAGE_FOLDER = os.path.join(BASE_PATH, "images_geoguessr")

# === INIT ===
st.set_page_config(page_title="GeoGuessr Meta Encyclopedia", layout="wide")
st.title("🌍 GeoGuessr Meta Encyclopedia")

# === SQL HELPERS ===
def get_distinct(column):
    conn = sqlite3.connect(DB_PATH)
    result = pd.read_sql_query(f"""
        SELECT DISTINCT TRIM({column}) AS val
        FROM metas
        WHERE {column} IS NOT NULL AND TRIM({column}) != '' AND LOWER(TRIM({column})) != 'all'
    """, conn)
    conn.close()
    return sorted(set(result["val"]))

def get_filter_options(column):
    values = get_distinct(column)
    return ["— None —"] + values  # Just prepend it manually

def insert_meta(image_name, meta, cat, cont, country, comment):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO metas (image, meta, categorie, continent, country, comment)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (image_name, meta, cat, cont, country, comment))
    conn.commit()
    conn.close()
def delete_entry_by_id(entry_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM metas WHERE rowid = ?", (entry_id,))
    conn.commit()
    conn.close()

def get_base64_image(path):
    with open(path, "rb") as f:
        data = f.read()
    return base64.b64encode(data).decode()

def load_data():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM metas", conn)
    conn.close()
    return df

# === TABS ===
tab1, tab2, tab3 = st.tabs(["➕ Add Entry", "📂 Browse", "🛠️ Manage Database"])

# === TAB 1: ADD ENTRY ===
with tab1:
    st.header("➕ Add New Meta Entry")

    uploaded_file = st.file_uploader("Upload or drag an image", type=["png", "jpg", "jpeg"])

    if uploaded_file:
        st.markdown(f"📎 **Selected file:** `{uploaded_file.name}`")


    def dynamic_field(label, column):
        existing = get_distinct(column)
        options = ["➕ Create new", "— None —"] + existing
        default_index = 1  # always default to "— None —"

        choice = st.selectbox(label, options, index=default_index)

        if choice == "➕ Create new":
            return st.text_input(f"Enter new {label.lower()}").strip() or None
        elif choice == "— None —":
            return None
        else:
            return choice


    def dynamic_category_field(meta_value):
        if meta_value:
            conn = sqlite3.connect(DB_PATH)
            result = pd.read_sql_query("""
                SELECT DISTINCT categorie FROM metas
                WHERE meta = ? AND categorie IS NOT NULL
            """, conn, params=(meta_value,))
            conn.close()
            existing = sorted(result["categorie"].dropna().unique())
        else:
            existing = []

        options = ["➕ Create new", "— None —"] + existing
        default_index = 1  # always default to "— None —"

        choice = st.selectbox("Category", options, index=default_index)

        if choice == "➕ Create new":
            return st.text_input("Enter new category").strip() or None
        elif choice == "— None —":
            return None
        else:
            return choice

    col1, col2, col3 = st.columns(3)
    with col1:
        meta = dynamic_field("Meta", "meta")
    with col2:
        cat = dynamic_category_field(meta)
    with col3:
        cont = dynamic_field("Continent", "continent")
    col4, col5 = st.columns(2)
    with col4:
        country = dynamic_field("Country", "country")
    with col5:
        comment = st.text_area("Comment", height=100)

    if st.button("✅ Save Entry"):
        if uploaded_file:
            image_name = uploaded_file.name

            save_path = os.path.join(IMAGE_FOLDER, image_name)
            with open(save_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            insert_meta(
                image_name=image_name,
                meta=meta,
                cat=cat,
                cont=cont,
                country=country,
                comment=comment or None
            )
            st.success(f"✅ Entry added successfully as `{image_name}`")
        else:
            st.warning("⚠️ Please upload an image first.")


# === TAB 2: BROWSE ===
with tab2:
    st.header("📂 Browse Entries")

    df = load_data()

    # === Filters ===
    search_term = st.text_input("🔎 Search (comment, country, category, subcategory)", "")
    col1, col2, col3, col4 = st.columns(4)

    meta_filter = col1.selectbox("Filter by Meta", get_filter_options("meta"), index=0)
    cat_filter = col2.selectbox("Category", get_filter_options("categorie"), index=0)
    cont_filter = col3.selectbox("Continent", get_filter_options("continent"), index=0)
    country_filter = col4.selectbox("Country", get_filter_options("country"), index=0)

    # === Filter logic ===
    if meta_filter != "— None —":
        df = df[df["meta"] == meta_filter]
    if cat_filter != "— None —":
        df = df[df["categorie"] == cat_filter]
    if cont_filter != "— None —":
        df = df[df["continent"] == cont_filter]
    if country_filter != "— None —":
        df = df[df["country"] == country_filter]
    if search_term.strip():
        df = df[df.apply(lambda row: search_term.lower() in str(row["comment"]).lower()
                                     or search_term.lower() in str(row["country"]).lower()
                                     or search_term.lower() in str(row["categorie"]).lower()
                                     or search_term.lower() in str(row["meta"]).lower(), axis=1)]

    # === Display logic ===
    if meta_filter == "— None —" and not search_term.strip():
        st.info("🧭 Please select a filter (Meta, Search...) to display entries.")
    elif df.empty:
        st.warning("😕 No entries match your filters.")
    else:
        # === Pagination
        page_size = 9
        total_results = len(df)
        total_pages = max((total_results - 1) // page_size + 1, 1)
        current_page = st.number_input("📄 Page", min_value=1, max_value=total_pages, value=1, step=1)

        start_idx = (current_page - 1) * page_size
        end_idx = start_idx + page_size
        paged_df = df.iloc[start_idx:end_idx]

        st.markdown(f"### 🔍 {total_results} results found — Page {current_page} of {total_pages}")

        # === Display Grid
        cols_per_row = 3
        for i in range(0, len(paged_df), cols_per_row):
            cols = st.columns(cols_per_row)
            for j in range(cols_per_row):
                idx = i + j
                if idx >= len(paged_df): break
                row = paged_df.iloc[idx]
                img_path = os.path.join(IMAGE_FOLDER, row["image"])
                with cols[j]:
                    if os.path.exists(img_path):
                        b64_image = get_base64_image(img_path)
                        st.markdown(
                            f"""
                            <div style="display: flex; flex-direction: column; align-items: center;">
                                <img src="data:image/png;base64,{b64_image}" style="max-height: 250px; width: auto; border-radius: 6px;">
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
                    else:
                        st.warning(f"Image not found: {row['image']}")
                    st.markdown(f"**{row['country'] or '—'}** • *{row['categorie'] or '—'}*")
                    with st.expander("📝 View comment"):
                        st.markdown(str(row["comment"]), unsafe_allow_html=True)

# === TAB 3: MANAGE DATABASE ===
with tab3:
    st.header("🛠️ Manage Database")

    df = load_data()
    df["ID"] = df.index + 1  # Display 1-based IDs
    df_display = df[["ID", "image", "meta", "categorie", "continent", "country", "comment"]]

    selected_rows = st.multiselect("Select entries to delete:", df_display["ID"].tolist())
    st.dataframe(df_display.set_index("ID"), use_container_width=True)

    if selected_rows:
        if st.button("🗑️ Delete Selected Entries"):
            for rid in selected_rows:
                image_name = df_display.loc[df_display["ID"] == rid, "image"].values[0]
                # Delete from database
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                cursor.execute("DELETE FROM metas WHERE image = ?", (image_name,))
                conn.commit()
                conn.close()

                # Optionally delete the image file
                img_path = os.path.join(IMAGE_FOLDER, image_name)
                if os.path.exists(img_path):
                    os.remove(img_path)

            st.success(f"✅ Deleted {len(selected_rows)} entries. Please refresh to see updated view.")








