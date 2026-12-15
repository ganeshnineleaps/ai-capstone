from config import llm
from tools.database import get_schema, execute_sql


def sql_agent(state):

    schema = get_schema()

    prompt = f"""
    You are the SQL Agent for DeliveryIQ.

    Generate a valid SQLite SELECT query.

    Rules:
    - Only SELECT queries.
    - Use available tables and columns.
    - Do not invent column names.
    - Use appropriate joins.
    - Handle NULL values.
    - Avoid SELECT *.
    - Use NULLIF for safe division.
    - Return SQL only.
    - Limit results to a reasonable number.

    Business Question:
    {state['user_question']}

    Metric Identification:
    {state['relevant_metrics']}

    Database Schema:
    {schema}
    """

    query = llm.invoke(prompt).content

    query = query.replace("```sql", "")
    query = query.replace("```", "").strip()

    try:

        results = execute_sql(query)

        return {
            "sql_query": query,
            "sql_results": results,
            "sql_error": ""
        }

    except Exception as e:

        return {
            "sql_query": query,
            "sql_results": [],
            "sql_error": str(e)
        }