import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver


conn = sqlite3.connect(
    "data/recruit_ai_checkpoints.db",
    check_same_thread=False,
)

checkpointer = SqliteSaver(conn)