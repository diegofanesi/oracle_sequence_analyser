"""
Data Structures for Oracle Sequence Dependency Mapper.

This module defines the core data structures used throughout the application:
- Token: Represents a single unit of code with location metadata
- SequenceUsage: Records where and how a sequence is used
- ContextType: Enum for categorizing different usage patterns
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class ContextType(Enum):
    """Categorizes the context in which a sequence is used."""
    INSERT = "INSERT"
    UPDATE = "UPDATE"
    DEFAULT = "DEFAULT"
    TRIGGER = "TRIGGER"
    PACKAGE = "PACKAGE"
    PROCEDURE = "PROCEDURE"
    UNRESOLVED = "UNRESOLVED"


@dataclass
class Token:
    """
    Represents a single token in the SQL code.
    
    Attributes:
        value: The actual text of the token
        line_number: Line number where this token appears
        file_name: Source file containing this token
    """
    value: str
    line_number: int
    file_name: str


@dataclass
class SequenceUsage:
    """
    Records a finding where a sequence is used.
    
    Attributes:
        sequence_name: Name of the sequence being used
        table_name: Table where the sequence is used (if determinable)
        context_type: Type of usage context (INSERT, UPDATE, etc.)
        file_name: File where the usage was found
        line_number: Line number of the usage
        snippet: Code snippet showing the usage context
    """
    sequence_name: str
    table_name: Optional[str]
    context_type: ContextType
    file_name: str
    line_number: int
    snippet: str

