
import os
import sqlite3
import logging

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    session
)

from orchestration.workflow import run_assistant


# --------------------------------------------------
# APP CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "deliveryiq-development-secret"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

logging.basicConfig(level=logging.INFO)

DB_PATH = os.path.join(
    app.root_path,
    "data",
    "deliveryiq.db"
)


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def get_db_connection():
    """Create a connection to the SQLite database."""

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    return conn


def to_text(value):
    """
    Convert LLM output into plain text.
    Handles strings, lists and Gemini-style content blocks.
    """

    if value is None:
        return ""

    if isinstance(value, str):
        return value

    if isinstance(value, list):
        parts = []

        for item in value:
            if isinstance(item, dict):
                if item.get("text"):
                    parts.append(str(item["text"]))
                else:
                    parts.append(str(item))
            else:
                parts.append(str(item))

        return "\n".join(parts)

    if isinstance(value, dict):
        if "text" in value:
            return str(value["text"])

        return str(value)

    return str(value)


def to_json_safe(value):
    """Convert complex objects into JSON-compatible values."""

    if value is None:
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    if isinstance(value, dict):
        return {
            str(key): to_json_safe(val)
            for key, val in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [to_json_safe(item) for item in value]

    if hasattr(value, "page_content"):
        return {
            "content": str(value.page_content),
            "metadata": to_json_safe(
                getattr(value, "metadata", {})
            )
        }

    return str(value)


# --------------------------------------------------
# PAGE ROUTES
# --------------------------------------------------

@app.route("/")
def home():
    return render_template("home.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/assistant")
def assistant():
    return render_template("assistant.html")


@app.route("/analytics")
def analytics():
    return render_template("analytics.html")


@app.route("/sql")
def sql_page():
    return render_template(
        "sql.html",
        last_sql=session.get("last_sql", "")
    )


# --------------------------------------------------
# LLM CHAT ROUTE
# --------------------------------------------------

@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json(silent=True) or {}

    question = data.get("message", "").strip()

    if not question:
        return jsonify({
            "error": "Enter a question"
        }), 400

    history = session.get("history", [])

    try:

        result = run_assistant(question, history)

        answer = to_text(
            result.get(
                "final_answer",
                "Unable to generate an answer."
            )
        )

        sql_query = to_text(
            result.get("sql_query", "")
        )

        analysis = to_text(
            result.get("analysis", "")
        )

        sources = to_json_safe(
            result.get("rag_sources", [])
        )

        # Preserve conversation history
        history.extend([
            {
                "role": "user",
                "content": question
            },
            {
                "role": "assistant",
                "content": answer
            }
        ])

        session["history"] = history[-12:]

        # Store the latest SQL query
        if sql_query:
            session["last_sql"] = sql_query

        return jsonify({
            "answer": answer,
            "sql": sql_query,
            "analysis": analysis,
            "sources": sources
        })

    except Exception:

        app.logger.exception("Chat request failed")

        return jsonify({
            "error": "An error occurred while processing your question."
        }), 500


# --------------------------------------------------
# RESET CHAT
# --------------------------------------------------

@app.route("/reset", methods=["POST"])
def reset():

    session.pop("history", None)
    session.pop("last_sql", None)

    return jsonify({
        "message": "Conversation cleared"
    })


# --------------------------------------------------
# DASHBOARD API
# --------------------------------------------------

@app.route("/api/dashboard")
def dashboard_data():

    conn = None

    try:

        conn = get_db_connection()
        cur = conn.cursor()

        # ------------------------------------------
        # 1. ORDER KPIs
        # ------------------------------------------

        kpis = cur.execute("""
            SELECT
                COUNT(*) AS total_orders,

                SUM(
                    CASE
                        WHEN order_status = 'Completed'
                        THEN 1 ELSE 0
                    END
                ) AS completed_orders,

                SUM(
                    CASE
                        WHEN order_status = 'Cancelled'
                        THEN 1 ELSE 0
                    END
                ) AS cancelled_orders,

                SUM(
                    CASE
                        WHEN order_status = 'Pending'
                        THEN 1 ELSE 0
                    END
                ) AS pending_orders

            FROM orders
        """).fetchone()

        total_orders = kpis["total_orders"] or 0
        completed_orders = kpis["completed_orders"] or 0
        cancelled_orders = kpis["cancelled_orders"] or 0
        pending_orders = kpis["pending_orders"] or 0

        fulfillment_rate = (
            completed_orders / total_orders * 100
            if total_orders else 0
        )

        cancellation_rate = (
            cancelled_orders / total_orders * 100
            if total_orders else 0
        )

        # ------------------------------------------
        # 2. DELIVERY KPIs
        # ------------------------------------------

        delivery_stats = cur.execute("""
            SELECT
                COUNT(*) AS total_deliveries,

                ROUND(
                    AVG(actual_delivery_time_min), 2
                ) AS avg_delivery_time,

                SUM(
                    CASE
                        WHEN delivery_status = 'SLA Breach'
                        THEN 1 ELSE 0
                    END
                ) AS sla_breaches

            FROM deliveries
        """).fetchone()

        total_deliveries = (
            delivery_stats["total_deliveries"] or 0
        )

        sla_breaches = (
            delivery_stats["sla_breaches"] or 0
        )

        avg_delivery_time = (
            delivery_stats["avg_delivery_time"] or 0
        )

        sla_breach_rate = (
            sla_breaches / total_deliveries * 100
            if total_deliveries else 0
        )

        # ------------------------------------------
        # 3. MONTHLY ORDER TREND
        # ------------------------------------------

        monthly_orders = cur.execute("""
            SELECT
                strftime(
                    '%Y-%m', order_datetime
                ) AS month,

                COUNT(*) AS total_orders,

                SUM(
                    CASE
                        WHEN order_status = 'Completed'
                        THEN 1 ELSE 0
                    END
                ) AS completed,

                SUM(
                    CASE
                        WHEN order_status = 'Cancelled'
                        THEN 1 ELSE 0
                    END
                ) AS cancelled,

                SUM(
                    CASE
                        WHEN order_status = 'Pending'
                        THEN 1 ELSE 0
                    END
                ) AS pending

            FROM orders

            GROUP BY month
            ORDER BY month
        """).fetchall()

        # ------------------------------------------
        # 4. ORDER STATUS DISTRIBUTION
        # ------------------------------------------

        order_status = cur.execute("""
            SELECT
                order_status,
                COUNT(*) AS total

            FROM orders

            GROUP BY order_status
            ORDER BY total DESC
        """).fetchall()

        # ------------------------------------------
        # 5. CITY PERFORMANCE
        # ------------------------------------------

        city_performance = cur.execute("""
            SELECT
                city,
                total_orders,
                completed_orders,
                cancelled_orders,
                avg_delivery_time_min,
                cancellation_rate_pct,
                sla_breach_rate_pct

            FROM city_performance

            ORDER BY total_orders DESC
        """).fetchall()

        # ------------------------------------------
        # 6. CANCELLATION REASONS
        # ------------------------------------------

        cancellation_reasons = cur.execute("""
            SELECT
                cancellation_reason,
                COUNT(*) AS total

            FROM cancellations

            GROUP BY cancellation_reason
            ORDER BY total DESC
        """).fetchall()

        # ------------------------------------------
        # 7. DELIVERY STATUS
        # ------------------------------------------

        delivery_status = cur.execute("""
            SELECT
                delivery_status,
                COUNT(*) AS total

            FROM deliveries

            GROUP BY delivery_status
            ORDER BY total DESC
        """).fetchall()

        # ------------------------------------------
        # 8. COURIER PERFORMANCE
        # ------------------------------------------

        courier_performance = cur.execute("""
            SELECT
                c.courier_name,

                COUNT(d.delivery_id) AS total_deliveries,

                ROUND(
                    AVG(d.actual_delivery_time_min), 2
                ) AS avg_delivery_time,

                SUM(
                    CASE
                        WHEN d.delivery_status = 'SLA Breach'
                        THEN 1 ELSE 0
                    END
                ) AS sla_breaches

            FROM couriers c

            JOIN deliveries d
                ON c.courier_id = d.courier_id

            GROUP BY
                c.courier_id,
                c.courier_name

            ORDER BY total_deliveries DESC
            LIMIT 10
        """).fetchall()

        # ------------------------------------------
        # 9. CUSTOMER RATINGS
        # ------------------------------------------

        customer_ratings = cur.execute("""
            SELECT
                rating,
                COUNT(*) AS total

            FROM customer_feedback

            GROUP BY rating
            ORDER BY rating
        """).fetchall()

        # ------------------------------------------
        # 10. FEEDBACK CATEGORIES
        # ------------------------------------------

        feedback_categories = cur.execute("""
            SELECT
                feedback_category,
                COUNT(*) AS total

            FROM customer_feedback

            GROUP BY feedback_category
            ORDER BY total DESC
        """).fetchall()

        # ------------------------------------------
        # RESPONSE
        # ------------------------------------------

        return jsonify({

            "kpis": {
                "total_orders": total_orders,
                "completed_orders": completed_orders,
                "cancelled_orders": cancelled_orders,
                "pending_orders": pending_orders,
                "fulfillment_rate": round(
                    fulfillment_rate, 2
                ),
                "cancellation_rate": round(
                    cancellation_rate, 2
                ),
                "avg_delivery_time": avg_delivery_time,
                "sla_breach_rate": round(
                    sla_breach_rate, 2
                )
            },

            "monthly": [
                dict(row) for row in monthly_orders
            ],

            "statuses": [
                dict(row) for row in order_status
            ],

            "cities": [
                dict(row) for row in city_performance
            ],

            "cancellation_reasons": [
                dict(row) for row in cancellation_reasons
            ],

            "delivery_statuses": [
                dict(row) for row in delivery_status
            ],

            "couriers": [
                dict(row) for row in courier_performance
            ],

            "ratings": [
                dict(row) for row in customer_ratings
            ],

            "feedback_categories": [
                dict(row) for row in feedback_categories
            ]

        })

    except Exception:

        app.logger.exception("Dashboard API failed")

        return jsonify({
            "error": "Unable to load dashboard data"
        }), 500

    finally:

        if conn:
            conn.close()


# --------------------------------------------------
# ANALYTICS API
# --------------------------------------------------

@app.route("/api/analytics")
def analytics_data():

    conn = None

    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # ------------------------------------------
        # 1. MONTHLY REVENUE AND ORDER VALUE
        # ------------------------------------------

        monthly_revenue = cur.execute("""
            SELECT
                strftime('%Y-%m', order_datetime) AS month,
                COUNT(*) AS total_orders,

                SUM(
                    CASE
                        WHEN order_status = 'Completed'
                        THEN order_amount ELSE 0
                    END
                ) AS revenue,

                ROUND(
                    AVG(
                        CASE
                            WHEN order_status = 'Completed'
                            THEN order_amount
                        END
                    ), 2
                ) AS avg_order_value

            FROM orders
            GROUP BY month
            ORDER BY month
        """).fetchall()

        # ------------------------------------------
        # 2. CITY-WISE BUSINESS PERFORMANCE
        # ------------------------------------------

        city_analysis = cur.execute("""
            SELECT
                city,
                COUNT(*) AS total_orders,

                SUM(
                    CASE WHEN order_status = 'Completed'
                    THEN 1 ELSE 0 END
                ) AS completed_orders,

                SUM(
                    CASE WHEN order_status = 'Cancelled'
                    THEN 1 ELSE 0 END
                ) AS cancelled_orders,

                ROUND(AVG(order_amount), 2) AS avg_order_value,

                ROUND(
                    AVG(
                        CASE
                            WHEN order_status = 'Completed'
                            THEN order_amount
                        END
                    ), 2
                ) AS avg_completed_order_value

            FROM orders
            GROUP BY city
            ORDER BY total_orders DESC
        """).fetchall()

        # ------------------------------------------
        # 3. MONTHLY DELIVERY AND SLA ANALYSIS
        # ------------------------------------------

        delivery_trend = cur.execute("""
            SELECT
                strftime('%Y-%m', o.order_datetime) AS month,

                COUNT(d.delivery_id) AS total_deliveries,

                ROUND(
                    AVG(d.actual_delivery_time_min), 2
                ) AS avg_delivery_time,

                ROUND(
                    AVG(d.estimated_time_min), 2
                ) AS avg_estimated_time,

                SUM(
                    CASE
                        WHEN d.delivery_status = 'SLA Breach'
                        THEN 1 ELSE 0
                    END
                ) AS sla_breaches,

                SUM(
                    CASE
                        WHEN d.delivery_status = 'On Time'
                        THEN 1 ELSE 0
                    END
                ) AS on_time_deliveries

            FROM orders o

            JOIN deliveries d
                ON o.order_id = d.order_id

            GROUP BY month
            ORDER BY month
        """).fetchall()

        # ------------------------------------------
        # 4. CANCELLATION REASONS
        # ------------------------------------------

        cancellation_analysis = cur.execute("""
            SELECT
                cancellation_reason,
                cancelled_by,
                COUNT(*) AS total

            FROM cancellations

            GROUP BY
                cancellation_reason,
                cancelled_by

            ORDER BY total DESC
        """).fetchall()

        # ------------------------------------------
        # 5. COURIER PERFORMANCE
        # ------------------------------------------

        courier_analysis = cur.execute("""
            SELECT
                c.courier_id,
                c.courier_name,
                c.city,
                c.vehicle_type,
                c.performance_tier,

                COUNT(d.delivery_id) AS total_deliveries,

                ROUND(
                    AVG(d.actual_delivery_time_min), 2
                ) AS avg_delivery_time,

                SUM(
                    CASE
                        WHEN d.delivery_status = 'SLA Breach'
                        THEN 1 ELSE 0
                    END
                ) AS sla_breaches,

                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN d.delivery_status = 'SLA Breach'
                            THEN 1 ELSE 0
                        END
                    ) / NULLIF(COUNT(d.delivery_id), 0),
                    2
                ) AS sla_breach_rate

            FROM couriers c

            LEFT JOIN deliveries d
                ON c.courier_id = d.courier_id

            GROUP BY
                c.courier_id,
                c.courier_name,
                c.city,
                c.vehicle_type,
                c.performance_tier

            HAVING COUNT(d.delivery_id) > 0

            ORDER BY total_deliveries DESC
        """).fetchall()

        # ------------------------------------------
        # 6. MERCHANT PERFORMANCE
        # ------------------------------------------

        merchant_analysis = cur.execute("""
            SELECT
                m.merchant_type,
                m.city,

                COUNT(o.order_id) AS total_orders,

                ROUND(
                    AVG(m.avg_preparation_time_min), 2
                ) AS avg_preparation_time,

                SUM(
                    CASE
                        WHEN o.order_status = 'Cancelled'
                        THEN 1 ELSE 0
                    END
                ) AS cancelled_orders

            FROM merchants m

            LEFT JOIN orders o
                ON m.merchant_id = o.merchant_id

            GROUP BY
                m.merchant_type,
                m.city

            ORDER BY total_orders DESC
        """).fetchall()

        # ------------------------------------------
        # 7. CUSTOMER SEGMENT ANALYSIS
        # ------------------------------------------

        customer_segments = cur.execute("""
            SELECT
                c.customer_segment,

                COUNT(DISTINCT c.customer_id) AS customers,

                COUNT(o.order_id) AS total_orders,

                ROUND(
                    AVG(o.order_amount), 2
                ) AS avg_order_value,

                SUM(
                    CASE
                        WHEN o.order_status = 'Cancelled'
                        THEN 1 ELSE 0
                    END
                ) AS cancelled_orders

            FROM customers c

            LEFT JOIN orders o
                ON c.customer_id = o.customer_id

            GROUP BY c.customer_segment

            ORDER BY total_orders DESC
        """).fetchall()

        # ------------------------------------------
        # 8. PAYMENT METHOD ANALYSIS
        # ------------------------------------------

        payment_analysis = cur.execute("""
            SELECT
                payment_method,
                COUNT(*) AS total_orders,

                SUM(
                    CASE
                        WHEN order_status = 'Completed'
                        THEN 1 ELSE 0
                    END
                ) AS completed_orders,

                SUM(
                    CASE
                        WHEN order_status = 'Cancelled'
                        THEN 1 ELSE 0
                    END
                ) AS cancelled_orders,

                ROUND(
                    AVG(order_amount), 2
                ) AS avg_order_value

            FROM orders

            GROUP BY payment_method
            ORDER BY total_orders DESC
        """).fetchall()

        # ------------------------------------------
        # 9. CUSTOMER FEEDBACK BY RATING
        # ------------------------------------------

        feedback_analysis = cur.execute("""
            SELECT
                rating,
                feedback_category,
                COUNT(*) AS total

            FROM customer_feedback

            GROUP BY
                rating,
                feedback_category

            ORDER BY rating, total DESC
        """).fetchall()

        # ------------------------------------------
        # 10. MONTHLY CANCELLATION TREND
        # ------------------------------------------

        cancellation_trend = cur.execute("""
            SELECT
                strftime(
                    '%Y-%m', cancellation_datetime
                ) AS month,

                COUNT(*) AS cancellations

            FROM cancellations

            GROUP BY month
            ORDER BY month
        """).fetchall()

        # ------------------------------------------
        # RESPONSE
        # ------------------------------------------

        return jsonify({

            "monthly_revenue": [
                dict(row) for row in monthly_revenue
            ],

            "cities": [
                dict(row) for row in city_analysis
            ],

            "delivery_trend": [
                dict(row) for row in delivery_trend
            ],

            "cancellations": [
                dict(row) for row in cancellation_analysis
            ],

            "couriers": [
                dict(row) for row in courier_analysis
            ],

            "merchants": [
                dict(row) for row in merchant_analysis
            ],

            "customer_segments": [
                dict(row) for row in customer_segments
            ],

            "payments": [
                dict(row) for row in payment_analysis
            ],

            "feedback": [
                dict(row) for row in feedback_analysis
            ],

            "cancellation_trend": [
                dict(row) for row in cancellation_trend
            ]

        })

    except Exception:

        app.logger.exception("Analytics API failed")

        return jsonify({
            "error": "Unable to load analytics data"
        }), 500

    finally:

        if conn:
            conn.close()

# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    app.run(
        debug=False,
        host="127.0.0.1",
        port=5000
    )
