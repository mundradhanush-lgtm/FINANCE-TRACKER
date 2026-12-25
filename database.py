import sqlite3

connection=sqlite3.connect("finance.db")
cursor=connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS assets(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    asset_name TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    current_value REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("PRAGMA table_info(users)")
columns=[column[1] for column in cursor.fetchall()]

if("mobile" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN mobile TEXT")

if("email_verified" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0")

if("verification_code_hash" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_code_hash TEXT")

if("verification_expires" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_expires TEXT")

if("verification_attempts" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_attempts INTEGER NOT NULL DEFAULT 0")

if("verification_sent_at" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_sent_at INTEGER")

if("work_type" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN work_type TEXT")

if("currency" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN currency TEXT")

if("monthly_income" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN monthly_income REAL")

if("starting_balance" not in columns):
    cursor.execute("ALTER TABLE users ADD COLUMN starting_balance REAL")

connection.commit()
connection.close()