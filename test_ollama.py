import os
import ollama
import mysql.connector

# Connect to MySQL
connection = mysql.connector.connect(
    host="localhost",
    user="ola_reader",
    password=os.getenv("MYSQL_PASSWORD"),
    database="Ola"
)

cursor = connection.cursor()

# Ask the user a question
question = input("Ask your OLA question: ")

# Ask Llama to generate SQL
response = ollama.chat(
    model="llama3.2:1b",
    messages=[
        {
            "role": "system",
            "content": """
            You are a MySQL expert.
            Table name: booking.
            Column names: Booking_ID, Booking_Status,
            Customer_ID, Vehicle_Type, Booking_Value.

            Generate only a SELECT SQL query.
            Use the exact booking status 'Success'
            for successful bookings.
            Do not use markdown formatting.
            """
        },
        {
            "role": "user",
            "content": question
        }
    ]
)

sql_query = response["message"]["content"].strip()

print("Generated SQL:")
print(sql_query)

# Execute the SQL query
cursor.execute(sql_query)

result = cursor.fetchall()

print("Database Result:")
print(result)

cursor.close()
connection.close()