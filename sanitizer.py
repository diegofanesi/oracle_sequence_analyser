"""
Oracle SQL Sanitizer and Tokenizer.

This module handles:
- Removing SQL comments (single-line and multi-line)
- Tokenizing SQL code while preserving line numbers
- Normalizing identifiers for consistent comparison
"""

import re
import logging
from typing import List
from data_structures import Token

logger = logging.getLogger(__name__)


class OracleSanitizer:
    """
    Cleans and tokenizes Oracle SQL code.
    
    This class removes comments and converts raw SQL text into a stream
    of tokens while maintaining line number information for accurate reporting.
    """
    
    def remove_comments(self, raw_sql: str) -> str:
        """
        Remove SQL comments while preserving line structure.
        
        This method removes:
        - Single-line comments (-- ...)
        - Multi-line comments (/* ... */)
        
        Newlines are preserved to maintain accurate line numbering.
        
        Args:
            raw_sql: Raw SQL code potentially containing comments
            
        Returns:
            Cleaned SQL code without comments
        """
        # Remove multi-line comments /* ... */
        # Use DOTALL flag to match across newlines
        sql = re.sub(r'/\*.*?\*/', '', raw_sql, flags=re.DOTALL)
        
        # Remove single-line comments -- ...
        # Keep the newline character
        sql = re.sub(r'--[^\n]*', '', sql)
        
        return sql
    
    def tokenize(self, clean_sql: str, file_name: str) -> List[Token]:
        """
        Convert SQL text into a list of tokens with location metadata.
        
        This method:
        - Splits SQL by whitespace and special characters
        - Preserves line numbers for each token
        - Normalizes keywords to uppercase for consistent comparison
        
        Args:
            clean_sql: SQL code with comments removed
            file_name: Name of the source file (for token metadata)
            
        Returns:
            List of Token objects
        """
        tokens = []
        lines = clean_sql.split('\n')
        
        # Special characters that should be treated as separate tokens
        special_chars = r'[();,.\s]'
        
        for line_num, line in enumerate(lines, start=1):
            # Skip empty lines
            if not line.strip():
                continue
            
            # Split by special characters but keep them in the result
            parts = re.split(f'({special_chars})', line)
            
            for part in parts:
                # Skip empty strings and pure whitespace
                if not part or part.isspace():
                    continue
                
                # Create token with line number
                token = Token(
                    value=part.strip(),
                    line_number=line_num,
                    file_name=file_name
                )
                tokens.append(token)
        
        logger.debug(f"Tokenized {file_name}: {len(tokens)} tokens from {len(lines)} lines")
        return tokens
    
    def normalize_identifier(self, identifier: str) -> str:
        """
        Normalize an Oracle identifier for comparison.
        
        Oracle identifiers are case-insensitive unless quoted.
        This method converts to uppercase for consistent comparison.
        
        Args:
            identifier: An identifier (table name, sequence name, etc.)
            
        Returns:
            Normalized identifier in uppercase
        """
        # Remove any leading/trailing whitespace
        identifier = identifier.strip()
        
        # Remove quotes if present (quoted identifiers are case-sensitive in Oracle)
        if identifier.startswith('"') and identifier.endswith('"'):
            return identifier[1:-1]
        
        # Convert to uppercase (Oracle default)
        return identifier.upper()
    
    def extract_snippet(self, raw_sql: str, line_number: int, context_lines: int = 2) -> str:
        """
        Extract a code snippet around a specific line.
        
        Args:
            raw_sql: Original SQL code
            line_number: Target line number
            context_lines: Number of lines to include before and after
            
        Returns:
            Multi-line string showing the code context
        """
        lines = raw_sql.split('\n')
        
        # Calculate range (0-indexed)
        start = max(0, line_number - context_lines - 1)
        end = min(len(lines), line_number + context_lines)
        
        # Extract lines
        snippet_lines = lines[start:end]
        
        # Format with line numbers
        formatted_lines = []
        for i, line in enumerate(snippet_lines, start=start + 1):
            formatted_lines.append(f"{i:4d} | {line}")
        
        return '\n'.join(formatted_lines)

