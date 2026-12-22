import sqlite3

connection=sqlite3.connect("finance.db")
cursor=connection.cursor()
cursor.execute("""CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
)""")
connection.commit()
connection.close()