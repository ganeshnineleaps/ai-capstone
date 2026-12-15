from config import llm
from tools.database import get_schema


def metric_agent(state):

    schema = get_schema()

    prompt = f"""
    You are the Metric Identification Agent.

    Identify the metrics and datasets required
    to answer the business question.

    Identify:

    - Relevant KPIs
    - Database tables
    - Required columns
    - Join conditions
    - Filters
    - Aggregations

    Use only the available database schema.

    Question:
    {state['user_question']}

    Intent:
    {state['intent']}

    Database Schema:
    {schema}
    """

    response = llm.invoke(prompt).content

    return {
        "relevant_metrics": response
    }