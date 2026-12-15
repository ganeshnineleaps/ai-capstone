from tools.rag_store import retrieve_documents


def rag_agent(state):

    context, sources = retrieve_documents(
        state["user_question"]
    )

    return {
        "rag_context": context,
        "rag_sources": sources
    }