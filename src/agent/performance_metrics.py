"""
Performance Metrics Module
Calculates and analyzes query performance using matrices
"""
import time
import numpy as np
import pandas as pd
from typing import Dict, List, Any
from dataclasses import dataclass, asdict
import sqlite3


@dataclass
class QueryMetrics:
    """Data class to store query performance metrics"""
    execution_time: float  # seconds
    rows_returned: int
    result_size_kb: float
    query_complexity_score: float  # 0-100
    estimated_memory_usage_mb: float
    execution_timestamp: str
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)


class PerformanceCalculator:
    """Calculates query performance metrics using matrix analysis"""
    
    def __init__(self):
        """Initialize performance calculator"""
        self.metrics_history: List[QueryMetrics] = []
        self.performance_matrix = None
    
    def calculate_metrics(self, sql_query: str, conn: sqlite3.Connection, 
                         result_df: pd.DataFrame, execution_time: float) -> QueryMetrics:
        """
        Calculate comprehensive performance metrics
        
        Args:
            sql_query: The SQL query executed
            conn: SQLite connection
            result_df: Result dataframe
            execution_time: Execution time in seconds
        
        Returns:
            QueryMetrics object with all metrics
        """
        from datetime import datetime
        
        # Basic metrics
        rows_returned = len(result_df)
        result_size_kb = result_df.memory_usage(deep=True).sum() / 1024
        
        # Query complexity score (0-100)
        complexity_score = self._calculate_complexity_score(sql_query, result_df)
        
        # Estimated memory usage
        memory_mb = (result_df.memory_usage(deep=True).sum()) / (1024 * 1024)
        
        metrics = QueryMetrics(
            execution_time=round(execution_time, 4),
            rows_returned=rows_returned,
            result_size_kb=round(result_size_kb, 2),
            query_complexity_score=complexity_score,
            estimated_memory_usage_mb=round(memory_mb, 2),
            execution_timestamp=datetime.now().isoformat()
        )
        
        self.metrics_history.append(metrics)
        return metrics
    
    def _calculate_complexity_score(self, sql_query: str, result_df: pd.DataFrame) -> float:
        """
        Calculate query complexity on 0-100 scale
        
        Based on:
        - Query length
        - Number of operations (JOIN, GROUP BY, ORDER BY, etc.)
        - Result set size
        - Number of columns
        """
        score = 10.0  # Base score
        
        sql_upper = sql_query.upper()
        
        # Operation complexity
        operations = {
            'JOIN': 15,
            'GROUP BY': 12,
            'ORDER BY': 8,
            'DISTINCT': 10,
            'HAVING': 8,
            'UNION': 15,
            'SUBQUERY': 20,  # Check for nested SELECT
            'WHERE': 5,
            'LIMIT': 2
        }
        
        for op, weight in operations.items():
            if op in sql_upper:
                score += weight
        
        # Result size complexity
        rows = len(result_df)
        if rows > 10000:
            score += 15
        elif rows > 1000:
            score += 10
        elif rows > 100:
            score += 5
        
        # Column complexity
        num_columns = len(result_df.columns)
        if num_columns > 10:
            score += 10
        elif num_columns > 5:
            score += 5
        
        # Cap at 100
        return min(100.0, score)
    
    def create_performance_matrix(self) -> np.ndarray:
        """
        Create a matrix of all performance metrics for analysis
        
        Returns:
            Numpy array of shape (n_queries, n_metrics)
            Rows: different queries
            Columns: [execution_time, rows_returned, result_size, complexity, memory]
        """
        if not self.metrics_history:
            return np.array([]).reshape(0, 5)
        
        matrix = np.zeros((len(self.metrics_history), 5))
        
        for i, metrics in enumerate(self.metrics_history):
            matrix[i] = [
                metrics.execution_time,
                metrics.rows_returned,
                metrics.result_size_kb,
                metrics.query_complexity_score,
                metrics.estimated_memory_usage_mb
            ]
        
        self.performance_matrix = matrix
        return matrix
    
    def get_performance_analysis(self) -> Dict[str, Any]:
        """
        Perform statistical analysis on performance metrics
        
        Returns:
            Dict with statistical analysis
        """
        if not self.metrics_history:
            return {'error': 'No metrics available'}
        
        matrix = self.create_performance_matrix()
        
        analysis = {
            'query_count': len(self.metrics_history),
            'execution_time': {
                'avg': float(np.mean(matrix[:, 0])),
                'min': float(np.min(matrix[:, 0])),
                'max': float(np.max(matrix[:, 0])),
                'std': float(np.std(matrix[:, 0]))
            },
            'rows_returned': {
                'avg': float(np.mean(matrix[:, 1])),
                'min': float(np.min(matrix[:, 1])),
                'max': float(np.max(matrix[:, 1]))
            },
            'result_size': {
                'avg_kb': float(np.mean(matrix[:, 2])),
                'total_kb': float(np.sum(matrix[:, 2]))
            },
            'complexity': {
                'avg_score': float(np.mean(matrix[:, 3])),
                'min_score': float(np.min(matrix[:, 3])),
                'max_score': float(np.max(matrix[:, 3]))
            },
            'memory': {
                'avg_mb': float(np.mean(matrix[:, 4])),
                'total_mb': float(np.sum(matrix[:, 4]))
            }
        }
        
        return analysis
    
    def compare_queries(self, metrics1: QueryMetrics, metrics2: QueryMetrics) -> Dict[str, Any]:
        """
        Compare two query executions
        
        Returns:
            Dict with comparison results and improvements
        """
        comparison = {
            'execution_time': {
                'query1': metrics1.execution_time,
                'query2': metrics2.execution_time,
                'improvement_percent': round(
                    ((metrics1.execution_time - metrics2.execution_time) / metrics1.execution_time * 100),
                    2
                ) if metrics1.execution_time > 0 else 0,
                'faster': 'Query 2' if metrics2.execution_time < metrics1.execution_time else 'Query 1'
            },
            'memory_usage': {
                'query1_mb': metrics1.estimated_memory_usage_mb,
                'query2_mb': metrics2.estimated_memory_usage_mb,
                'difference_mb': round(
                    metrics1.estimated_memory_usage_mb - metrics2.estimated_memory_usage_mb,
                    2
                )
            },
            'result_rows': {
                'query1': metrics1.rows_returned,
                'query2': metrics2.rows_returned
            }
        }
        
        return comparison
    
    def get_recommendations(self, metrics: QueryMetrics, sql_query: str) -> List[str]:
        """
        Get optimization recommendations based on metrics
        
        Returns:
            List of recommendations
        """
        recommendations = []
        
        # Execution time recommendations
        if metrics.execution_time > 1.0:
            recommendations.append(
                f"⚠️ Query took {metrics.execution_time}s. Consider adding indexes or limiting result set."
            )
        
        # Result size recommendations
        if metrics.result_size_kb > 1024:
            recommendations.append(
                f"📊 Large result set ({metrics.result_size_kb}KB). Consider filtering or aggregating data."
            )
        
        # Complexity recommendations
        if metrics.query_complexity_score > 70:
            recommendations.append(
                f"🔧 High query complexity ({metrics.query_complexity_score}/100). Consider breaking into simpler queries."
            )
        
        # Row count recommendations
        if metrics.rows_returned > 10000:
            recommendations.append(
                f"📈 Large result set ({metrics.rows_returned} rows). Consider pagination or sampling."
            )
        
        # Memory recommendations
        if metrics.estimated_memory_usage_mb > 100:
            recommendations.append(
                f"💾 High memory usage ({metrics.estimated_memory_usage_mb}MB). Consider reducing columns selected."
            )
        
        # Add pattern-based recommendations
        if 'JOIN' in sql_query.upper() and metrics.rows_returned > 5000:
            recommendations.append(
                "🔗 Complex JOIN with large result. Verify all joins are necessary."
            )
        
        if recommendations:
            return recommendations
        else:
            return ["✅ Query is efficient! No optimization recommendations at this time."]
    
    def reset_history(self):
        """Clear metrics history"""
        self.metrics_history = []
        self.performance_matrix = None
