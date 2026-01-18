import sqlite3
import pandas as pd

# === CONFIGURATION ===
EXCEL_PATH = "/Users/floranlechauve/Desktop/Geoguessr/Metadata_geoguessr.xlsx"
DB_PATH = "/Users/floranlechauve/Desktop/Geoguessr/geoguessr.db"

# === LOAD EXCEL ===
df = pd.read_excel(EXCEL_PATH)

# === CONNECT TO SQLITE ===
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# === RESET TABLE IF IT EXISTS ===
cursor.execute("DROP TABLE IF EXISTS metas")

# === CREATE TABLE ===
cursor.execute("""
CREATE TABLE metas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    image TEXT,
    meta TEXT,
    categorie TEXT,
    continent TEXT,
    country TEXT,
    comment TEXT
)
""")

# === INSERT DATA ROWS ===
for _, row in df.iterrows():
    cursor.execute("""
        INSERT INTO metas (image, meta, categorie, continent, country, comment)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        row.get("image"),
        row.get("meta"),
        row.get("categorie"),
        row.get("continent"),
        row.get("country"),
        row.get("comment"),
    ))

# === COMMIT & CLOSE ===
conn.commit()
conn.close()

print("✅ Database created and populated successfully!")
