"""
File System Operations for Oracle Sequence Dependency Mapper.

This module handles:
- Recursive directory traversal
- File filtering by extension
- Safe file reading with encoding fallback
"""

import logging
from pathlib import Path
from typing import Generator, List, Tuple

logger = logging.getLogger(__name__)


class DDLFileManager:
    """Manages file system operations for DDL file discovery and reading."""
    
    # Supported file extensions for Oracle DDL scripts (only .sql by default)
    SUPPORTED_EXTENSIONS = {'.sql'}
    
    # Directories to ignore
    IGNORE_DIRS = {'.git', '__pycache__', 'node_modules', '.svn'}
    
    def __init__(self, root_directory: str):
        """
        Initialize the file manager with a root directory.
        
        Args:
            root_directory: Path to the root directory containing DDL files
            
        Raises:
            ValueError: If the root directory doesn't exist
        """
        self.root_path = Path(root_directory)
        
        if not self.root_path.exists():
            raise ValueError(f"Directory does not exist: {root_directory}")
        
        if not self.root_path.is_dir():
            raise ValueError(f"Path is not a directory: {root_directory}")
        
        logger.info(f"Initialized DDLFileManager with root: {self.root_path}")
    
    def get_sql_files(self) -> Generator[Path, None, None]:
        """
        Recursively walk the directory tree and yield SQL file paths.
        
        Yields:
            Path objects for each SQL file found
        """
        for file_path in self.root_path.rglob('*'):
            # Skip if it's a directory
            if file_path.is_dir():
                continue
            
            # Skip if in an ignored directory
            if any(ignore_dir in file_path.parts for ignore_dir in self.IGNORE_DIRS):
                continue
            
            # Skip hidden files
            if file_path.name.startswith('.'):
                continue
            
            # Check extension
            if file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS:
                logger.debug(f"Found SQL file: {file_path}")
                yield file_path
    
    def get_sql_files_with_size(self) -> List[Tuple[Path, int]]:
        """
        Recursively walk the directory tree and return SQL files with their sizes.
        
        Returns:
            List of tuples (Path, size_in_bytes)
        """
        files_with_sizes = []
        for file_path in self.get_sql_files():
            try:
                file_size = file_path.stat().st_size
                files_with_sizes.append((file_path, file_size))
            except Exception as e:
                logger.warning(f"Could not get size for {file_path}: {e}")
                # Still include the file with size 0
                files_with_sizes.append((file_path, 0))
        return files_with_sizes
    
    def read_file(self, file_path: Path) -> str:
        """
        Read file content with encoding fallback.
        
        Args:
            file_path: Path to the file to read
            
        Returns:
            String content of the file
            
        Raises:
            IOError: If the file cannot be read
        """
        # Try UTF-8 first (most common)
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                logger.debug(f"Read file with UTF-8: {file_path}")
                return content
        except UnicodeDecodeError:
            logger.warning(f"UTF-8 decode failed for {file_path}, trying latin-1")
        
        # Fallback to latin-1 (for legacy Oracle encodings)
        try:
            with open(file_path, 'r', encoding='latin-1') as f:
                content = f.read()
                logger.debug(f"Read file with latin-1: {file_path}")
                return content
        except Exception as e:
            logger.error(f"Failed to read file {file_path}: {e}")
            raise IOError(f"Cannot read file: {file_path}") from e
    
    def count_files(self) -> int:
        """
        Count the total number of SQL files in the directory tree.
        
        Returns:
            Number of SQL files found
        """
        return sum(1 for _ in self.get_sql_files())
    
    def get_total_size(self, files: List[Path]) -> int:
        """
        Calculate the total size of all files in bytes.
        
        Args:
            files: List of file paths
            
        Returns:
            Total size in bytes
        """
        total_size = 0
        for file_path in files:
            try:
                total_size += file_path.stat().st_size
            except Exception as e:
                logger.warning(f"Could not get size for {file_path}: {e}")
        return total_size
    
    def format_size(self, size_bytes: int) -> str:
        """
        Format bytes to human-readable size.
        
        Args:
            size_bytes: Size in bytes
            
        Returns:
            Formatted size string (e.g., "1.5 MB")
        """
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} TB"

