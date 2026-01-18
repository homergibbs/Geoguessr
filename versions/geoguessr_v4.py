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
    return ["— None —"] + values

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
tab1, tab2, tab3, tab4 = st.tabs(["➕ Add Entry", "📂 Browse", "🛠️ Manage Database", "🗺️ Maps"])

# === TAB 1: ADD ENTRY ===
with tab1:
    st.header("➕ Add New Meta Entry")

    uploaded_file = st.file_uploader("Upload or drag an image", type=["png", "jpg", "jpeg"])

    if uploaded_file:
        st.markdown(f"📎 **Selected file:** `{uploaded_file.name}`")

    def dynamic_field(label, column):
        existing = get_distinct(column)
        options = ["➕ Create new", "— None —"] + existing
        default_index = 1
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
        default_index = 1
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
        comment = st.text_area("Comment", height=100, key="add_comment_box")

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

    search_term = st.text_input("🔎 Search (comment, country, category, subcategory)", "")
    col1, col2, col3, col4 = st.columns(4)

    meta_filter = col1.selectbox("Filter by Meta", get_filter_options("meta"), index=0)
    cat_filter = col2.selectbox("Category", get_filter_options("categorie"), index=0)
    cont_filter = col3.selectbox("Continent", get_filter_options("continent"), index=0)
    country_filter = col4.selectbox("Country", get_filter_options("country"), index=0)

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

    if meta_filter == "— None —" and not search_term.strip():
        st.info("🧭 Please select a filter (Meta, Search...) to display entries.")
    elif df.empty:
        st.warning("😕 No entries match your filters.")
    else:
        page_size = 9
        total_results = len(df)
        total_pages = max((total_results - 1) // page_size + 1, 1)
        current_page = st.number_input("📄 Page", min_value=1, max_value=total_pages, value=1, step=1, key="page_browse")

        start_idx = (current_page - 1) * page_size
        end_idx = start_idx + page_size
        paged_df = df.iloc[start_idx:end_idx]

        st.markdown(f"### 🔍 {total_results} results found — Page {current_page} of {total_pages}")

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

    df_all = load_data()
    if df_all.empty:
        st.info("No entries available.")
    else:
        df_all_sorted = df_all.sort_values(by="id", ascending=False)
        entry_map = {f"{row['id']} — {row['image']}": row['id'] for _, row in df_all_sorted.iterrows()}
        selected_label = st.selectbox("Select entry to edit or delete", list(entry_map.keys()))
        selected_id = entry_map[selected_label]
        selected_row = df_all[df_all["id"] == selected_id].iloc[0]

        st.markdown("---")
        st.subheader(f"Editing Entry: `{selected_row['image']}`")

        def edit_field(label, column_name, current_value):
            existing = get_distinct(column_name)
            options = ["➕ Create new", "— None —"] + existing
            default_index = options.index(current_value) if current_value in options else 1
            choice = st.selectbox(label, options, index=default_index, key=label)
            if choice == "➕ Create new":
                return st.text_input(f"Enter new {label.lower()}", key=label+"_new").strip() or None
            elif choice == "— None —":
                return None
            else:
                return choice

        new_meta = edit_field("Meta", "meta", selected_row["meta"])
        new_cat = edit_field("Category", "categorie", selected_row["categorie"])
        new_cont = edit_field("Continent", "continent", selected_row["continent"])
        new_country = edit_field("Country", "country", selected_row["country"])
        new_comment = st.text_area("Comment", value=selected_row["comment"] or "", height=100, key="edit_comment_box")

        if st.button("💾 Save Changes"):
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE metas
                SET meta = ?, categorie = ?, continent = ?, country = ?, comment = ?
                WHERE id = ?
            """, (new_meta, new_cat, new_cont, new_country, new_comment, selected_id))
            conn.commit()
            conn.close()
            st.success(f"✅ Entry ID {selected_id} updated.")

        st.markdown("---")
        with st.expander("⚠️️ Danger Zone: Delete this entry"):
            confirm = st.checkbox("I confirm I want to delete this entry")
            if st.button("❌ Delete Entry"):
                if confirm:
                    conn = sqlite3.connect(DB_PATH)
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM metas WHERE id = ?", (selected_id,))
                    conn.commit()
                    conn.close()
                    st.success(f"🚮 Entry ID {selected_id} deleted from database.")
                else:
                    st.warning("Please confirm the deletion first.")

# === TAB 4: MAPS ===
with tab4:
    st.header("🗺️ Map Viewer")

    df = load_data()
    df = df[df["meta"].str.strip().str.lower() == "maps"]

    if df.empty:
        st.info("No 'maps' entries found. Use Meta = 'maps' when uploading.")
    else:
        # === Filters
        col1, col2, col3 = st.columns(3)
        cat_filter = col1.selectbox("Category", ["— None —"] + sorted(df["categorie"].dropna().unique()))
        cont_filter = col2.selectbox("Continent", ["— None —"] + sorted(df["continent"].dropna().unique()))
        country_filter = col3.selectbox("Country", ["— None —"] + sorted(df["country"].dropna().unique()))

        if cat_filter != "— None —":
            df = df[df["categorie"] == cat_filter]
        if cont_filter != "— None —":
            df = df[df["continent"] == cont_filter]
        if country_filter != "— None —":
            df = df[df["country"] == country_filter]

        if (cat_filter == "— None —" and cont_filter == "— None —" and country_filter == "— None —"):
            st.info("🧭 Please select at least one filter (Category, Continent, or Country) to view maps.")
        elif df.empty:
            st.warning("No maps match the selected filters.")
        else:
            # === Pagination logic (3 per page)
            page_size = 3
            total_maps = len(df)
            total_pages = (total_maps - 1) // page_size + 1
            current_page = st.number_input("📄 Page", min_value=1, max_value=total_pages, value=1, step=1, key="page_maps")

            start_idx = (current_page - 1) * page_size
            end_idx = start_idx + page_size
            paged_df = df.iloc[start_idx:end_idx]

            for _, row in paged_df.iterrows():
                img_path = os.path.join(IMAGE_FOLDER, row["image"])
                if os.path.exists(img_path):
                    # Centered image
                    b64_image = get_base64_image(img_path)
                    st.markdown(f"""
                        <div style="text-align: center;">
                            <img src="data:image/png;base64,{b64_image}" width="800" style="border-radius: 8px; border: 1px solid #ccc;">
                        </div>
                    """, unsafe_allow_html=True)

                    # Centered comment
                    st.markdown(f"""
                        <div style="text-align: center;">
                            🗒️ <strong>Comment:</strong> {row['comment'] or '—'}
                        </div>
                    """, unsafe_allow_html=True)

                    st.markdown("---")
                else:
                    st.error(f"Image not found: {row['image']}")






