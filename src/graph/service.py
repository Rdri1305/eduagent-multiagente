import sqlite3
from contextlib import closing
from pathlib import Path

from src.graph import create_persistent_graph


CHECKPOINT_PATH = Path("eduagent_checkpoints.db")


def execute_graph(state, agents):
    with closing(
        sqlite3.connect(
            str(CHECKPOINT_PATH),
            check_same_thread=False,
            timeout=30,
        )
    ) as connection:

        graph = create_persistent_graph(
            connection,
            agents["input_guard"],
            agents["generator"],
            agents["verifier"],
            agents["tutor"],
            agents["output_guard"],
        )

        config = {
            "configurable": {
                "thread_id": state["session_id"]
            }
        }

        return graph.invoke(state, config)