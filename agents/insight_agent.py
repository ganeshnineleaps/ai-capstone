from config import llm


def insight_agent(state):

    prompt = f"""
    You are the Insight Generation Agent.

    Convert the analytical findings into
    a business-friendly response.

    Use this structure:

    1. Direct Answer
    2. Supporting Metrics
    3. Key Findings
    4. Potential Root Causes
    5. Business Recommendations

    Do not invent data.

    If SQL execution failed, explain that clearly.

    Question:
    {state['user_question']}

    SQL Results:
    {state.get('sql_results', [])}

    Analysis:
    {state.get('analysis', '')}

    Root Cause Findings:
    {state.get('root_causes', '')}

    Business Knowledge:
    {state.get('rag_context', '')}

    Generate a clear and concise business report.
    """

    response = llm.invoke(prompt).content

    return {
        "final_answer": response
    }