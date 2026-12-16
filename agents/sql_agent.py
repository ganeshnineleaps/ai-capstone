
import re
import logging

from config import llm
from tools.database import get_schema, execute_sql


logger = logging.getLogger(__name__)


# --------------------------------------------------
# 1. NORMALIZE GEMINI / LANGCHAIN RESPONSE CONTENT
# --------------------------------------------------

def extract_text(content):
    """
    Convert LLM response content into a normal string.

    Supports:
    - String responses
    - List of text blocks
    - Dictionary-based text blocks
    """

    if isinstance(content, str):
        return content

    if isinstance(content, list):

        text_parts = []

        for item in content:

            if isinstance(item, str):
                text_parts.append(item)

            elif isinstance(item, dict):

                if item.get("type") == "text" and item.get("text"):
                    text_parts.append(str(item["text"]))

                elif item.get("text"):
                    text_parts.append(str(item["text"]))

        return "\n".join(text_parts)

    if isinstance(content, dict):
        return str(content.get("text", ""))

    return str(content)


# --------------------------------------------------
# 2. EXTRACT SQL FROM LLM RESPONSE
# --------------------------------------------------

def extract_sql(response_text):
    """
    Extract SQL from the model response.

    Handles:
    - ```sql ... ```
    - ``` ... ```
    - Plain SQL responses
    - SQL preceded by explanatory text
    """

    response_text = response_text.strip()

    # Remove common Markdown code fences
    response_text = re.sub(
        r"```(?:sql)?",
        "",
        response_text,
        flags=re.IGNORECASE
    )

    response_text = response_text.replace("```", "").strip()

    # Find the first SELECT or WITH statement
    match = re.search(
        r"\b(SELECT|WITH)\b",
        response_text,
        flags=re.IGNORECASE
    )

    if not match:
        raise ValueError("The model did not generate a valid SQL query.")

    query = response_text[match.start():].strip()

    # Remove a trailing semicolon
    query = query.rstrip(";").strip()

    return query


# --------------------------------------------------
# 3. SQL AGENT
# --------------------------------------------------

def sql_agent(state):

    question = state.get("user_question", "").strip()

    if not question:
        return {
            "sql_query": "",
            "sql_results": [],
            "sql_error": "No user question was provided."
        }

    try:

        # ------------------------------------------
        # GET DATABASE SCHEMA
        # ------------------------------------------

        schema = get_schema()

        # ------------------------------------------
        # OPTIONAL METRIC CONTEXT
        # ------------------------------------------

        metric_context = ""

        metric_info = state.get("metric_plan")

        if metric_info:
            metric_context = str(metric_info)

        # Also support a metric field if your
        # metric identification agent uses that key.
        elif state.get("metrics"):
            metric_context = str(state.get("metrics"))

        # ------------------------------------------
        # BUILD SQL GENERATION PROMPT
        # ------------------------------------------

        prompt = f"""
You are the SQL Agent for DeliveryIQ,
an AI-powered Delivery Operations Intelligence Assistant.

Your task is to generate an accurate SQLite query
to answer the user's business question.

DATABASE SCHEMA:
{schema}

USER QUESTION:
{question}

METRIC IDENTIFICATION CONTEXT:
{metric_context if metric_context else "No additional metric context provided."}

IMPORTANT DATABASE RULES:

1. Generate SQLite-compatible SQL only.

2. Use only tables and columns that exist in the
   provided database schema.

3. Use appropriate JOIN conditions when multiple
   tables are required.

4. Use COUNT(DISTINCT ...) when necessary to avoid
   duplicate counting after joins.

5. Handle NULL values appropriately.

6. Use correct aggregation and GROUP BY logic.

7. For date-based analysis, use SQLite date functions
   such as strftime(), date(), and datetime().

8. Do not invent columns, tables, or business metrics.

9. Do not generate INSERT, UPDATE, DELETE, DROP,
   ALTER, CREATE, PRAGMA, or other modification queries.

10. Generate exactly one read-only SELECT or WITH query.

11. Do not include explanations, comments, or Markdown
    outside the SQL query.

12. Do not use SQL Server or MySQL-specific syntax.

13. For percentage calculations, avoid division by zero
    using NULLIF where appropriate.

14. Use meaningful aliases for calculated columns.

OUTPUT FORMAT:

Return only the SQL query.

Example:

SELECT
    city,
    COUNT(*) AS total_orders
FROM orders
GROUP BY city
ORDER BY total_orders DESC;
"""

        # ------------------------------------------
        # CALL LLM
        # ------------------------------------------

        response = llm.invoke(prompt)

        # FIX:
        # Gemini may return response.content as a list.
        # Convert it to a string before processing.
        response_text = extract_text(response.content)

        if not response_text.strip():
            raise ValueError("The LLM returned an empty SQL response.")

        # ------------------------------------------
        # EXTRACT SQL
        # ------------------------------------------

        query = extract_sql(response_text)

        logger.info("Generated SQL:\n%s", query)

        # ------------------------------------------
        # EXECUTE SQL
        # ------------------------------------------

        results = execute_sql(query)

        logger.info(
            "SQL execution completed. Rows returned: %s",
            len(results)
        )

        # ------------------------------------------
        # RETURN LANGGRAPH STATE
        # ------------------------------------------

        return {
            "sql_query": query,
            "sql_results": results,
            "sql_error": ""
        }

    except Exception as e:

        logger.exception("SQL Agent failed")

        return {
            "sql_query": "",
            "sql_results": [],
            "sql_error": str(e)
        }
