# from pathlib import Path
# import sys

# if __package__ in {None, ""}:
#     sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from recruit_ai.app.db.database import get_connection


def init_db():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            candidate_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            location TEXT,
            current_role TEXT,
            experience_years REAL,
            skills TEXT,
            education TEXT,
            github_url TEXT,
            linkedin_url TEXT,
            leetcode_url TEXT,
            resume_path TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")