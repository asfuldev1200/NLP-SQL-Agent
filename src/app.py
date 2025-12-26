import streamlit as st
import pandas as pd
import sqlite3
import os
from dotenv import load_dotenv
from agent.graph import create_sql_agent_graph
from agent.performance_metrics import PerformanceCalculator
from database.loader import load_excel_to_sqlite

load_dotenv()

@st.cache_resource
def get_agent_graph():
    """Cache the agent graph"""
    return create_sql_agent_graph()

@st.cache_resource
def get_performance_calculator():
    """Cache performance calculator"""
    return PerformanceCalculator()

def query_excel_data(excel_path: str, user_query: str, sql_query: str = None) -> dict:
    """Main function to process user queries against Excel data
    
    Args:
        excel_path: Path to data file
        user_query: User's natural language query
        sql_query: Optional pre-defined SQL query (for re-execution)
    """
    conn, schema = load_excel_to_sqlite(excel_path)
    conn.close()
    
    app = get_agent_graph()
    
    initial_state = {
        "messages": [],
        "user_query": user_query,
        "sql_query": sql_query or "",
        "query_result": "",
        "final_answer": "",
        "excel_path": excel_path,
        "table_schema": schema,
        "query_metrics": None
    }
    
    final_state = app.invoke(initial_state)
    
    return {
        "user_query": user_query,
        "sql_query": final_state["sql_query"],
        "query_result": final_state["query_result"],
        "final_answer": final_state["final_answer"],
        "query_metrics": final_state.get("query_metrics")
    }

def main():
    st.set_page_config(
        page_title="NLP to SQL Query System",
        page_icon="📊",
        layout="wide"
    )
    
    st.title("📊 Natural Language to SQL Query System")
    st.markdown("Ask questions about your data in plain English!")
    
    with st.sidebar:
        st.header("📁 Upload Data")
        uploaded_file = st.file_uploader(
            "Upload CSV or Excel file",
            type=['csv', 'xlsx', 'xls'],
            help="Upload your data file to query"
        )
        
        if uploaded_file is not None:
            file_path = f"temp_{uploaded_file.name}"
            with open(file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            
            st.success(f"✅ Loaded: {uploaded_file.name}")
            
            if st.checkbox("Show data preview"):
                try:
                    if file_path.endswith('.csv'):
                        df = pd.read_csv(file_path)
                    else:
                        df = pd.read_excel(file_path)
                    st.dataframe(df.head(10), use_container_width=True)
                    st.info(f"Total rows: {len(df)}")
                except Exception as e:
                    st.error(f"Error reading file: {e}")
            
            if st.checkbox("Show table schema"):
                try:
                    conn, schema = load_excel_to_sqlite(file_path)
                    conn.close()
                    st.code(schema)
                except Exception as e:
                    st.error(f"Error loading schema: {e}")
    
    if uploaded_file is None:
        st.info("👈 Please upload a CSV or Excel file to get started")
        
        st.subheader("Example Queries")
        st.markdown("""
        Once you upload your data, you can ask questions like:
        - "What are the top 5 records?"
        - "Show me the total count by category"
        - "What is the average value?"
        - "List all unique items"
        """)
        
      
    else:
        col1, col2 = st.columns([3, 1])
        
        with col1:
            user_query = st.text_input(
                "Ask a question about your data:",
                placeholder="e.g., What are the different payment methods and their counts?",
                key="query_input"
            )
        
        with col2:
            query_button = st.button("🔍 Search", type="primary", use_container_width=True)
        
        # Initialize session state for query history with metrics
        if 'query_history' not in st.session_state:
            st.session_state.query_history = []
        
        if 'current_result' not in st.session_state:
            st.session_state.current_result = None
        
        if query_button and user_query:
            with st.spinner("Processing your query..."):
                try:
                    result = query_excel_data(file_path, user_query)
                    st.session_state.current_result = result
                    
                    # Display tabs
                    tab1, tab2, tab3, tab4, tab5 = st.tabs(["💬 Answer", "🔧 SQL Query", "📊 Raw Results", "⚡ Performance", "🎯 Optimization"])
                    
                    with tab1:
                        st.markdown("### Answer")
                        st.success(result['final_answer'])
                    
                    with tab2:
                        st.markdown("### Generated SQL Query")
                        st.code(result['sql_query'], language='sql')
                        
                        # Query editing section
                        st.markdown("---")
                        st.markdown("#### ✏️ Edit Query")
                        edited_query = st.text_area(
                            "Edit the SQL query and re-execute:",
                            value=result['sql_query'],
                            height=150,
                            key=f"edit_query_{id(result)}"
                        )
                        
                        col_edit1, col_edit2 = st.columns(2)
                        with col_edit1:
                            if st.button("🔄 Re-execute Query", use_container_width=True):
                                with st.spinner("Re-executing edited query..."):
                                    try:
                                        conn = sqlite3.connect(':memory:')
                                        if file_path.endswith('.csv'):
                                            df_temp = pd.read_csv(file_path)
                                        else:
                                            df_temp = pd.read_excel(file_path)
                                        df_temp.to_sql('data', conn, index=False, if_exists='replace')
                                        
                                        df_result = pd.read_sql_query(edited_query, conn)
                                        conn.close()
                                        
                                        st.success(f"✅ Query executed! {len(df_result)} rows returned.")
                                        st.dataframe(df_result, use_container_width=True)
                                        
                                        # Update result with new query
                                        result['sql_query'] = edited_query
                                        result['query_result'] = df_result.to_string(index=False)
                                        st.session_state.current_result = result
                                        
                                    except Exception as e:
                                        st.error(f"❌ Error: {str(e)}")
                                        st.info("💡 Tip: Check the 'Performance' tab for schema validation suggestions")
                        
                        with col_edit2:
                            if st.button("💾 Save Modified Query", use_container_width=True):
                                st.info(f"Query saved to session. Modified query:\n```sql\n{edited_query}\n```")
                    
                    with tab3:
                        st.markdown("### Query Results")
                        if "Error" in result['query_result']:
                            st.error(result['query_result'])
                        else:
                            st.text(result['query_result'])
                            
                            try:
                                if file_path.endswith('.csv'):
                                    df_temp = pd.read_csv(file_path)
                                else:
                                    df_temp = pd.read_excel(file_path)
                                conn = sqlite3.connect(':memory:')
                                df_temp.to_sql('data', conn, index=False, if_exists='replace')
                                df_result = pd.read_sql_query(result['sql_query'], conn)
                                conn.close()
                                
                                if not df_result.empty:
                                    st.dataframe(df_result, use_container_width=True)
                                    
                                    # Download results
                                    csv = df_result.to_csv(index=False)
                                    st.download_button(
                                        label="📥 Download Results as CSV",
                                        data=csv,
                                        file_name="query_results.csv",
                                        mime="text/csv"
                                    )
                            except:
                                pass
                    
                    # Performance Metrics Tab
                    with tab4:
                        st.markdown("### ⚡ Performance Metrics")
                        if result.get('query_metrics'):
                            metrics = result['query_metrics']
                            
                            col_p1, col_p2, col_p3, col_p4 = st.columns(4)
                            
                            with col_p1:
                                st.metric(
                                    "Execution Time",
                                    f"{metrics['execution_time']}s",
                                    delta="Lower is better"
                                )
                            
                            with col_p2:
                                st.metric(
                                    "Rows Returned",
                                    f"{metrics['rows_returned']:,}",
                                    delta="Data size"
                                )
                            
                            with col_p3:
                                st.metric(
                                    "Result Size",
                                    f"{metrics['result_size_kb']:.2f}KB",
                                    delta="Memory"
                                )
                            
                            with col_p4:
                                st.metric(
                                    "Complexity Score",
                                    f"{metrics['query_complexity_score']:.0f}/100",
                                    delta="Query complexity"
                                )
                            
                            st.markdown("---")
                            st.markdown("#### Memory Usage")
                            st.info(f"Estimated Memory: **{metrics['estimated_memory_usage_mb']:.2f} MB**")
                            
                            # Performance matrix visualization
                            if len(st.session_state.query_history) > 0:
                                st.markdown("#### Query Performance Comparison")
                                performance_calc = get_performance_calculator()
                                if performance_calc.metrics_history:
                                    analysis = performance_calc.get_performance_analysis()
                                    
                                    col_a1, col_a2 = st.columns(2)
                                    with col_a1:
                                        st.metric("Avg Execution Time", f"{analysis['execution_time']['avg']:.4f}s")
                                    with col_a2:
                                        st.metric("Avg Complexity", f"{analysis['complexity']['avg_score']:.1f}/100")
                        else:
                            st.info("Performance metrics will appear here after query execution.")
                    
                    # Optimization Recommendations Tab
                    with tab5:
                        st.markdown("### 🎯 Optimization Recommendations")
                        
                        if result.get('query_metrics'):
                            metrics = result['query_metrics']
                            performance_calc = get_performance_calculator()
                            
                            recommendations = performance_calc.get_recommendations(
                                type('Metrics', (), metrics)(),  # Convert dict to object
                                result['sql_query']
                            )
                            
                            for i, rec in enumerate(recommendations, 1):
                                st.write(f"{i}. {rec}")
                            
                            st.markdown("---")
                            st.markdown("#### 💡 Query Optimization Tips")
                            with st.expander("Show Optimization Guide"):
                                st.markdown("""
                                **General Best Practices:**
                                - Use WHERE clauses to filter data early
                                - Only SELECT needed columns
                                - Avoid SELECT * when possible
                                - Use aggregate functions for summaries
                                - Index frequently filtered columns
                                - Break complex queries into simpler ones
                                
                                **For Large Results:**
                                - Add LIMIT clause to test before full execution
                                - Use OFFSET for pagination
                                - Consider grouping or aggregation
                                
                                **For Slow Queries:**
                                - Check if all JOINs are necessary
                                - Use EXPLAIN to analyze query plan
                                - Consider indexing on JOIN columns
                                """)
                        else:
                            st.info("Execute a query to see optimization recommendations.")
                    
                    # Add to history
                    st.session_state.query_history.append({
                        'query': user_query,
                        'sql': result['sql_query'],
                        'answer': result['final_answer'],
                        'metrics': result.get('query_metrics')
                    })
                
                except Exception as e:
                    st.error(f"❌ An error occurred: {str(e)}")
                    st.markdown("### 🔧 Troubleshooting")
                    st.markdown("""
                    **Common Issues:**
                    - Column names don't match the schema
                    - SQL syntax errors
                    - Table reference errors
                    
                    **Solutions:**
                    1. Check the 'Show table schema' option in the sidebar
                    2. Verify column names match exactly (case-sensitive)
                    3. Try rephrasing your question
                    4. Use the query editor to manually adjust the SQL
                    """)
        
        # Query History Section
        if st.session_state.query_history:
            with st.expander("📜 Query History & Comparison"):
                st.markdown("### Previous Queries")
                
                for idx, item in enumerate(reversed(st.session_state.query_history[-10:]), 1):
                    with st.container(border=True):
                        col_h1, col_h2 = st.columns([4, 1])
                        
                        with col_h1:
                            st.markdown(f"**Query {len(st.session_state.query_history)-idx+1}:**")
                            st.markdown(f"👤 {item['query']}")
                            st.code(item['sql'], language='sql')
                        
                        with col_h2:
                            if item['metrics']:
                                st.metric("Time", f"{item['metrics']['execution_time']}s")
                                st.metric("Rows", f"{item['metrics']['rows_returned']:,}")
                        
                        st.markdown(f"*Answer:* {item['answer']}")
                        st.divider()

if __name__ == "__main__":
    main()