import os
import sqlite3

database_path=os.path.join(os.path.dirname(__file__), "finance.db")
connection=sqlite3.connect(database_path)
cursor=connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    mobile TEXT,
    email_verified INTEGER NOT NULL DEFAULT 0,
    verification_code_hash TEXT,
    verification_expires TEXT,
    verification_attempts INTEGER NOT NULL DEFAULT 0,
    verification_sent_at INTEGER,
    work_type TEXT,
    currency TEXT,
    monthly_income REAL,
    starting_balance REAL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS assets(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    asset_name TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    current_value REAL NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS transactions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    transaction_type TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    amount REAL NOT NULL,
    transaction_date TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("PRAGMA table_info(users)")
user_columns=[column[1] for column in cursor.fetchall()]

if("mobile" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN mobile TEXT")

if("email_verified" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0")

if("verification_code_hash" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_code_hash TEXT")

if("verification_expires" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_expires TEXT")

if("verification_attempts" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_attempts INTEGER NOT NULL DEFAULT 0")

if("verification_sent_at" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN verification_sent_at INTEGER")

if("work_type" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN work_type TEXT")

if("currency" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN currency TEXT")

if("monthly_income" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN monthly_income REAL")

if("starting_balance" not in user_columns):
    cursor.execute("ALTER TABLE users ADD COLUMN starting_balance REAL")

cursor.execute("PRAGMA table_info(assets)")
asset_columns=[column[1] for column in cursor.fetchall()]

if("notes" not in asset_columns):
    cursor.execute("ALTER TABLE assets ADD COLUMN notes TEXT")

connection.commit()
connection.close()