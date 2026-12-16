
from config import llm


def extract_response_text(content):
    """
    Convert Gemini/LangChain response content
    into a plain Python string.
    """

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        text_parts = []

        for item in content:

            if isinstance(item, str):
                text_parts.append(item)

            elif isinstance(item, dict):
                text = item.get("text")

                if isinstance(text, str):
                    text_parts.append(text)

            else:
                text_parts.append(str(item))

        return "\n".join(text_parts)

    if isinstance(content, dict):
        return content.get("text", str(content))

    return str(content)


def intent_agent(state):

    prompt = f"""
    You are the Intent Agent for DeliveryIQ.

    Understand the user's question.

    Classify it into one of these categories:

    1. DATA - Operational metrics and SQL analysis.
    2. POLICY - Business rules and guidelines.
    3. BOTH - Operational investigation requiring
       data and business policies.

    Resolve references using conversation history.

    Conversation:
    {state.get('conversation_history', [])}

    Question:
    {state['user_question']}

    Return exactly this format:

    INTENT: description
    ROUTE: DATA

    ROUTE must be exactly one of:
    DATA, POLICY, BOTH.
    """

    # Call Gemini
    result = llm.invoke(prompt)

    # Extract response content
    response = extract_response_text(result.content).strip()

    # Default route
    route = "data"

    # Extract route from Gemini response
    for line in response.splitlines():

        if line.strip().upper().startswith("ROUTE:"):

            value = line.split(":", 1)[1].strip().upper()

            if value in ["DATA", "POLICY", "BOTH"]:
                route = value.lower()
                break

    # Return LangGraph state updates
    return {
        "intent": response,
        "route": route
    }
