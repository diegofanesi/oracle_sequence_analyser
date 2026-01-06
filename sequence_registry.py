"""
Sequence Registry for Oracle Sequence Dependency Mapper.

This module implements Pass 1 of the analysis:
- Identifies all CREATE SEQUENCE statements
- Maintains a registry of known sequences
- Provides fast lookup for sequence name validation
"""

import logging
import sqlglot
from sqlglot import exp, parse_one
from typing import Set, List
from data_structures import Token
import threading

logger = logging.getLogger(__name__)


class SequenceRegistry:
    """
    Maintains a registry of all defined sequences in the codebase.
    
    This class performs the first pass through the DDL files to identify
    all sequence definitions before attempting to map their usage.
    """
    
    def __init__(self):
        """Initialize an empty sequence registry with thread safety."""
        self._sequences: Set[str] = set()
        self._lock = threading.Lock()  # Thread-safe access to registry
        logger.info("Initialized SequenceRegistry")
    
    def extract_definitions(self, raw_sql: str, file_name: str) -> None:
        """
        Extract sequence definitions from SQL code using sqlglot parser.
        
        This method looks for CREATE SEQUENCE statements and adds
        the sequence names to the internal registry.
        
        Args:
            raw_sql: SQL code to parse
            file_name: Name of the source file (for logging)
        """
        try:
            # Parse SQL with Oracle dialect
            statements = sqlglot.parse(raw_sql, read='oracle')
            
            for statement in statements:
                if statement is None:
                    continue
                
                # Look for CREATE statements
                for create_stmt in statement.find_all(exp.Create):
                    # Check if it's a CREATE SEQUENCE
                    if isinstance(create_stmt.this, exp.Schema):
                        # Get the sequence name
                        for table_ref in create_stmt.find_all(exp.Table):
                            seq_name = self._extract_name(table_ref)
                            if seq_name and self._is_sequence_create(create_stmt):
                                self._sequences.add(seq_name.upper())
                                logger.info(f"Found sequence definition: {seq_name} in {file_name}")
                
                # Alternative pattern: Look for "CREATE SEQUENCE" explicitly in SQL text
                # This is a fallback for cases where sqlglot might not parse perfectly
                self._fallback_extract(raw_sql, file_name)
                
        except Exception as e:
            logger.warning(f"Failed to parse {file_name} for sequence definitions: {e}")
            # Use fallback extraction
            self._fallback_extract(raw_sql, file_name)
    
    def _is_sequence_create(self, create_stmt: exp.Create) -> bool:
        """
        Check if a CREATE statement is creating a sequence.
        
        Args:
            create_stmt: The CREATE statement to check
            
        Returns:
            True if this creates a sequence, False otherwise
        """
        # Check if 'SEQUENCE' keyword appears in the statement
        sql_text = create_stmt.sql(dialect='oracle')
        return 'SEQUENCE' in sql_text.upper()
    
    def _fallback_extract(self, raw_sql: str, file_name: str) -> None:
        """
        Fallback method using regex pattern matching.
        
        This is used when sqlglot parsing fails or as a safety net.
        
        Args:
            raw_sql: SQL code to search
            file_name: Name of the source file (for logging)
        """
        import re
        
        # Pattern: CREATE SEQUENCE with optional quoted identifiers
        # Matches: CREATE SEQUENCE schema.name or "schema"."name" or combinations
        pattern = r'\bCREATE\s+SEQUENCE\s+(?:"?(\w+)"?\.)?"?(\w+)"?'
        
        for match in re.finditer(pattern, raw_sql, re.IGNORECASE):
            schema = match.group(1)
            seq_name = match.group(2)
            
            # Use fully qualified name if schema is present
            if schema:
                full_name = f"{schema.upper()}.{seq_name.upper()}"
            else:
                full_name = seq_name.upper()
            
            if full_name not in self._sequences:
                self._sequences.add(full_name)
                logger.info(f"Found sequence definition (fallback): {full_name} in {file_name}")
    
    def _extract_name(self, table_ref: exp.Table) -> str:
        """
        Extract the name from a Table reference node.
        
        Args:
            table_ref: sqlglot Table expression
            
        Returns:
            The extracted name as a string
        """
        if hasattr(table_ref, 'name'):
            return str(table_ref.name)
        return str(table_ref)
    
    def get_all_sequences(self) -> Set[str]:
        """
        Get all registered sequence names (thread-safe).
        
        Returns:
            Set of sequence names (normalized to uppercase)
        """
        with self._lock:
            return self._sequences.copy()
    
    def exists(self, sequence_name: str) -> bool:
        """
        Check if a sequence name exists in the registry (thread-safe).
        
        Args:
            sequence_name: Name to check
            
        Returns:
            True if the sequence is registered, False otherwise
        """
        # Normalize to uppercase for comparison
        normalized = sequence_name.upper()
        
        with self._lock:
            # Check exact match
            if normalized in self._sequences:
                return True
            
            # Check if it's a qualified name match (handle schema prefixes)
            for seq in self._sequences:
                if seq.endswith('.' + normalized) or normalized.endswith('.' + seq.split('.')[-1]):
                    return True
        
        return False
    
    def get_sequence_count(self) -> int:
        """
        Get the total number of sequences registered (thread-safe).
        
        Returns:
            Count of sequences
        """
        with self._lock:
            return len(self._sequences)

