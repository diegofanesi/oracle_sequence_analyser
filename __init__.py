"""
Oracle Sequence Dependency Mapper

A tool for mapping Oracle sequences to their associated tables.
"""

__version__ = "1.0.0"
__author__ = "Oracle Dependency Analysis Team"
__description__ = "Static analysis tool for Oracle sequence dependencies"

from .data_structures import Token, SequenceUsage, ContextType
from .file_manager import DDLFileManager
from .sanitizer import OracleSanitizer
from .sequence_registry import SequenceRegistry
from .dependency_mapper import DependencyMapper
from .report_generator import ReportGenerator

__all__ = [
    'Token',
    'SequenceUsage',
    'ContextType',
    'DDLFileManager',
    'OracleSanitizer',
    'SequenceRegistry',
    'DependencyMapper',
    'ReportGenerator',
]

