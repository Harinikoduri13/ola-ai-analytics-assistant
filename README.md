# OLA AI Analytics Assistant

An AI-powered analytics application that allows users to ask questions about OLA ride-booking data in natural language and receive SQL-based answers.

## Project Overview

The OLA AI Analytics Assistant simplifies data analysis by allowing users to ask questions in plain English instead of manually writing SQL queries.

The application uses a Large Language Model (LLM) to generate SQL queries, executes validated queries against a MySQL database, and presents the results with AI-generated explanations and visualizations.

## Technologies Used

- Python
- Streamlit
- MySQL
- Ollama
- Llama 3.2
- SQLGlot
- Power BI

## Key Features

- Ask questions about OLA ride-booking data using natural language.
- Generate SQL queries automatically using an LLM.
- Validate generated SQL queries before execution using SQLGlot.
- Execute SQL queries on a MySQL database.
- Automatically attempt to correct SQL queries when execution errors occur.
- Display query results in an interactive Streamlit interface.
- Generate AI-powered explanations of query results.
- Present analytical insights through charts and visualizations.
- Explore ride-booking metrics such as booking status, vehicle types, revenue, and ride distance.

## How It Works

1. The user enters a question in natural language through the Streamlit interface.
2. The application retrieves the database schema from MySQL.
3. The question and database schema are sent to the Ollama LLM.
4. The LLM generates an SQL query based on the question.
5. SQLGlot validates the generated query to allow only permitted SELECT queries.
6. The validated query is executed against the MySQL database.
7. The application displays the query results.
8. The LLM generates a natural-language explanation of the results.

## Project Structure

ola-ai-analytics-assistant/
│
├── app.py
├── test_ollama.py
├── dashboard/
│   └── ola_dashboard.pbix
├── sql/
│   └── ola_queries.sql
└── .gitignore

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Harinikoduri13/ola-ai-analytics-assistant.git
cd ola-ai-analytics-assistant

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 3. Install Required Packages

```bash
pip install -r requirements.txt
```

### 4. Configure MySQL

- Install and start MySQL Server.
- Create a database named `Ola`.
- Import the OLA booking dataset into a table named `booking`.
- Configure your MySQL username and password.

Set the password in Windows Command Prompt:

```cmd
set MYSQL_PASSWORD=your_password
```

### 5. Install and Start Ollama

- Install Ollama from https://ollama.com/
- Download the model:

```bash
ollama pull llama3.2:3b
```

- Make sure Ollama is running.

### 6. Run the Application

```bash
streamlit run app.py
```

## Screenshots

### Main Dashboard
![Main Dashboard](screenshots/main_dashboard.png)

### AI Question and Generated SQL
![AI Query](screenshots/ai_query.png)

### Database Result and AI Answer
![AI Answer](screenshots/ai_answer.png)