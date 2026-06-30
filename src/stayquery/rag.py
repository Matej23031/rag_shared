from __future__ import annotations

from stayquery.service import RagService


def answer_query(query: str):
    """Stable app boundary for asking one question from the CLI now or an API later."""

    return RagService().answer_query(query)
