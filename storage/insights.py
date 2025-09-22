import json
import uuid
from storage.database import get_db_connection
import datetime
from typing import List, Dict, Any


def get_transactions():
    """Gets all transactions from the database."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                SELECT id,
                       "userId",
                       "accountFrom",
                       name,
                       amount,
                       description,
                       "receiptUrl",
                       category,
                       "categoryId",
                       subcategory,
                       "subcategoryId",
                       "plaidCategory",
                       "plaidSubcategory",
                       "plaidPrimary",
                       "plaidDetailed",
                       "plaidConfidenceLevel",
                       "plaidCategoryUrl",
                       "transactionId",
                       "accountId",
                       "isoCurrencyCode",
                       "unofficialCurrencyCode", date, year, month, "merchantName", "merchantLogo", "paymentChannel", "paymentMeta", "referenceNumber", "transactionCode", "accountCategory", status, "createdAt", "updatedAt"
                FROM public."Transaction"; \
                """

        cursor.execute(query)
        transactions = cursor.fetchall()

        transactions_list = []
        for transaction in transactions:
            transactions_list.append(dict(transaction))

        return transactions_list

    except Exception as e:
        raise Exception(f"Error executing transactions query: {str(e)}")

    finally:
        if connection:
            connection.close()


def get_users():
    """Gets all users from the database."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                SELECT id,
                       name,
                       "userType",
                       "firstName",
                       "lastName",
                       phone,
                       company,
                       location,
                       industry,
                       "businessName"
                FROM public.users;
                """

        cursor.execute(query)
        users = cursor.fetchall()

        users_list = []
        for user in users:
            users_list.append(dict(user))

        return users_list

    except Exception as e:
        raise Exception(f"Error executing users query: {str(e)}")

    finally:
        if connection:
            connection.close()


def default_serializer(obj):
    if isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    raise TypeError(f"Type {type(obj)} not serializable")


def save_user_insights(user_id: str, insight_type: str, generated_message: str, raw_data: dict):
    """Saves a generated insight for a user to the database."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        insight_id = str(uuid.uuid4())

        query = """
                INSERT INTO public."UserInsight"
                (insight_id, user_id, insight_type, generated_message, raw_data, created_at, is_read, is_dismissed)
                VALUES (%s, %s, %s, %s, %s, NOW(), false, false)
                    RETURNING insight_id;
                """

        raw_data_json = json.dumps(raw_data, default=default_serializer)

        cursor.execute(query, (insight_id, user_id, insight_type, generated_message, raw_data_json))
        returned = cursor.fetchone()

        if not returned:
            raise Exception("Could not get the inserted insight_id")

        returned_id = returned['insight_id']

        connection.commit()
        return returned_id

    except Exception as e:
        if connection:
            connection.rollback()
        raise Exception(f"Error saving user insight: {repr(e)}")

    finally:
        if connection:
            connection.close()


def get_spending_trend(user_id: str):
    """Gets spending trend comparing current month vs previous month."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                WITH monthly_spending AS (SELECT date_trunc('month', date) AS month_start,
                                                 SUM(ABS(amount))               AS total_spending
                                          FROM "Transaction"
                                          WHERE "userId" = %s
                                            AND amount < 0
                                            AND
                    date >= date_trunc('month'
                   , current_date) - interval '1 month'
                GROUP BY 1
                    )
                SELECT COALESCE(SUM(CASE
                                        WHEN month_start = date_trunc('month', current_date) THEN total_spending
                                        ELSE 0 END), 0)            AS current_month_spending,
                       COALESCE(SUM(CASE WHEN month_start = date_trunc('month', current_date) - interval '1 month' THEN
                                    total_spending ELSE 0 END), 0) AS last_month_spending
                FROM monthly_spending;
                """

        cursor.execute(query, (user_id,))
        result = cursor.fetchone()

        return dict(result) if result else {}

    except Exception as e:
        raise Exception(f"Error getting spending trend: {str(e)}")
    finally:
        if connection:
            connection.close()


def get_top_spending_categories(user_id: str):
    """Gets top 5 spending categories for the current month."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                SELECT "plaidCategory" AS category,
                       SUM(amount)     AS total_spent
                FROM "Transaction"
                WHERE "userId" = %s
                  AND amount < 0
                  AND "plaidCategory" IS NOT NULL
                  AND
                    date >= date_trunc('month'
                    , current_date)
                GROUP BY "plaidCategory"
                ORDER BY total_spent DESC
                    LIMIT 5; \
                """

        cursor.execute(query, (user_id,))
        results = cursor.fetchall()

        return [dict(row) for row in results]

    except Exception as e:
        raise Exception(f"Error getting top spending categories: {str(e)}")
    finally:
        if connection:
            connection.close()


def get_monthly_cash_flow(user_id: str):
    """Gets monthly cash flow analysis for the last 6 months."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                SELECT TO_CHAR(date, 'YYYY-MM')                              AS period,
                       SUM(CASE WHEN amount < 0 THEN amount * -1 ELSE 0 END) AS total_expenses,
                       SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END)      AS total_income
                FROM "Transaction"
                WHERE "userId" = %s
                  AND
                    date >= date_trunc('month'
                    , current_date) - interval '5 months'
                GROUP BY period
                ORDER BY period ASC; \
                """

        cursor.execute(query, (user_id,))
        results = cursor.fetchall()

        return [dict(row) for row in results]

    except Exception as e:
        raise Exception(f"Error getting monthly cash flow: {str(e)}")
    finally:
        if connection:
            connection.close()


def get_anomaly_detection(user_id: str):
    """Detects anomalous expenses based on standard deviation."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                WITH user_stats AS (SELECT
                                        AVG(ABS(amount)) + (3 * STDDEV(ABS(amount))) AS outlier_threshold
                                    FROM "Transaction"
                                    WHERE "userId" = %s
                                      AND amount != 0
                    )
                SELECT name,
                       amount, date
                FROM "Transaction"
                WHERE
                    "userId" = %s
                  AND
                    ABS(amount)
                    > (SELECT outlier_threshold FROM user_stats)
                  AND
                    date >= date_trunc('month'
                    , current_date) - interval '1 month'
                ORDER BY amount DESC; \
                """

        cursor.execute(query, (user_id, user_id))
        results = cursor.fetchall()

        return [dict(row) for row in results]

    except Exception as e:
        raise Exception(f"Error getting anomaly detection: {str(e)}")
    finally:
        if connection:
            connection.close()


def get_peer_spending_comparison(user_id: str):
    """Compares user spending with industry peer averages."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                WITH user_spending AS (
                    SELECT SUM(ABS(t.amount)) AS total
                    FROM "Transaction" t
                    WHERE t."userId" = %s
                      AND t.amount < 0
                      AND t.date >= date_trunc('month', current_date) -
                    interval '1 month' AND
                    t.date
                   < date_trunc('month'
                   , current_date)
                    )
                   , peer_spending AS (
                SELECT AVG (monthly_spending) AS average
                FROM (
                    SELECT t."userId", SUM (ABS(t.amount)) AS monthly_spending
                    FROM "Transaction" t
                    WHERE
                    t."userId" != %s AND
                    t.amount < 0 AND
                    t.date >= date_trunc('month', current_date) - interval '1 month' AND
                    t.date < date_trunc('month', current_date)
                    GROUP BY t."userId"
                    ) AS peer_monthly_totals
                    )
                SELECT COALESCE((SELECT total FROM user_spending), 0)   AS user_spending_last_month,
                       COALESCE((SELECT average FROM peer_spending), 0) AS peer_average_spending_last_month;
                """

        cursor.execute(query, (user_id, user_id))
        result = cursor.fetchone()

        return dict(result) if result else {}

    except Exception as e:
        raise Exception(f"Error getting peer spending comparison: {str(e)}")
    finally:
        if connection:
            connection.close()


def get_recurring_subscription_analysis(user_id: str):
    """Analyzes user's recurring subscriptions."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                SELECT name,
                       COUNT(*)                       as frequency_last_3_months,
                       ROUND(AVG(amount)::numeric, 2) as average_cost
                FROM "Transaction"
                WHERE "userId" = %s
                  AND amount < 0
                  AND "plaidDetailed" LIKE '%SUBSCRIPTION%'
                  AND
                    date >= date_trunc('month'
                    , current_date) - interval '2 months'
                GROUP BY name
                HAVING COUNT (*) > 1
                ORDER BY average_cost DESC; \
                """

        cursor.execute(query, (user_id,))
        results = cursor.fetchall()

        return [dict(row) for row in results]

    except Exception as e:
        raise Exception(f"Error getting recurring subscription analysis: {str(e)}")
    finally:
        if connection:
            connection.close()


def get_uncategorized_transactions(user_id: str):
    """Gets the number of uncategorized transactions for a specific user."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                SELECT COUNT(*) as uncategorized_count
                FROM "Transaction"
                WHERE "userId" = %s
                  AND (category IS NULL OR "categoryId" IS NULL)
                  AND date >= date_trunc('month', current_date);
                """

        cursor.execute(query, (user_id,))
        result = cursor.fetchone()

        return {"uncategorized_count": result["uncategorized_count"] if result else 0}

    except Exception as e:
        raise Exception(f"Error getting uncategorized transactions: {str(e)}")
    finally:
        if connection:
            connection.close()


def get_user_insights(user_id: str):
    """Gets all insights for a specific user."""
    try:
        insights = {
            "user_id": user_id,
            "spending_trend": get_spending_trend(user_id),
            "top_spending_categories": get_top_spending_categories(user_id),
            "monthly_cash_flow": get_monthly_cash_flow(user_id),
            "anomaly_detection": get_anomaly_detection(user_id),
            "peer_spending_comparison": get_peer_spending_comparison(user_id),
        }

        return {
            "status": "success",
            "data": insights
        }

    except Exception as e:
        raise Exception(f"Error getting user insights: {str(e)}")


def get_ai_insights():
    """Gets all insights of type 'personalized_ai_insight' from the database."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
                SELECT insight_id,
                       user_id,
                       insight_type,
                       generated_message,
                       raw_data,
                       created_at,
                       is_read,
                       is_dismissed
                FROM public."UserInsight"
                WHERE insight_type = 'personalized_ai_insight'
                ORDER BY created_at DESC;
                """

        cursor.execute(query)
        insights = cursor.fetchall()

        insights_list = []
        for insight in insights:
            insight_dict = dict(insight)
            if isinstance(insight_dict.get('raw_data'), str):
                try:
                    insight_dict['raw_data'] = json.loads(insight_dict['raw_data'])
                except json.JSONDecodeError:
                    pass
            insights_list.append(insight_dict)

        return insights_list

    except Exception as e:
        raise Exception(f"Error getting AI insights: {str(e)}")

    finally:
        if connection:
            connection.close()


def get_non_ai_insights(filters: dict = None, page: int = 1, limit: int = 10):
    """Gets all insights that are NOT of type 'personalized_ai_insight' with filters and pagination."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        count_query = """
                SELECT COUNT(*)
                FROM public."UserInsight"
                WHERE insight_type != 'personalized_ai_insight'
                """

        base_query = """
                SELECT insight_id,
                       user_id,
                       insight_type,
                       generated_message,
                       raw_data,
                       created_at,
                       is_read,
                       is_dismissed,
                       is_sent
                FROM public."UserInsight"
                WHERE insight_type != 'personalized_ai_insight'
                """

        where_conditions = []
        query_params = []

        if filters:
            valid_columns = {
                'insight_id', 'user_id', 'insight_type', 'generated_message',
                'created_at', 'is_read', 'is_dismissed', 'is_sent'
            }

            for column, value in filters.items():
                if column in valid_columns and value is not None:
                    if column in ['is_read', 'is_dismissed', 'is_sent']:
                        where_conditions.append(f'"{column}" = %s')
                        query_params.append(value)
                    elif column in ['insight_id', 'user_id', 'insight_type']:
                        if isinstance(value, str) and '*' in value:
                            search_value = value.replace('*', '%')
                            where_conditions.append(f'"{column}" ILIKE %s')
                            query_params.append(search_value)
                        else:
                            where_conditions.append(f'"{column}" = %s')
                            query_params.append(value)
                    elif column == 'generated_message':
                        where_conditions.append(f'"{column}" ILIKE %s')
                        query_params.append(f'%{value}%')
                    elif column == 'created_at':
                        if isinstance(value, dict):
                            if 'from' in value:
                                where_conditions.append(f'"{column}" >= %s')
                                query_params.append(value['from'])
                            if 'to' in value:
                                where_conditions.append(f'"{column}" <= %s')
                                query_params.append(value['to'])
                        else:
                            where_conditions.append(f'DATE("{column}") = DATE(%s)')
                            query_params.append(value)

        if where_conditions:
            where_clause = " AND " + " AND ".join(where_conditions)
            count_query += where_clause
            base_query += where_clause

        cursor.execute(count_query, query_params)
        total_count = cursor.fetchone()['count']

        offset = (page - 1) * limit
        total_pages = (total_count + limit - 1) // limit
        has_next = page < total_pages
        has_previous = page > 1

        base_query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
        query_params.extend([limit, offset])

        cursor.execute(base_query, query_params)
        insights = cursor.fetchall()

        insights_list = []
        for insight in insights:
            insight_dict = dict(insight)
            if isinstance(insight_dict.get('raw_data'), str):
                try:
                    insight_dict['raw_data'] = json.loads(insight_dict['raw_data'])
                except json.JSONDecodeError:
                    pass
            insights_list.append(insight_dict)

        return {
            'data': insights_list,
            'pagination': {
                'page': page,
                'limit': limit,
                'total_count': total_count,
                'total_pages': total_pages,
                'has_next': has_next,
                'has_previous': has_previous,
                'showing_from': offset + 1 if total_count > 0 else 0,
                'showing_to': min(offset + limit, total_count)
            }
        }

    except Exception as e:
        raise Exception(f"Error getting non-AI insights: {str(e)}")

    finally:
        if connection:
            connection.close()


def get_non_ai_insights_export(filters: dict = None):
    """Gets all insights that are NOT of type 'personalized_ai_insight' along with user information for CSV export."""
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        base_query = """
                     SELECT ui.insight_id,
                            ui.user_id,
                            ui.insight_type,
                            ui.generated_message,
                            ui.created_at,
                            ui.is_read,
                            ui.is_dismissed,
                            ui.is_sent,
                            u.name as user_name,
                            u.email as user_email,
                            u."businessName" as user_business_name
                     FROM public."UserInsight" ui
                              LEFT JOIN public.users u ON ui.user_id = u.id
                     WHERE ui.insight_type != 'personalized_ai_insight'
                """

        where_conditions = []
        query_params = []

        if filters:
            valid_columns = {
                'insight_id', 'user_id', 'insight_type', 'generated_message',
                'created_at', 'is_read', 'is_dismissed', 'is_sent'
            }

            for column, value in filters.items():
                if column in valid_columns and value is not None:
                    if column in ['is_read', 'is_dismissed', 'is_sent']:
                        where_conditions.append(f'ui."{column}" = %s')
                        query_params.append(value)
                    elif column in ['insight_id', 'user_id', 'insight_type']:
                        if isinstance(value, str) and '*' in value:
                            search_value = value.replace('*', '%')
                            where_conditions.append(f'ui."{column}" ILIKE %s')
                            query_params.append(search_value)
                        else:
                            where_conditions.append(f'ui."{column}" = %s')
                            query_params.append(value)
                    elif column == 'generated_message':
                        where_conditions.append(f'ui."{column}" ILIKE %s')
                        query_params.append(f'%{value}%')
                    elif column == 'created_at':
                        if isinstance(value, dict):
                            if 'from' in value:
                                where_conditions.append(f'ui."{column}" >= %s')
                                query_params.append(value['from'])
                            if 'to' in value:
                                where_conditions.append(f'ui."{column}" <= %s')
                                query_params.append(value['to'])
                        else:
                            where_conditions.append(f'DATE(ui."{column}") = DATE(%s)')
                            query_params.append(value)

        if where_conditions:
            where_clause = " AND " + " AND ".join(where_conditions)
            base_query += where_clause

        base_query += " ORDER BY ui.created_at DESC"

        cursor.execute(base_query, query_params)
        insights = cursor.fetchall()

        insights_list = []
        for insight in insights:
            insight_dict = dict(insight)
            insights_list.append(insight_dict)

        return insights_list

    except Exception as e:
        raise Exception(f"Error getting non-AI insights for export: {str(e)}")

    finally:
        if connection:
            connection.close()


def batch_dismiss_insights(insight_ids: List[str]) -> Dict[str, Any]:
    """Marks multiple insights as dismissed in batch."""
    connection = None
    try:
        if not insight_ids:
            return {
                "updated_count": 0,
                "not_found_count": 0,
                "already_dismissed_count": 0,
                "insight_ids": []
            }

        connection = get_db_connection()
        cursor = connection.cursor()

        check_query = """
            SELECT insight_id, is_dismissed
            FROM public."UserInsight"
            WHERE insight_id = ANY(%s)
        """

        cursor.execute(check_query, (insight_ids,))
        existing_insights = cursor.fetchall()

        existing_ids = {insight['insight_id'] for insight in existing_insights}
        already_dismissed_ids = {
            insight['insight_id'] for insight in existing_insights
            if insight['is_dismissed']
        }

        ids_to_update = [
            insight_id for insight_id in insight_ids
            if insight_id in existing_ids and insight_id not in already_dismissed_ids
        ]

        updated_count = 0
        if ids_to_update:
            update_query = """
                UPDATE public."UserInsight"
                SET is_dismissed = true
                WHERE insight_id = ANY(%s) AND is_dismissed = false
            """

            cursor.execute(update_query, (ids_to_update,))
            updated_count = cursor.rowcount

        connection.commit()

        not_found_ids = set(insight_ids) - existing_ids

        return {
            "updated_count": updated_count,
            "not_found_count": len(not_found_ids),
            "already_dismissed_count": len(already_dismissed_ids),
            "insight_ids": {
                "updated": ids_to_update,
                "not_found": list(not_found_ids),
                "already_dismissed": list(already_dismissed_ids)
            }
        }

    except Exception as e:
        if connection:
            connection.rollback()
        raise Exception(f"Error batch dismissing insights: {str(e)}")

    finally:
        if connection:
            connection.close()
