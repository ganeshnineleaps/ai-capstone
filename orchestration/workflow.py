from langgraph.graph import StateGraph, END

from orchestration.state import AgentState

from agents.intent_agent import intent_agent
from agents.metric_agent import metric_agent
from agents.sql_agent import sql_agent
from agents.analysis_agent import analysis_agent
from agents.rag_agent import rag_agent
from agents.rca_agent import rca_agent
from agents.insight_agent import insight_agent


# Decide the next agent after intent identification
def route_question(state):

    route = state.get("route", "data")

    if route == "policy":
        return "rag"

    return "metrics"


# Decide whether analysis is needed
def check_results(state):

    if state.get("route") == "policy":
        return "insight"

    return "analysis"


# Create workflow
workflow = StateGraph(AgentState)


# Register agents
workflow.add_node("intent", intent_agent)

workflow.add_node("metrics", metric_agent)

workflow.add_node("sql", sql_agent)

workflow.add_node("rag", rag_agent)

workflow.add_node("analysis", analysis_agent)

workflow.add_node("rca", rca_agent)

workflow.add_node("insight", insight_agent)


# Starting point
workflow.set_entry_point("intent")


# Conditional routing
workflow.add_conditional_edges(
    "intent",
    route_question,
    {
        "metrics": "metrics",
        "rag": "rag"
    }
)


# Data workflow
workflow.add_edge("metrics", "sql")

workflow.add_edge("sql", "rag")


# After RAG
workflow.add_conditional_edges(
    "rag",
    check_results,
    {
        "analysis": "analysis",
        "insight": "insight"
    }
)


# Analysis and RCA
workflow.add_edge("analysis", "rca")

workflow.add_edge("rca", "insight")


# Final output
workflow.add_edge("insight", END)


# Compile workflow
app = workflow.compile()


def run_assistant(question, history=None):

    initial_state = {

        "user_question": question,

        "conversation_history": history or [],

        "sql_results": [],

        "rag_sources": []

    }

    result = app.invoke(initial_state)

    return result