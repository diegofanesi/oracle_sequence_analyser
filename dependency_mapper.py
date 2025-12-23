"""
Dependency Mapper for Oracle Sequence Dependency Mapper.

This module implements Pass 2 of the analysis:
- Maps sequences to tables using sqlglot AST analysis
- Detects usage in INSERT, UPDATE, DEFAULT, and TRIGGER contexts
- Identifies unresolved usages for manual review
"""

import logging
import re
import sqlglot
from sqlglot import exp
from typing import List, Set, Dict, Tuple
from data_structures import SequenceUsage, ContextType
from sequence_registry import SequenceRegistry

logger = logging.getLogger(__name__)


class DependencyMapper:
    """
    Core logic engine that maps sequences to tables.
    
    Uses sqlglot's AST parsing to identify sequence usage patterns
    and maintain a "safety net" for unresolved cases.
    """
    
    def __init__(self, sequence_registry: SequenceRegistry):
        """
        Initialize the mapper with a populated sequence registry.
        
        Args:
            sequence_registry: Registry containing all known sequences
        """
        self.registry = sequence_registry
        self._resolved_positions: Set[Tuple[str, int]] = set()
        logger.info("Initialized DependencyMapper")
    
    def analyze_file(self, raw_sql: str, file_name: str) -> List[SequenceUsage]:
        """
        Analyze a SQL file for sequence usage.
        
        This is the main entry point that orchestrates all analysis types.
        
        Args:
            raw_sql: SQL code to analyze
            file_name: Name of the source file
            
        Returns:
            List of SequenceUsage objects
        """
        usages = []
        
        # Clear resolved positions for this file
        self._resolved_positions.clear()
        
        try:
            # Parse with sqlglot
            statements = sqlglot.parse(raw_sql, read='oracle')
            
            for statement in statements:
                if statement is None:
                    continue
                
                # Analyze different statement types
                usages.extend(self._analyze_insert(statement, raw_sql, file_name))
                usages.extend(self._analyze_update(statement, raw_sql, file_name))
                usages.extend(self._analyze_table_default(statement, raw_sql, file_name))
                usages.extend(self._analyze_trigger(statement, raw_sql, file_name))
                usages.extend(self._analyze_procedure_package(statement, raw_sql, file_name))
        
        except Exception as e:
            logger.warning(f"Failed to parse {file_name} with sqlglot: {e}")
        
        # Fallback: catch any unresolved sequence mentions
        unresolved = self._detect_unresolved(raw_sql, file_name, usages)
        usages.extend(unresolved)
        
        return usages
    
    def _analyze_insert(self, statement: exp.Expression, raw_sql: str, file_name: str) -> List[SequenceUsage]:
        """
        Analyze INSERT statements for sequence usage.
        
        Pattern: INSERT INTO table_name ... VALUES (..., sequence.NEXTVAL, ...)
        
        Args:
            statement: Parsed SQL statement
            raw_sql: Original SQL text
            file_name: Source file name
            
        Returns:
            List of detected sequence usages
        """
        usages = []
        
        for insert in statement.find_all(exp.Insert):
            try:
                # Get table name
                table_name = self._get_table_name(insert.this)
                
                if not table_name:
                    continue
                
                # Look for sequence references in the VALUES clause or SELECT
                for node in insert.walk():
                    seq_name, line_num = self._extract_sequence_reference(node, raw_sql, file_name)
                    
                    if seq_name:
                        snippet = self._get_snippet(raw_sql, line_num)
                        
                        usage = SequenceUsage(
                            sequence_name=seq_name,
                            table_name=table_name,
                            context_type=ContextType.INSERT,
                            file_name=file_name,
                            line_number=line_num,
                            snippet=snippet
                        )
                        usages.append(usage)
                        self._resolved_positions.add((file_name, line_num))
                        
                        logger.info(f"Mapped sequence {seq_name} to table {table_name} in INSERT (file: {file_name})")
            
            except Exception as e:
                logger.debug(f"Error analyzing INSERT statement: {e}")
        
        return usages
    
    def _analyze_update(self, statement: exp.Expression, raw_sql: str, file_name: str) -> List[SequenceUsage]:
        """
        Analyze UPDATE statements for sequence usage.
        
        Pattern: UPDATE table_name SET column = sequence.NEXTVAL
        
        Args:
            statement: Parsed SQL statement
            raw_sql: Original SQL text
            file_name: Source file name
            
        Returns:
            List of detected sequence usages
        """
        usages = []
        
        for update in statement.find_all(exp.Update):
            try:
                # Get table name
                table_name = self._get_table_name(update.this)
                
                if not table_name:
                    continue
                
                # Look for sequence references in SET clause
                for node in update.walk():
                    seq_name, line_num = self._extract_sequence_reference(node, raw_sql, file_name)
                    
                    if seq_name:
                        snippet = self._get_snippet(raw_sql, line_num)
                        
                        usage = SequenceUsage(
                            sequence_name=seq_name,
                            table_name=table_name,
                            context_type=ContextType.UPDATE,
                            file_name=file_name,
                            line_number=line_num,
                            snippet=snippet
                        )
                        usages.append(usage)
                        self._resolved_positions.add((file_name, line_num))
                        
                        logger.info(f"Mapped sequence {seq_name} to table {table_name} in UPDATE (file: {file_name})")
            
            except Exception as e:
                logger.debug(f"Error analyzing UPDATE statement: {e}")
        
        return usages
    
    def _analyze_table_default(self, statement: exp.Expression, raw_sql: str, file_name: str) -> List[SequenceUsage]:
        """
        Analyze CREATE/ALTER TABLE for DEFAULT clauses with sequences.
        
        Pattern: CREATE TABLE ... (id NUMBER DEFAULT sequence.NEXTVAL, ...)
        
        Args:
            statement: Parsed SQL statement
            raw_sql: Original SQL text
            file_name: Source file name
            
        Returns:
            List of detected sequence usages
        """
        usages = []
        
        # Look for CREATE TABLE
        for create in statement.find_all(exp.Create):
            try:
                table_name = None
                
                # Get table name from CREATE TABLE
                for table_ref in create.find_all(exp.Table):
                    table_name = self._get_table_name(table_ref)
                    break
                
                if not table_name:
                    continue
                
                # Look for DEFAULT expressions with sequences
                for node in create.walk():
                    # Check if node text contains DEFAULT and a sequence
                    node_sql = str(node)
                    if 'DEFAULT' in node_sql.upper():
                        seq_name, line_num = self._extract_sequence_reference(node, raw_sql, file_name)
                        
                        if seq_name:
                            snippet = self._get_snippet(raw_sql, line_num)
                            
                            usage = SequenceUsage(
                                sequence_name=seq_name,
                                table_name=table_name,
                                context_type=ContextType.DEFAULT,
                                file_name=file_name,
                                line_number=line_num,
                                snippet=snippet
                            )
                            usages.append(usage)
                            self._resolved_positions.add((file_name, line_num))
                            
                            logger.info(f"Mapped sequence {seq_name} to table {table_name} in DEFAULT (file: {file_name})")
            
            except Exception as e:
                logger.debug(f"Error analyzing CREATE TABLE statement: {e}")
        
        return usages
    
    def _analyze_trigger(self, statement: exp.Expression, raw_sql: str, file_name: str) -> List[SequenceUsage]:
        """
        Analyze triggers for sequence usage.
        
        Pattern: CREATE TRIGGER ... ON table_name ... sequence.NEXTVAL
        
        Args:
            statement: Parsed SQL statement
            raw_sql: Original SQL text
            file_name: Source file name
            
        Returns:
            List of detected sequence usages
        """
        usages = []
        
        # Use regex to find trigger definitions (sqlglot may not parse triggers perfectly)
        pattern = r'CREATE\s+(?:OR\s+REPLACE\s+)?TRIGGER\s+\w+.*?ON\s+(\w+)'
        
        for match in re.finditer(pattern, raw_sql, re.IGNORECASE | re.DOTALL):
            try:
                table_name = match.group(1).upper()
                trigger_start = match.start()
                
                # Find the end of the trigger (usually marked by END;)
                trigger_end_match = re.search(r'\bEND\s*;', raw_sql[trigger_start:], re.IGNORECASE)
                if trigger_end_match:
                    trigger_body = raw_sql[trigger_start:trigger_start + trigger_end_match.end()]
                else:
                    trigger_body = raw_sql[trigger_start:trigger_start + 1000]  # Limit search
                
                # Look for sequence references in trigger body
                for seq_name in self.registry.get_all_sequences():
                    pattern_seq = rf'\b{re.escape(seq_name)}\.NEXTVAL'
                    
                    for seq_match in re.finditer(pattern_seq, trigger_body, re.IGNORECASE):
                        line_num = raw_sql[:trigger_start + seq_match.start()].count('\n') + 1
                        snippet = self._get_snippet(raw_sql, line_num)
                        
                        usage = SequenceUsage(
                            sequence_name=seq_name,
                            table_name=table_name,
                            context_type=ContextType.TRIGGER,
                            file_name=file_name,
                            line_number=line_num,
                            snippet=snippet
                        )
                        usages.append(usage)
                        self._resolved_positions.add((file_name, line_num))
                        
                        logger.info(f"Mapped sequence {seq_name} to table {table_name} in TRIGGER (file: {file_name})")
            
            except Exception as e:
                logger.debug(f"Error analyzing TRIGGER: {e}")
        
        return usages
    
    def _analyze_procedure_package(self, statement: exp.Expression, raw_sql: str, file_name: str) -> List[SequenceUsage]:
        """
        Analyze procedures and packages for sequence usage.
        
        These are harder to map to specific tables, so we note them
        but may not always determine the target table.
        
        Args:
            statement: Parsed SQL statement
            raw_sql: Original SQL text
            file_name: Source file name
            
        Returns:
            List of detected sequence usages
        """
        # This is a complex case - we'll let the fallback handler catch these
        # unless they're part of an INSERT/UPDATE within the procedure
        return []
    
    def _extract_sequence_reference(self, node: exp.Expression, raw_sql: str, file_name: str) -> Tuple[str, int]:
        """
        Extract sequence name from an AST node if it contains a sequence reference.
        
        Looks for patterns like: sequence_name.NEXTVAL or sequence_name.CURRVAL
        
        Args:
            node: AST node to examine
            raw_sql: Original SQL text (for line number calculation)
            file_name: Source file name
            
        Returns:
            Tuple of (sequence_name, line_number) or (None, 0) if not found
        """
        node_sql = str(node).upper()
        
        # Check each known sequence
        for seq_name in self.registry.get_all_sequences():
            # Pattern: sequence.NEXTVAL or sequence.CURRVAL
            if f"{seq_name}.NEXTVAL" in node_sql or f"{seq_name}.CURRVAL" in node_sql:
                # Estimate line number (this is approximate)
                line_num = self._estimate_line_number(node_sql, raw_sql)
                return seq_name, line_num
        
        return None, 0
    
    def _get_table_name(self, table_ref) -> str:
        """
        Extract table name from a table reference node.
        
        Args:
            table_ref: Table reference from AST
            
        Returns:
            Table name as string, or None if not extractable
        """
        if table_ref is None:
            return None
        
        try:
            if hasattr(table_ref, 'name'):
                return str(table_ref.name).upper()
            else:
                return str(table_ref).upper().split()[0]
        except:
            return None
    
    def _estimate_line_number(self, node_text: str, raw_sql: str) -> int:
        """
        Estimate the line number where a node appears in the original SQL.
        
        Args:
            node_text: Text of the AST node
            raw_sql: Original SQL text
            
        Returns:
            Estimated line number
        """
        # Try to find the node text in the raw SQL
        try:
            # Take a distinctive part of the node
            search_text = node_text[:50] if len(node_text) > 50 else node_text
            pos = raw_sql.upper().find(search_text.upper())
            
            if pos != -1:
                return raw_sql[:pos].count('\n') + 1
        except:
            pass
        
        return 1  # Default to line 1 if estimation fails
    
    def _get_snippet(self, raw_sql: str, line_number: int, context: int = 2) -> str:
        """
        Extract a code snippet around a specific line.
        
        Args:
            raw_sql: Original SQL text
            line_number: Target line number
            context: Number of lines before/after to include
            
        Returns:
            Formatted code snippet
        """
        lines = raw_sql.split('\n')
        start = max(0, line_number - context - 1)
        end = min(len(lines), line_number + context)
        
        snippet_lines = []
        for i in range(start, end):
            prefix = ">>> " if i == line_number - 1 else "    "
            snippet_lines.append(f"{prefix}{lines[i]}")
        
        return '\n'.join(snippet_lines)
    
    def _detect_unresolved(self, raw_sql: str, file_name: str, resolved_usages: List[SequenceUsage]) -> List[SequenceUsage]:
        """
        Safety net: Find any sequence mentions not captured by structured parsing.
        
        This ensures 100% coverage by flagging any sequence usage that
        wasn't resolved to a specific table context.
        
        Args:
            raw_sql: Original SQL text
            file_name: Source file name
            resolved_usages: List of already-resolved usages
            
        Returns:
            List of unresolved sequence usages
        """
        unresolved = []
        
        # Get all resolved positions
        resolved_lines = {(usage.file_name, usage.line_number) for usage in resolved_usages}
        
        # Search for each known sequence in the raw SQL
        for seq_name in self.registry.get_all_sequences():
            # Pattern: sequence_name.NEXTVAL or sequence_name.CURRVAL
            pattern = rf'\b{re.escape(seq_name)}\.(?:NEXTVAL|CURRVAL)\b'
            
            for match in re.finditer(pattern, raw_sql, re.IGNORECASE):
                line_num = raw_sql[:match.start()].count('\n') + 1
                
                # Check if this position was already resolved
                if (file_name, line_num) not in resolved_lines:
                    snippet = self._get_snippet(raw_sql, line_num)
                    
                    usage = SequenceUsage(
                        sequence_name=seq_name,
                        table_name=None,
                        context_type=ContextType.UNRESOLVED,
                        file_name=file_name,
                        line_number=line_num,
                        snippet=snippet
                    )
                    unresolved.append(usage)
                    
                    logger.warning(f"Unresolved usage of sequence {seq_name} at {file_name}:{line_num} - requires manual review")
        
        return unresolved

