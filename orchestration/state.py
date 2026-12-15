from typing import TypedDict


class AgentState(TypedDict, total=False):

    user_question: str

    conversation_history: list

    intent: str

    route: str

    relevant_metrics: str

    sql_query: str

    sql_results: list

    sql_error: str

    rag_context: str

    rag_sources: list

    analysis: str

    root_causes: str

    final_answer: str