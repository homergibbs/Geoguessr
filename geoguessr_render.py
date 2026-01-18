import streamlit as st
import sqlite3
import pandas as pd
import os
import uuid
import shutil
import base64
import json


# === INIT ===
st.set_page_config(page_title="GeoGuessr Meta Encyclopedia", layout="wide")
st.title("🌍 GeoGuessr Meta Encyclopedia")

# === CONFIG ===
APP_DIR = os.path.dirname(os.path.abspath(__file__))
READ_ONLY = True

# If BASE_PATH env var is set, use it. Otherwise default to the parent folder of /versions
BASE_PATH = os.environ.get("BASE_PATH", APP_DIR)

DB_PATH = os.path.join(BASE_PATH, "geoguessr.db")

IMAGE_FOLDER = os.path.join(BASE_PATH, "images_geoguessr")
NOTES_PATH = os.path.join(BASE_PATH, "notes_geoguessr.json")

COMPARISON_JSON_PATH = os.path.join(BASE_PATH, "comparisons_geoguessr.json")
COMPARISON_IMAGES_PATH = os.path.join(BASE_PATH, "comparisons_images")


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

# === JSON UTILS ===
def load_notes():
    if not os.path.exists(NOTES_PATH):
        return []
    with open(NOTES_PATH, "r") as f:
        return json.load(f)

def save_notes(notes):
    with open(NOTES_PATH, "w") as f:
        json.dump(notes, f, indent=2, ensure_ascii=False)

# === TABS ===
if READ_ONLY:
    tab2, tab4, tab5, tab6 = st.tabs([
        "📂 Browse",
        "🗺️ Maps",
        "📝 Notes",
        "👀 Comparisons"
    ])
else:
    tab2, tab3, tab4, tab5, tab6, tab1 = st.tabs([
        "📂 Browse",
        "🛠️ Manage Database",
        "🗺️ Maps",
        "📝 Notes",
        "👀 Comparisons",
        "➕ Add Entry"
    ])


# === TAB 2: BROWSE ===
with tab2:
    st.header("📂 Browse Entries")

    df = load_data()

    # === Search and Filters ===
    search_term = st.text_input("🔎 Search (comment, country, category, subcategory)", "")

    col1, col2, col3, col4 = st.columns(4)

    # COUNTRY FILTER FIRST
    country_filter = col4.selectbox("Country", get_filter_options("country"), index=0)
    country_selected = country_filter != "— None —"

    # META FILTER (only allow "All" if country is selected)
    metas = get_distinct("meta")
    if country_selected:
        metas = ["All"] + metas
    meta_filter = col1.selectbox("Filter by Meta", ["— None —"] + metas, index=0)

    # CATEGORY FILTER (based on meta if selected)
    if meta_filter not in ["— None —", "All"]:
        conn = sqlite3.connect(DB_PATH)
        result = pd.read_sql_query("""
            SELECT DISTINCT categorie FROM metas
            WHERE meta = ? AND categorie IS NOT NULL
        """, conn, params=(meta_filter,))
        conn.close()
        categories = sorted(result["categorie"].dropna().unique())
    else:
        categories = get_distinct("categorie")
    cat_filter = col2.selectbox("Category", ["— None —"] + categories, index=0)

    cont_filter = col3.selectbox("Continent", get_filter_options("continent"), index=0)

    # === Apply filters ===
    if meta_filter not in ["— None —", "All"]:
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

    if meta_filter == "All":
        st.info("🔎 Showing all metas for the selected country.")

    # === Display logic ===
    if meta_filter == "— None —" and not search_term.strip() and not country_selected:
        st.info("🧭 Please select a filter (Meta, Country, Search...) to display entries.")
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
if not READ_ONLY:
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
        cat_filter = col1.selectbox("Category", ["— None —"] + sorted(df["categorie"].dropna().unique()), key="map_category")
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

# === TAB 5: NOTES ===
with tab5:
    st.header("📝 Notes (Culture Générale)")

    notes = load_notes()

    # Safe helpers (avoid KeyError if old notes are missing fields)
    def note_meta(n): return str(n.get("meta", "") or "")
    def note_rep(n): return str(n.get("reponse", "") or "")
    def note_tag(n): return str(n.get("tag", "") or "").strip()

    existing_tags = sorted({note_tag(note) for note in notes if note_tag(note)})

    # === TAG FILTERS ===
    tag_filter = st.selectbox("📁 Filter by Tag", ["— All —"] + existing_tags, key="notes_tag_filter")

    # === SEARCH BAR ===
    search_query = st.text_input("🔍 Search in Meta, Réponse, or Tag", key="search_notes").strip().lower()

    # === FILTERING ===
    filtered_notes = []
    for n in notes:
        m = note_meta(n)
        r = note_rep(n)
        t = note_tag(n)

        matches_search = (
            (search_query in m.lower())
            or (search_query in r.lower())
            or (search_query in t.lower())
        ) if search_query else True

        matches_tag = (tag_filter == "— All —") or (t == tag_filter)

        if matches_search and matches_tag:
            filtered_notes.append(n)

    # === VIEW NOTES (2 per row) ===
    if filtered_notes:
        st.subheader("📚 Notes")
        for i in range(0, len(filtered_notes), 2):
            cols = st.columns(2)
            for j in range(2):
                if i + j < len(filtered_notes):
                    note = filtered_notes[i + j]
                    meta = note_meta(note)
                    reponse = note_rep(note)
                    tag = note_tag(note)

                    tag_display = f"<span style='color:#999; font-size:13px;'>[{tag}]</span>" if tag else ""

                    with cols[j]:
                        st.markdown(f"""
                            <div style="border:1px solid #ddd; padding:10px; border-radius:6px; margin-bottom:10px;">
                                <div style="font-weight:bold; font-size:16px;">🧠 {meta} {tag_display}</div>
                                <div style="margin-top:4px;">🌍 {reponse}</div>
                            </div>
                        """, unsafe_allow_html=True)
    else:
        st.info("No notes match your search or selected tag.")

    st.markdown("---")

    # === READ ONLY GUARD ===
    if READ_ONLY:
        st.info("🔒 Read-only mode: you can view notes, but you can’t add/edit/delete them.")
    else:
        # === ADD NEW NOTE (collapsed) ===
        with st.expander("➕ Add a New Note"):
            new_meta = st.text_input("Meta", key="add_meta")
            new_reponse = st.text_area("Réponse", height=80, key="add_reponse")
            new_tag = st.text_input(
                "Tag (optional)",
                value="",
                key="add_tag",
                placeholder="Type or reuse a tag like 'Asie', 'Europe'..."
            )

            if st.button("💾 Save New Note", key="save_new_note"):
                if not new_meta.strip() or not new_reponse.strip():
                    st.warning("Please fill in both Meta and Réponse.")
                else:
                    notes.append({
                        "meta": new_meta.strip(),
                        "reponse": new_reponse.strip(),
                        "tag": new_tag.strip() if new_tag.strip() else ""
                    })
                    save_notes(notes)
                    st.success("✅ Note added!")
                    st.rerun()

        st.markdown("---")

        # === EDIT / DELETE EXISTING NOTES (collapsed) ===
        if notes:
            with st.expander("✏️ Edit or Delete a Note"):
                note_labels = [f"{i + 1} — {note_meta(n)}" for i, n in enumerate(notes)]
                selected = st.selectbox("Select a note to edit or delete", note_labels, key="notes_select_edit")
                selected_index = int(selected.split(" — ")[0]) - 1
                selected_note = notes[selected_index]

                updated_meta = st.text_input("Edit Meta", value=note_meta(selected_note), key="edit_meta")
                updated_reponse = st.text_area("Edit Réponse", value=note_rep(selected_note), height=80, key="edit_reponse")
                updated_tag = st.text_input(
                    "Edit Tag (optional)",
                    value=note_tag(selected_note),
                    key="edit_tag",
                    placeholder="Modify or clear tag"
                )

                col1, col2 = st.columns(2)
                with col1:
                    if st.button("✅ Save Changes", key="save_note_changes"):
                        notes[selected_index] = {
                            "meta": updated_meta.strip(),
                            "reponse": updated_reponse.strip(),
                            "tag": updated_tag.strip()
                        }
                        save_notes(notes)
                        st.success("✅ Note updated.")
                        st.rerun()
                with col2:
                    if st.button("🗑️ Delete Note", key="delete_note"):
                        notes.pop(selected_index)
                        save_notes(notes)
                        st.warning("🗑️ Note deleted.")
                        st.rerun()

        st.markdown("---")

        # === BULK EDIT TAGS ===
        if existing_tags:
            with st.expander("🧩 Edit Existing Tags (Rename a Tag Everywhere)"):
                tag_to_replace = st.selectbox("Select tag to rename", existing_tags, key="edit_tag_bulk")
                new_tag_name = st.text_input("New tag name", key="new_tag_bulk")

                if st.button("🔁 Replace Tag Everywhere", key="replace_tag_everywhere"):
                    if not new_tag_name.strip():
                        st.warning("Please enter a new tag name.")
                    else:
                        changes = 0
                        for n in notes:
                            if note_tag(n) == tag_to_replace:
                                n["tag"] = new_tag_name.strip()
                                changes += 1
                        save_notes(notes)
                        st.success(f"✅ Replaced '{tag_to_replace}' with '{new_tag_name.strip()}' in {changes} note(s).")
                        st.rerun()

# === TAB 6: COMPARISONS ===
with tab6:
    st.header("👀 Visual Comparisons")

    os.makedirs(COMPARISON_IMAGES_PATH, exist_ok=True)

    def load_comparisons():
        if not os.path.exists(COMPARISON_JSON_PATH):
            return []
        with open(COMPARISON_JSON_PATH, "r") as f:
            return json.load(f)

    def save_comparisons(data):
        with open(COMPARISON_JSON_PATH, "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    comparisons = load_comparisons()
    comparison_titles = [c["title"] for c in comparisons]

    selected_title = st.selectbox("📂 Select a Comparison Project", ["— Select —"] + comparison_titles)

    if not READ_ONLY:
        with st.expander("➕ Create New Comparison"):
            new_title = st.text_input("Title of the comparison")
            layout_choice = st.radio("Layout (images per row)", [2, 3], horizontal=True)
            new_comment = st.text_area("Optional comment")

            if st.button("✅ Create Comparison"):
                if new_title.strip() == "" or new_title in comparison_titles:
                    st.warning("Title must be unique and not empty.")
                else:
                    comparisons.append({
                        "title": new_title.strip(),
                        "layout": layout_choice,
                        "comment": new_comment.strip(),
                        "images": []
                    })
                    save_comparisons(comparisons)
                    st.success("✅ Comparison created.")
                    st.rerun()
    else:
        st.info("🔒 Read-only mode: you can view comparisons, but you can’t create new ones.")

    if selected_title != "— Select —":
        comparison = next(c for c in comparisons if c["title"] == selected_title)

        edit_mode = False if READ_ONLY else st.toggle("🛠️ Edit this comparison", value=False)

        # === View mode header always ===
        st.subheader(f"🧩 {comparison['title']}")
        if comparison.get("comment"):
            st.markdown(comparison["comment"])

        if READ_ONLY:
            st.info("🔒 Read-only mode: viewing only.")

        # ✅ EVERYTHING THAT WRITES GOES HERE
        if (not READ_ONLY) and edit_mode:
            # === Edit Project Info ===
            st.markdown("### ✏️ Edit Project Info")
            updated_title = st.text_input("Title", value=comparison["title"], key="edit_title")
            updated_comment = st.text_area("Comment (Markdown supported)", value=comparison.get("comment", ""),
                                           height=100, key="edit_comment")

            current_layout = comparison.get("layout", 2)
            new_layout = st.radio("Layout (images per row)", [2, 3], index=[2, 3].index(current_layout),
                                  horizontal=True, key="edit_layout")

            if st.button("💾 Save Project Info"):
                if updated_title.strip() == "":
                    st.warning("Title cannot be empty.")
                elif updated_title != comparison["title"] and updated_title in comparison_titles:
                    st.warning("Title must be unique.")
                else:
                    comparison["title"] = updated_title.strip()
                    comparison["comment"] = updated_comment.strip()
                    comparison["layout"] = new_layout
                    save_comparisons(comparisons)
                    st.success("✅ Project updated.")
                    st.rerun()

            # === Delete Project ===
            with st.expander("🗑️ Delete This Comparison Project"):
                st.warning("⚠️ This will delete the project and its image list (but not the images from disk).")
                confirm = st.checkbox("I confirm I want to delete this project")
                if st.button("❌ Delete Project"):
                    if confirm:
                        comparisons = [c for c in comparisons if c["title"] != selected_title]
                        save_comparisons(comparisons)
                        st.success("🗑️ Project deleted.")
                        st.rerun()
                    else:
                        st.warning("Please confirm before deleting.")

            # === Upload image ===
            with st.expander("➕ Add Image to Comparison"):
                uploaded_file = st.file_uploader("📥 Upload image", type=["png", "jpg", "jpeg"])
                if uploaded_file:
                    img_bytes = uploaded_file.getvalue()
                    b64_preview = base64.b64encode(img_bytes).decode()
                    st.markdown(f"""
                        <div style="text-align:center; margin-top:10px;">
                            <img src="data:image/png;base64,{b64_preview}" width="400" style="border-radius:6px; border:1px solid #ccc;">
                            <div style="font-size:13px; color:#555;">Preview of {uploaded_file.name}</div>
                        </div>
                    """, unsafe_allow_html=True)

                label = st.text_input("Label for this image")
                position = st.number_input("Position (order in comparison)", min_value=1, step=1)

                if st.button("📌 Add Image"):
                    if uploaded_file:
                        unique_name = f"{uuid.uuid4()}_{uploaded_file.name}"
                        save_path = os.path.join(COMPARISON_IMAGES_PATH, unique_name)
                        with open(save_path, "wb") as f:
                            f.write(uploaded_file.getbuffer())
                        comparison["images"].append({
                            "path": unique_name,
                            "label": label.strip(),
                            "position": int(position)
                        })
                        save_comparisons(comparisons)
                        st.success("✅ Image added to comparison.")
                        st.rerun()
                    else:
                        st.warning("Please upload an image first.")

        # === Display images
        st.markdown("---")
        sorted_images = sorted(comparison["images"], key=lambda x: x["position"])
        page_size = 20
        total_images = len(sorted_images)
        total_pages = (total_images - 1) // page_size + 1 if total_images > 0 else 1
        current_page = st.number_input("📄 Page", min_value=1, max_value=total_pages, value=1, step=1, key="page_comparison")
        start = (current_page - 1) * page_size
        end = start + page_size
        page_images = sorted_images[start:end]

        layout_cols = comparison.get("layout", 2)
        for i in range(0, len(page_images), layout_cols):
            cols = st.columns(layout_cols)
            for j in range(layout_cols):
                idx = i + j
                if idx >= len(page_images): continue
                img = page_images[idx]
                img_path = os.path.join(COMPARISON_IMAGES_PATH, img["path"])
                if os.path.exists(img_path):
                    with cols[j]:
                        b64_image = get_base64_image(img_path)

                        # Image always centered
                        st.markdown(f"""
                            <div style="text-align: center; margin-bottom: 10px;">
                                <img src="data:image/png;base64,{b64_image}" width="500" style="border-radius:6px; border:1px solid #ccc;">
                            </div>
                        """, unsafe_allow_html=True)

                        # Now render label with markdown and line breaks
                        st.markdown(img['label'])  # Works both in view & edit

                        # === Edit tools if in edit mode
                        if (not READ_ONLY) and edit_mode:
                            new_pos = st.number_input(
                                f"Position (#{img['path'][:4]}...)", min_value=1, step=1,
                                value=img["position"], key=f"pos_{img['path']}"
                            )
                            new_label = st.text_area("Label (Markdown, multiline allowed)", value=img["label"], height=80, key=f"lab_{img['path']}")
                            if st.button("💾 Save", key=f"save_{img['path']}"):
                                img['position'] = new_pos
                                img['label'] = new_label.strip()
                                save_comparisons(comparisons)
                                st.success("✅ Updated.")
                                st.rerun()
                            if st.button("🗑️ Delete", key=f"del_{img['path']}"):
                                comparison['images'] = [im for im in comparison['images'] if im['path'] != img['path']]
                                save_comparisons(comparisons)
                                st.warning("🗑️ Image deleted.")
                                st.rerun()
                else:
                    st.error(f"Image not found: {img['path']}")


# === TAB 1: ADD ENTRY ===
if not READ_ONLY:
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