"""
Schema Validation Module
Handles schema matching, column detection, and query validation
"""
import difflib
from typing import List, Dict, Tuple
import sqlite3
import pandas as pd


class SchemaValidator:
    """Validates queries against database schema and provides suggestions"""
    
    def __init__(self, schema_info: str):
        """
        Initialize validator with schema info
        
        Args:
            schema_info: String containing table schema information
        """
        self.schema_info = schema_info
        self.columns = self._extract_columns(schema_info)
        self.table_name = self._extract_table_name(schema_info)
    
    def _extract_table_name(self, schema_info: str) -> str:
        """Extract table name from schema info"""
        lines = schema_info.split('\n')
        for line in lines:
            if line.startswith('Table:'):
                return line.replace('Table:', '').strip()
        return 'data'
    
    def _extract_columns(self, schema_info: str) -> Dict[str, str]:
        """Extract column names and types from schema"""
        columns = {}
        lines = schema_info.split('\n')
        for line in lines:
            if '-' in line and '(' in line:
                # Format: "  - column_name (type)"
                parts = line.strip('- ').split('(')
                if len(parts) == 2:
                    col_name = parts[0].strip()
                    col_type = parts[1].rstrip(')').strip()
                    columns[col_name.lower()] = col_type
        return columns
    
    def find_similar_columns(self, query_column: str, threshold: float = 0.6) -> List[Tuple[str, float]]:
        """
        Find similar column names using string similarity
        
        Args:
            query_column: Column name from query
            threshold: Similarity threshold (0-1)
        
        Returns:
            List of tuples (column_name, similarity_score)
        """
        query_col_lower = query_column.lower()
        matches = []
        
        for col in self.columns.keys():
            similarity = difflib.SequenceMatcher(None, query_col_lower, col).ratio()
            if similarity >= threshold:
                matches.append((col, similarity))
        
        return sorted(matches, key=lambda x: x[1], reverse=True)
    
    def validate_query(self, sql_query: str) -> Dict:
        """
        Validate SQL query against schema
        
        Returns:
            Dict with:
            - is_valid: bool
            - errors: List[str]
            - warnings: List[str]
            - suggestions: Dict[str, List[str]]
        """
        result = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'suggestions': {}
        }
        
        sql_lower = sql_query.lower()
        
        # Extract columns used in query
        query_columns = self._extract_query_columns(sql_query)
        
        # Check if columns exist
        for col in query_columns:
            col_lower = col.lower()
            if col_lower not in self.columns:
                if col_lower not in ['*', 'count', 'sum', 'avg', 'max', 'min', 'distinct']:
                    result['is_valid'] = False
                    result['errors'].append(f"Column '{col}' not found in schema")
                    
                    # Find suggestions
                    suggestions = self.find_similar_columns(col)
                    if suggestions:
                        result['suggestions'][col] = [s[0] for s in suggestions[:3]]
        
        # Check table name
        if self.table_name.lower() not in sql_lower:
            result['warnings'].append(f"Query doesn't reference table '{self.table_name}'")
        
        # Check for suspicious patterns
        if 'drop' in sql_lower or 'delete' in sql_lower or 'update' in sql_lower:
            result['is_valid'] = False
            result['errors'].append("Only SELECT queries are allowed")
        
        return result
    
    def _extract_query_columns(self, sql_query: str) -> List[str]:
        """Extract column names from SELECT query"""
        columns = []
        
        # Simple extraction - look for names after SELECT/WHERE/GROUP BY/ORDER BY
        sql_upper = sql_query.upper()
        
        # Find SELECT clause
        select_idx = sql_upper.find('SELECT')
        if select_idx != -1:
            from_idx = sql_upper.find('FROM', select_idx)
            if from_idx == -1:
                from_idx = len(sql_query)
            
            select_clause = sql_query[select_idx + 6:from_idx]
            
            # Split by comma and extract column names
            parts = select_clause.split(',')
            for part in parts:
                part = part.strip()
                # Remove function names and operators
                col = part.split('(')[-1].rstrip(')')
                col = col.split()[-1]  # Get last word
                
                if col and col != '*':
                    columns.append(col)
        
        return columns
    
    def get_recovery_suggestion(self, error_msg: str) -> str:
        """
        Generate recovery suggestion based on error
        
        Args:
            error_msg: Original error message
        
        Returns:
            Suggestion string
        """
        if "no such column" in error_msg.lower():
            return "Please check if the column name is correct. Use 'Show table schema' to see available columns."
        elif "syntax error" in error_msg.lower():
            return "Please check your SQL syntax. Make sure table and column names are quoted if they contain spaces."
        else:
            return f"Error: {error_msg}. Try rephrasing your question or check the schema."
