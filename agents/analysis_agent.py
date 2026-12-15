from config import llm
import json


def analysis_agent(state):

    results = json.dumps(
        state.get("sql_results", []),
        default=str
    )

    prompt = f"""
    You are the Data Analysis Agent.

    Analyze the SQL results using the actual data.

    Perform:

    - Aggregation analysis
    - City-wise comparisons
    - Trend identification
    - Percentage calculations
    - Outlier identification
    - KPI comparisons

    Do not invent any numbers.

    Question:
    {state['user_question']}

    SQL Results:
    {results}

    SQL Error:
    {state.get('sql_error', '')}

    Provide clear analytical findings.
    """

    response = llm.invoke(prompt).content

    return {
        "analysis": response
    }