from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
import pandas as pd
from .state import AgentState
from .schema_validator import SchemaValidator
from .performance_metrics import PerformanceCalculator
import os
import sys
import time
# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from agent.state import AgentState
from database.loader import load_excel_to_sqlite

def get_llm():
    """Initialize and return LLM instance"""
    return ChatOpenAI(model="gpt-4o")


# Global performance calculator instance
performance_calc = PerformanceCalculator()


def text_to_sql_node(state: AgentState) -> AgentState:
    """Convert user query to SQL using LLM with schema validation"""
    llm = get_llm()
    
    # Initialize schema validator
    validator = SchemaValidator(state['table_schema'])
    
    system_prompt = f"""You are a SQL expert. Convert the user's natural language query into a valid SQLite query.

Database Schema:
{state['table_schema']}

Rules:
- Generate ONLY the SQL query, no explanations
- Use proper SQLite syntax
- The table name is 'data'
- Return only SELECT statements
- Be precise and handle edge cases
- Do not include markdown formatting or code blocks
- Verify column names exist in the schema
- Use double quotes for column names if they contain spaces
- For any text-based filtering (e.g., WHERE donation_mode = 'online'), always make the comparison case-insensitive by using LOWER() or UPPER() on both the column and the value (e.g., WHERE LOWER(donation_mode) = 'online')
"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"Convert this to SQL: {state['user_query']}")
    ]
    
    response = llm.invoke(messages)
    sql_query = response.content.strip()
    
    # Clean up any markdown formatting
    sql_query = sql_query.replace("```sql", "").replace("```", "").strip()
    
    # Validate the generated query
    validation_result = validator.validate_query(sql_query)
    
    # If validation fails, add suggestions to message
    if not validation_result['is_valid']:
        error_details = "\n".join(validation_result['errors'])
        suggestions_text = ""
        if validation_result['suggestions']:
            suggestions_text = "\n\nDid you mean:\n"
            for col, suggestions in validation_result['suggestions'].items():
                suggestions_text += f"  - '{col}' → {', '.join(suggestions)}\n"
        
        # Try to regenerate with better prompt
        system_prompt_v2 = f"""You are a SQL expert. The initial query had issues. Fix the query based on the feedback.

Database Schema:
{state['table_schema']}

Previous Error:
{error_details}{suggestions_text}

Rules:
- Generate ONLY the corrected SQL query
- Use exact column names from the schema
- The table name is 'data'
- Double-check all column names exist
- Do not include markdown formatting
- For any text-based filtering (e.g., WHERE donation_mode = 'online'), always make the comparison case-insensitive by using LOWER() or UPPER() on both the column and the value (e.g., WHERE LOWER(donation_mode) = 'online')
"""

        messages_v2 = [
            SystemMessage(content=system_prompt_v2),
            HumanMessage(content=f"Original user request: {state['user_query']}\n\nInvalid query: {sql_query}\n\nPlease fix this query.")
        ]
        
        response_v2 = llm.invoke(messages_v2)
        sql_query = response_v2.content.strip().replace("```sql", "").replace("```", "").strip()

    return {
        "sql_query": sql_query,
        "messages": [AIMessage(content=f"Generated SQL: {sql_query}")]
    }

def execute_sql_node(state: AgentState) -> AgentState:
    """Execute the SQL query and return results with performance metrics"""
    start_time = time.time()
    
    try:
        conn, _ = load_excel_to_sqlite(state['excel_path'])
        df_result = pd.read_sql_query(state['sql_query'], conn)
        conn.close()
        
        # Calculate performance metrics
        execution_time = time.time() - start_time
        metrics = performance_calc.calculate_metrics(
            state['sql_query'], 
            conn, 
            df_result, 
            execution_time
        )
        
        if df_result.empty:
            query_result = "No results found."
        else:
            query_result = df_result.to_string(index=False)
        
        # Store metrics in state for display
        metrics_dict = metrics.to_dict()
        
        return {
            "query_result": query_result,
            "messages": [AIMessage(content=f"Query executed successfully. Rows returned: {len(df_result)}. Time: {metrics.execution_time}s")],
            "query_metrics": metrics_dict
        }
    except Exception as e:
        execution_time = time.time() - start_time
        error_msg = f"Error executing query: {str(e)}"
        
        # Try to provide helpful recovery message
        validator = SchemaValidator(state['table_schema'])
        recovery_suggestion = validator.get_recovery_suggestion(str(e))
        
        return {
            "query_result": error_msg,
            "messages": [AIMessage(content=f"{error_msg}\n\n💡 {recovery_suggestion}")],
            "query_metrics": None
        }

def generate_answer_node(state: AgentState) -> AgentState:
    """Generate natural language answer from query results"""
    llm = get_llm()
    
    system_prompt = """You are a helpful assistant that explains query results in natural language.
    
Your task:
- Analyze the query results provided
- Generate a clear, concise, and natural language response
- If there are numbers, present them in a readable format
- If there are multiple rows, summarize appropriately
- Remove markdown formatting if present
- Be conversational and helpful"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"""
User's original question: {state['user_query']}

SQL Query executed: {state['sql_query']}

Query Results:
{state['query_result']}

Please provide a natural language answer to the user's question based on these results.""")
    ]
    
    response = llm.invoke(messages)
    final_answer = response.content.strip()
    
    return {
        "final_answer": final_answer,
        "messages": [AIMessage(content=final_answer)]
    }