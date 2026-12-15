from config import llm


def rca_agent(state):

    prompt = f"""
    You are the Root Cause Analysis Agent.

    Investigate the operational issue using
    the available analytical findings.

    Identify:

    - Potential operational bottlenecks
    - Merchant-related issues
    - Courier-related issues
    - Delivery SLA violations
    - Cancellation patterns

    Compare findings with business guidelines.

    IMPORTANT:
    Distinguish actual observations from hypotheses.
    Do not claim causation without supporting evidence.

    Business Question:
    {state['user_question']}

    Data Analysis:
    {state['analysis']}

    Business Policies:
    {state.get('rag_context', '')}

    Provide:
    1. Observed issues
    2. Potential root causes
    3. Supporting evidence
    4. Further investigation required
    """

    response = llm.invoke(prompt).content

    return {
        "root_causes": response
    }