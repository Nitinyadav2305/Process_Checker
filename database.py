"""
database.py
-----------
Thin wrapper around SQLite for persisting detection events.

Functions:
  initialize_db()      – create table if it doesn't exist
  save_detection(event) – insert one event dict
  get_detections()     – return all rows, newest first
  clear_detections()   – delete all rows
"""

import sqlite3
from datetime import datetime

DB_NAME = 'process_history.db'


def initialize_db():
    """Create the detections table if it doesn't already exist."""
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS detections (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                type      TEXT NOT NULL,
                pid       INTEGER,
                ppid      INTEGER,
                name      TEXT,
                details   TEXT
            )
        ''')


def save_detection(event):
    """Insert a single detection event dict into the database."""
    timestamp = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute(
            'INSERT INTO detections (timestamp, type, pid, ppid, name, details) '
            'VALUES (?, ?, ?, ?, ?, ?)',
            (
                timestamp,
                event.get('type'),
                event.get('pid'),
                event.get('ppid'),
                event.get('name'),
                event.get('details'),
            )
        )


def get_detections():
    """Return all stored detection rows, newest first."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.execute(
            'SELECT timestamp, type, pid, ppid, name, details '
            'FROM detections ORDER BY id DESC'
        )
        return cursor.fetchall()


def clear_detections():
    """Delete every row from the detections table."""
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute('DELETE FROM detections')
