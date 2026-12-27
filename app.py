
import os
import re

import streamlit as st
import mysql.connector
import pandas as pd
import ollama
import sqlglot
from sqlglot import exp


# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="OLA AI Analytics",
    layout="wide"
)

st.title("OLA AI Analytics Assistant")
st.write("Explore your OLA ride booking data using AI.")


# --------------------------------------------------
# 2. MYSQL CONNECTION
# --------------------------------------------------

def get_connection():

    password = os.getenv("MYSQL_PASSWORD")

    if not password:
        raise RuntimeError(
            "MYSQL_PASSWORD is not set. "
            "Set your MySQL password in the terminal."
        )

    return mysql.connector.connect(
        host="localhost",
        user="ola_reader",
        password=password,
        database="Ola"
    )


# --------------------------------------------------
# 3. AUTOMATIC DATABASE SCHEMA DETECTION
# --------------------------------------------------

def get_database_schema():

    conn = get_connection()
    cursor = conn.cursor()

    try:

        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = 'booking'
            ORDER BY ORDINAL_POSITION
        """)

        columns = cursor.fetchall()

        if not columns:
            raise ValueError(
                "The booking table or its columns were not found."
            )

        schema = "Table: booking\nColumns:\n"
        
        schema += """
        DATE COLUMN INFORMATION:
        - The Date column is stored as TEXT.
        - Its format is DD-MM-YYYY HH:MM.
        - NEVER use YEAR(Date) or MONTH(Date) directly.
        - Always convert Date using STR_TO_DATE().

        To extract the month, use:
        MONTH(STR_TO_DATE(Date, '%d-%m-%Y %H:%i'))

        To extract the year, use:
        YEAR(STR_TO_DATE(Date, '%d-%m-%Y %H:%i'))

        For monthly or yearly revenue analysis, use:
        SUM(Booking_Value)

        For monthly or yearly booking analysis, use:
        COUNT(*)
        """

        for column_name, data_type in columns:
            schema += f"- {column_name} ({data_type})\n"

        # Read actual values from categorical columns
        categorical_columns = [
            "Booking_Status",
            "Vehicle_Type",
            "Payment_Method",
            "Canceled_Rides_by_Customer",
            "Canceled_Rides_by_Driver",
            "Incomplete_Rides_Reason"
        ]

        available_columns = {
            column[0] for column in columns
        }

        schema += "\nActual values in important columns:\n"

        for column in categorical_columns:

            if column not in available_columns:
                continue

            cursor.execute(
                f"""
                SELECT DISTINCT `{column}`
                FROM booking
                WHERE `{column}` IS NOT NULL
                AND `{column}` != ''
                LIMIT 20
                """
            )

            values = cursor.fetchall()

            schema += (
                f"{column}: "
                f"{[row[0] for row in values]}\n"
            )

        return schema

    finally:
        cursor.close()
        conn.close()


# --------------------------------------------------
# 4. SQL VALIDATION USING SQLGLOT
# --------------------------------------------------

def is_safe_sql(sql_query):

    try:

        parsed_queries = sqlglot.parse(
            sql_query,
            read="mysql"
        )

        # Allow only one SQL statement
        if len(parsed_queries) != 1:
            return False

        query = parsed_queries[0]

        # Allow only SELECT queries
        if not isinstance(query, exp.Select):
            return False

        # Check all referenced tables
        tables = list(query.find_all(exp.Table))

        if not tables:
            return False

        for table in tables:

            if table.name.lower() != "booking":
                return False

        # Block joins and nested subqueries for this version
        if query.find(exp.Join):
            return False

        if query.find(exp.Subquery):
            return False

        return True

    except Exception:
        return False


# --------------------------------------------------
# 5. DASHBOARD METRICS
# --------------------------------------------------

try:

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM booking
    """)

    total = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM booking
        WHERE Booking_Status = 'Success'
    """)

    successful = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM booking
        WHERE Booking_Status IN (
            'Canceled by Driver',
            'Canceled by Customer'
        )
    """)

    cancelled = cursor.fetchone()[0]

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Bookings", total)
    col2.metric("Successful Bookings", successful)
    col3.metric("Cancelled Bookings", cancelled)

    # Vehicle-wise chart
    cursor.execute("""
        SELECT Vehicle_Type, COUNT(*) AS Bookings
        FROM booking
        GROUP BY Vehicle_Type
    """)

    vehicle_data = cursor.fetchall()

    vehicle_df = pd.DataFrame(
        vehicle_data,
        columns=["Vehicle Type", "Bookings"]
    )

    st.subheader("Bookings by Vehicle Type")

    st.bar_chart(
        vehicle_df,
        x="Vehicle Type",
        y="Bookings"
    )

    cursor.close()
    connection.close()

except Exception as e:

    st.error(f"Dashboard error: {e}")
    st.stop()


# --------------------------------------------------
# 6. AI ASSISTANT
# --------------------------------------------------

st.divider()

st.header("Ask Your OLA AI Assistant")

question = st.text_input(
    "Ask a question about your ride data:",
    placeholder="Example: Which vehicle has the highest bookings?"
)


# --------------------------------------------------
# 7. GENERATE SQL USING OLLAMA
# --------------------------------------------------

if st.button("Ask AI") and question:

    with st.spinner("AI is thinking..."):

        conn = None
        cursor = None

        try:

            # Get database schema dynamically
            database_schema = get_database_schema()

            # Send schema and question to Ollama
            response = ollama.chat(
                model="llama3.2:3b",
                messages=[
                    {
                        "role": "system",
                        "content": f"""
You are an expert MySQL Text-to-SQL assistant.

DATABASE SCHEMA:
{database_schema}

Understand the meaning of the user's question before generating SQL.

METRIC SELECTION:
- Number of records or bookings: use COUNT(*).
- Total revenue, total earnings, or total monetary value:
  use SUM(Booking_Value).
- Average revenue or average booking value:
  use AVG(Booking_Value).
- Never use AVG() when the user asks for total revenue.
- Never use SUM() when the user asks for average revenue.
- Identify the exact calculation requested before generating SQL.
CANCELLATION RATE:
- Cancellation rate means cancelled bookings divided by total bookings, multiplied by 100.
- Count both 'Canceled by Customer' and 'Canceled by Driver'.
- Use Booking_Status to identify cancelled bookings.
- Use COUNT(*) as the total booking count.
- Never divide cancellation counts by Ride_Distance.
- For vehicle-wise cancellation rates, group by Vehicle_Type.
- Use ROUND(..., 2) for percentage results.
AVERAGE BOOKING VALUE:
- Use AVG(Booking_Value) to calculate average booking value.
- Never multiply AVG(Booking_Value) by 100.
- Multiplication by 100 is only for percentage or rate calculations.
- Use ROUND(AVG(Booking_Value), 4) when precision is needed.

SUCCESS RATE:
- Success rate means successful bookings divided by total bookings, multiplied by 100.
- Use Booking_Status = 'Success' to identify successful bookings.
- Use COUNT(*) for total bookings.
- Always multiply by 100.0 when calculating a percentage.
- Use ROUND(..., 2) for percentage results.
- For vehicle-wise success rates, group by Vehicle_Type.

CATEGORY ANALYSIS:
- For category-wise comparisons, use GROUP BY.
- When finding the highest or lowest category, include
  the category column in the SELECT statement.
- Include the calculated metric in the SELECT statement
  with a meaningful alias.
- Use the same calculated metric in ORDER BY.

IMPORTANT:
- Never confuse the number of bookings with their monetary value.
- Do not change the requested metric when correcting SQL.
- Never use nested aggregate functions such as SUM(COUNT(*)).
- Use only the booking table and its actual columns.
- Use valid MySQL syntax.
- Generate exactly one SELECT query.
- Do not use INSERT, UPDATE, DELETE, DROP or ALTER.
- Do not use joins or subqueries.
- Do not include explanations or Markdown formatting.
- Return only the SQL query.
- Always use meaningful column aliases for calculated results.
- For monthly booking analysis, use the alias Month_Number
  for the extracted month and Total_Bookings for COUNT(*).
                        """
                    },
                    {
                        "role": "user",
                        "content": question
                    }
                ]
            )

            sql_query = response["message"]["content"].strip()

            # Remove Markdown formatting without deleting SQL operators
            sql_query = re.sub(
                r"```(?:sql)?",
                "",
                sql_query,
                flags=re.IGNORECASE
            )

            sql_query = sql_query.replace("`", "")
            sql_query = sql_query.strip()

            # Fix malformed COUNT() if generated
            sql_query = sql_query.replace(
                "COUNT()",
                "COUNT(*)"
            )

            # Remove a trailing semicolon
            sql_query = sql_query.rstrip(";").strip()

            st.subheader("Generated SQL")
            st.code(sql_query, language="sql")

            # Validate SQL before execution
            if not is_safe_sql(sql_query):

                st.error(
                    "The generated SQL did not pass "
                    "the safety checks. Please try rephrasing "
                    "your question."
                )

                st.stop()

            # Execute SQL
            conn = get_connection()
            cursor = conn.cursor()

            st.subheader("SQL received by MySQL")
            st.code(sql_query)

            try:
                cursor.execute(sql_query)
                result = cursor.fetchall()

            
            except Exception as sql_error:

                st.warning("SQL error detected. AI is attempting one correction...")

                correction_response = ollama.chat(
                    model="llama3.2:3b",
                    messages=[
                        {
                            "role": "system",
                            "content": f"""
You are an expert MySQL SQL repair assistant.

Database schema:
{database_schema}

Your task is to repair the supplied SQL query.

IMPORTANT REQUIREMENTS:
1. Understand the original user's question.
2. Preserve the original requested calculation and meaning.
3. Preserve the selected columns and grouping dimensions.
4. Fix the reported MySQL error.
5. Do not replace one calculation with an unrelated calculation.
6. Do not introduce unnecessary filters or grouping.
7. Use only the booking table and available columns.
8. Return exactly one MySQL SELECT query.
9. Do not include explanations or Markdown.
"""
                        },
                        {
                            "role": "user",
                            "content": f"""
Original user question:
{question}

Original SQL:
{sql_query}

MySQL error:
{str(sql_error)}

Repair the SQL while preserving the original question's meaning.
"""
                        }
                    ]
                )

                corrected_sql = correction_response["message"]["content"].strip()

                corrected_sql = re.sub(
                    r"```(?:sql)?", "", corrected_sql, flags=re.IGNORECASE
                )
                corrected_sql = corrected_sql.replace("`", "").strip()
                corrected_sql = corrected_sql.rstrip(";").strip()

                st.subheader("Corrected SQL")
                st.code(corrected_sql, language="sql")

                if not is_safe_sql(corrected_sql):
                    raise ValueError("Corrected SQL failed safety validation.")

                # Check for nested aggregate functions
                parsed_sql = sqlglot.parse_one(corrected_sql, read="mysql")

                for aggregate in parsed_sql.find_all(exp.AggFunc):
                    parent = aggregate.parent

                    while parent is not None:
                        if isinstance(parent, exp.AggFunc):
                            raise ValueError(
                                "Nested aggregate functions detected. "
                                "The corrected query is not accepted."
                            )
                        parent = parent.parent

                # Execute corrected query
                cursor.execute(corrected_sql)
                result = cursor.fetchall()

                sql_query = corrected_sql

            # --------------------------------------------------
            # 8. DISPLAY DATABASE RESULTS
            # --------------------------------------------------

            st.subheader("Database Result")

            if result:

                column_names = [
                    column[0]
                    for column in cursor.description
                ]

                result_df = pd.DataFrame(
                    result,
                    columns=column_names
                )

                st.dataframe(
                    result_df,
                    use_container_width=True
                )

                # Automatically generate a chart
                if (
                    len(column_names) == 2
                    and len(result_df) > 1
                ):

                    chart_df = result_df.copy()

                    chart_df[column_names[1]] = pd.to_numeric(
                        chart_df[column_names[1]],
                        errors="coerce"
                    )

                    if chart_df[column_names[1]].notna().all():

                        st.subheader("Data Visualization")

                        st.bar_chart(
                            chart_df,
                            x=column_names[0],
                            y=column_names[1]
                        )

            else:

                st.info("No records found.")

            # --------------------------------------------------
            # 9. AI-GENERATED EXPLANATION
            # --------------------------------------------------

            answer_response = ollama.chat(
                model="llama3.2:3b",
                messages=[
                    {
                        "role": "system",
                        "content": """
You are a data analytics assistant.

Explain the database result in simple English.


STRICT RESULT ACCURACY RULES:
1. Use only the values provided in the database result.
2. Copy every number exactly as it appears.
3. Never invent, estimate, round, or modify numbers.
4. Do not calculate new values unless explicitly requested.
5. When the result contains multiple rows, explain all relevant rows.
6. Do not skip any category from the database result.
7. If no records were found, say that clearly.
8. If a value is NULL, identify it as missing or unknown.
9. Keep the explanation short and clear.
10. Treat column names and aliases as labels that explain
    what each value represents.
11. Never assume that a month number is a booking count.
12. For monthly results, distinguish Month_Number
    from Total_Bookings.
13. Explain each result column according to its meaning.
14. Never confuse a percentage or rate with an actual count.
15. A cancellation rate such as 28.08 means 28.08%,
    not 28 cancelled bookings.
16. Do not describe a percentage as a number of bookings.
17. If the database result contains only a percentage,
    explain the percentage without inventing the underlying count.
18. If the result contains a count and a percentage,
    explain them separately.
19. Do not claim that a count is unknown if it is not included
    in the result; simply say it is not displayed.
20. When database results are sorted using ORDER BY ASC,
    the first row contains the lowest value.
21. When database results are sorted using ORDER BY DESC,
    the first row contains the highest value.
22. When asked for the highest or lowest value, identify
    the correct row by comparing the actual numeric values.
23. Never contradict the order of rows returned by the database.
24. Never identify a value as the lowest or highest without
    checking all relevant rows.
25. When results contain multiple categories, preserve
    the exact category-value pairing from the database.
26. Do not change the order of sorted database results.
"""
                    },
                    {
                        "role": "user",
                        "content": f"""
User question: {question}

SQL query: {sql_query}

Database result: {result}

Explain the result.
"""
                    }
                ]
            )

            st.subheader("AI Answer")

            st.write(
                answer_response["message"]["content"]
            )

        except Exception as e:

            st.error(f"Query error: {e}")

        finally:

            if cursor is not None:
                cursor.close()

            if conn is not None and conn.is_connected():
                conn.close()
