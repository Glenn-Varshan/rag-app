import psycopg2
import os
from dotenv import load_dotenv

def get_conn():
    conn = psycopg2.connect(
    host="",
    port=,
    database="",
    user="",
    password=""
    )
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id SERIAL PRIMARY KEY,
            filename TEXT,
            chunk_index INTEGER,
            content TEXT,
            embedding vector(1536)
        );
    """)
    conn.commit()
    cur.close()
    conn.close()