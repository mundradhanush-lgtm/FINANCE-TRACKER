import sqlite3

connection=sqlite3.connect("finance.db")
cursor=connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    mobile TEXT,
    work_type TEXT,
    currency TEXT,
    monthly_income REAL,
    email_verified INTEGER NOT NULL DEFAULT 0,
    verification_code_hash TEXT,
    verification_expires TEXT,
    verification_attempts INTEGER NOT NULL DEFAULT 0,
    verification_sent_at INTEGER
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

connection.commit()
connection.close()