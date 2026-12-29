"""
One-time helper: replace the placeholder passwords from 03-seed-data.sql
with real hashed passwords, so the grader can log in.

Run once after loading the seed data:
    python scripts/set_demo_passwords.py

Every trainee and manager gets the same demo password: DEMO_PASSWORD from the .env file.
"""
import os
import sys

import mysql.connector
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD")
if not DEMO_PASSWORD or DEMO_PASSWORD == "choose-a-password":
    sys.exit("Please write DEMO_PASSWORD in the .env file first.")

conn = mysql.connector.connect(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "fittau"),
)
hashed = generate_password_hash(DEMO_PASSWORD)
cur = conn.cursor()
cur.execute("UPDATE trainee SET password = %s", (hashed,))
n1 = cur.rowcount
cur.execute("UPDATE manager SET password = %s", (hashed,))
n2 = cur.rowcount
conn.commit()
cur.close()
conn.close()
print(f"Updated {n1} trainees and {n2} managers.")
sys.exit(0)
