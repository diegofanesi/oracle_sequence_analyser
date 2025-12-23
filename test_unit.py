"""
Unit Tests for Oracle Sequence Dependency Mapper

This module contains comprehensive unit tests for all components.
"""

import unittest
import tempfile
import os
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from data_structures import Token, SequenceUsage, ContextType
from file_manager import DDLFileManager
from sanitizer import OracleSanitizer
from sequence_registry import SequenceRegistry
from dependency_mapper import DependencyMapper
from report_generator import ReportGenerator


class TestDataStructures(unittest.TestCase):
    """Test data structure classes."""
    
    def test_token_creation(self):
        """Test Token dataclass creation."""
        token = Token(value="SELECT", line_number=5, file_name="test.sql")
        self.assertEqual(token.value, "SELECT")
        self.assertEqual(token.line_number, 5)
        self.assertEqual(token.file_name, "test.sql")
    
    def test_sequence_usage_creation(self):
        """Test SequenceUsage dataclass creation."""
        usage = SequenceUsage(
            sequence_name="SEQ_TEST",
            table_name="TEST_TABLE",
            context_type=ContextType.INSERT,
            file_name="test.sql",
            line_number=10,
            snippet="INSERT INTO test_table..."
        )
        self.assertEqual(usage.sequence_name, "SEQ_TEST")
        self.assertEqual(usage.table_name, "TEST_TABLE")
        self.assertEqual(usage.context_type, ContextType.INSERT)
    
    def test_context_type_enum(self):
        """Test ContextType enum values."""
        self.assertEqual(ContextType.INSERT.value, "INSERT")
        self.assertEqual(ContextType.UPDATE.value, "UPDATE")
        self.assertEqual(ContextType.UNRESOLVED.value, "UNRESOLVED")


class TestOracleSanitizer(unittest.TestCase):
    """Test SQL sanitization and tokenization."""
    
    def setUp(self):
        self.sanitizer = OracleSanitizer()
    
    def test_remove_single_line_comments(self):
        """Test removal of single-line comments."""
        sql = "SELECT * FROM table; -- This is a comment"
        clean = self.sanitizer.remove_comments(sql)
        self.assertNotIn("This is a comment", clean)
        self.assertIn("SELECT", clean)
    
    def test_remove_multiline_comments(self):
        """Test removal of multi-line comments."""
        sql = """SELECT * FROM table
        /* This is a
           multi-line comment */
        WHERE id = 1;"""
        clean = self.sanitizer.remove_comments(sql)
        self.assertNotIn("multi-line comment", clean)
        self.assertIn("SELECT", clean)
        self.assertIn("WHERE", clean)
    
    def test_tokenize_simple_sql(self):
        """Test tokenization of simple SQL."""
        sql = "SELECT id FROM table;"
        tokens = self.sanitizer.tokenize(sql, "test.sql")
        
        token_values = [t.value for t in tokens]
        self.assertIn("SELECT", token_values)
        self.assertIn("id", token_values)
        self.assertIn("FROM", token_values)
        self.assertIn("table", token_values)
    
    def test_tokenize_preserves_line_numbers(self):
        """Test that tokenization preserves line numbers."""
        sql = "SELECT\nid\nFROM\ntable;"
        tokens = self.sanitizer.tokenize(sql, "test.sql")
        
        # Find the FROM token and check its line number
        from_token = next(t for t in tokens if t.value == "FROM")
        self.assertEqual(from_token.line_number, 3)
    
    def test_normalize_identifier(self):
        """Test identifier normalization."""
        self.assertEqual(self.sanitizer.normalize_identifier("seq_test"), "SEQ_TEST")
        self.assertEqual(self.sanitizer.normalize_identifier("SEQ_TEST"), "SEQ_TEST")
        self.assertEqual(self.sanitizer.normalize_identifier('"CaseSensitive"'), "CaseSensitive")
    
    def test_extract_snippet(self):
        """Test snippet extraction."""
        sql = "Line1\nLine2\nLine3\nLine4\nLine5"
        snippet = self.sanitizer.extract_snippet(sql, 3, context_lines=1)
        self.assertIn("Line2", snippet)
        self.assertIn("Line3", snippet)
        self.assertIn("Line4", snippet)


class TestDDLFileManager(unittest.TestCase):
    """Test file management operations."""
    
    def setUp(self):
        """Create temporary directory structure for testing."""
        self.temp_dir = tempfile.mkdtemp()
        
        # Create test SQL files
        self.sql_file = Path(self.temp_dir) / "test.sql"
        self.sql_file.write_text("SELECT * FROM table;")
        
        self.prc_file = Path(self.temp_dir) / "proc.prc"
        self.prc_file.write_text("CREATE PROCEDURE test AS BEGIN NULL; END;")
        
        # Create a subdirectory with more files
        self.sub_dir = Path(self.temp_dir) / "subdir"
        self.sub_dir.mkdir()
        
        self.nested_sql = self.sub_dir / "nested.sql"
        self.nested_sql.write_text("CREATE TABLE test (id NUMBER);")
        
        # Create a hidden file (should be ignored)
        self.hidden_file = Path(self.temp_dir) / ".hidden.sql"
        self.hidden_file.write_text("Hidden content")
        
        # Create a non-SQL file (should be ignored)
        self.txt_file = Path(self.temp_dir) / "readme.md"
        self.txt_file.write_text("Readme content")
    
    def tearDown(self):
        """Clean up temporary directory."""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_initialization(self):
        """Test FileManager initialization."""
        manager = DDLFileManager(self.temp_dir)
        self.assertEqual(manager.root_path, Path(self.temp_dir))
    
    def test_invalid_directory(self):
        """Test initialization with invalid directory."""
        with self.assertRaises(ValueError):
            DDLFileManager("/nonexistent/path")
    
    def test_get_sql_files(self):
        """Test finding SQL files recursively."""
        manager = DDLFileManager(self.temp_dir)
        files = list(manager.get_sql_files())
        
        # Should find .sql and .prc files, but not hidden or .md files
        file_names = [f.name for f in files]
        self.assertIn("test.sql", file_names)
        self.assertIn("proc.prc", file_names)
        self.assertIn("nested.sql", file_names)
        self.assertNotIn(".hidden.sql", file_names)
        self.assertNotIn("readme.md", file_names)
    
    def test_read_file(self):
        """Test reading file content."""
        manager = DDLFileManager(self.temp_dir)
        content = manager.read_file(self.sql_file)
        self.assertEqual(content, "SELECT * FROM table;")
    
    def test_count_files(self):
        """Test counting SQL files."""
        manager = DDLFileManager(self.temp_dir)
        count = manager.count_files()
        self.assertEqual(count, 3)  # test.sql, proc.prc, nested.sql


class TestSequenceRegistry(unittest.TestCase):
    """Test sequence registry functionality."""
    
    def setUp(self):
        self.registry = SequenceRegistry()
    
    def test_extract_simple_sequence(self):
        """Test extracting a simple CREATE SEQUENCE statement."""
        sql = "CREATE SEQUENCE seq_test START WITH 1 INCREMENT BY 1;"
        self.registry.extract_definitions(sql, "test.sql")
        
        self.assertTrue(self.registry.exists("seq_test"))
        self.assertTrue(self.registry.exists("SEQ_TEST"))
    
    def test_extract_multiple_sequences(self):
        """Test extracting multiple sequences."""
        sql = """
        CREATE SEQUENCE seq_one START WITH 1;
        CREATE SEQUENCE seq_two START WITH 100;
        """
        self.registry.extract_definitions(sql, "test.sql")
        
        self.assertTrue(self.registry.exists("seq_one"))
        self.assertTrue(self.registry.exists("seq_two"))
        self.assertEqual(self.registry.get_sequence_count(), 2)
    
    def test_extract_with_schema(self):
        """Test extracting sequence with schema prefix."""
        sql = "CREATE SEQUENCE myschema.seq_test START WITH 1;"
        self.registry.extract_definitions(sql, "test.sql")
        
        sequences = self.registry.get_all_sequences()
        # Should contain the schema-qualified name
        self.assertTrue(any("SEQ_TEST" in seq for seq in sequences))
    
    def test_nonexistent_sequence(self):
        """Test checking for non-existent sequence."""
        sql = "CREATE SEQUENCE seq_test;"
        self.registry.extract_definitions(sql, "test.sql")
        
        self.assertFalse(self.registry.exists("seq_nonexistent"))
    
    def test_get_all_sequences(self):
        """Test getting all registered sequences."""
        sql = """
        CREATE SEQUENCE seq_one;
        CREATE SEQUENCE seq_two;
        """
        self.registry.extract_definitions(sql, "test.sql")
        
        sequences = self.registry.get_all_sequences()
        self.assertEqual(len(sequences), 2)
        self.assertIsInstance(sequences, set)


class TestDependencyMapper(unittest.TestCase):
    """Test dependency mapping functionality."""
    
    def setUp(self):
        self.registry = SequenceRegistry()
        # Pre-populate registry with test sequences
        self.registry.extract_definitions(
            "CREATE SEQUENCE seq_customer_id; CREATE SEQUENCE seq_order_id;",
            "setup.sql"
        )
        self.mapper = DependencyMapper(self.registry)
    
    def test_insert_detection(self):
        """Test detecting sequence in INSERT statement."""
        sql = """
        INSERT INTO customers (id, name)
        VALUES (seq_customer_id.NEXTVAL, 'John Doe');
        """
        usages = self.mapper.analyze_file(sql, "test.sql")
        
        # Should find at least one usage
        insert_usages = [u for u in usages if u.context_type == ContextType.INSERT]
        self.assertGreater(len(insert_usages), 0)
        
        # Check if sequence was mapped
        seq_names = [u.sequence_name for u in usages]
        self.assertTrue(any("SEQ_CUSTOMER_ID" in name for name in seq_names))
    
    def test_update_detection(self):
        """Test detecting sequence in UPDATE statement."""
        sql = """
        UPDATE orders
        SET order_id = seq_order_id.NEXTVAL
        WHERE order_id IS NULL;
        """
        usages = self.mapper.analyze_file(sql, "test.sql")
        
        # Should detect sequence usage
        seq_names = [u.sequence_name for u in usages]
        self.assertTrue(any("SEQ_ORDER_ID" in name for name in seq_names))
    
    def test_trigger_detection(self):
        """Test detecting sequence in TRIGGER."""
        sql = """
        CREATE OR REPLACE TRIGGER trg_customer_id
        BEFORE INSERT ON customers
        FOR EACH ROW
        BEGIN
            :new.id := seq_customer_id.NEXTVAL;
        END;
        """
        usages = self.mapper.analyze_file(sql, "test.sql")
        
        # Should detect sequence in trigger
        trigger_usages = [u for u in usages if u.context_type == ContextType.TRIGGER]
        self.assertGreater(len(trigger_usages), 0)
    
    def test_unresolved_detection(self):
        """Test detecting unresolved sequence usage."""
        sql = """
        DECLARE
            v_id NUMBER;
        BEGIN
            v_id := seq_customer_id.NEXTVAL;
        END;
        """
        usages = self.mapper.analyze_file(sql, "test.sql")
        
        # Should flag as unresolved since table context is unclear
        unresolved = [u for u in usages if u.context_type == ContextType.UNRESOLVED]
        self.assertGreater(len(unresolved), 0)


class TestReportGenerator(unittest.TestCase):
    """Test report generation functionality."""
    
    def setUp(self):
        self.generator = ReportGenerator()
    
    def test_build_empty_map(self):
        """Test building dependency map with no usages."""
        result = self.generator.build_dependency_map([])
        
        self.assertIn("summary", result)
        self.assertIn("mappings", result)
        self.assertIn("unresolved_usages", result)
        self.assertEqual(len(result["mappings"]), 0)
    
    def test_build_map_with_usages(self):
        """Test building dependency map with sample usages."""
        usages = [
            SequenceUsage(
                sequence_name="SEQ_TEST",
                table_name="TEST_TABLE",
                context_type=ContextType.INSERT,
                file_name="test.sql",
                line_number=10,
                snippet="INSERT INTO test_table..."
            ),
            SequenceUsage(
                sequence_name="SEQ_TEST",
                table_name="TEST_TABLE",
                context_type=ContextType.UPDATE,
                file_name="test.sql",
                line_number=20,
                snippet="UPDATE test_table..."
            ),
        ]
        
        result = self.generator.build_dependency_map(usages)
        
        self.assertEqual(len(result["mappings"]), 1)
        self.assertEqual(result["mappings"][0]["sequence_name"], "SEQ_TEST")
        self.assertIn("TEST_TABLE", result["mappings"][0]["used_in_tables"])
    
    def test_deduplication(self):
        """Test that duplicate mappings are deduplicated."""
        usages = [
            SequenceUsage("SEQ_TEST", "TABLE1", ContextType.INSERT, "test.sql", 1, "..."),
            SequenceUsage("SEQ_TEST", "TABLE1", ContextType.INSERT, "test.sql", 2, "..."),
            SequenceUsage("SEQ_TEST", "TABLE1", ContextType.UPDATE, "test.sql", 3, "..."),
        ]
        
        result = self.generator.build_dependency_map(usages)
        
        # Should have one mapping with TABLE1 appearing once
        self.assertEqual(len(result["mappings"]), 1)
        self.assertEqual(len(result["mappings"][0]["used_in_tables"]), 1)
    
    def test_unresolved_separation(self):
        """Test that unresolved usages are separated."""
        usages = [
            SequenceUsage("SEQ_TEST", "TABLE1", ContextType.INSERT, "test.sql", 1, "..."),
            SequenceUsage("SEQ_TEST", None, ContextType.UNRESOLVED, "test.sql", 10, "..."),
        ]
        
        result = self.generator.build_dependency_map(usages)
        
        self.assertEqual(len(result["mappings"]), 1)
        self.assertEqual(len(result["unresolved_usages"]), 1)
    
    def test_export_json(self):
        """Test JSON export."""
        data = {
            "summary": {"total_sequences_found": 1},
            "mappings": [{"sequence_name": "SEQ_TEST", "used_in_tables": ["TABLE1"]}],
            "unresolved_usages": []
        }
        
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
            temp_file = f.name
        
        try:
            self.generator.export_json(data, temp_file)
            
            # Verify file was created and contains valid JSON
            import json
            with open(temp_file, 'r') as f:
                loaded = json.load(f)
            
            self.assertEqual(loaded["summary"]["total_sequences_found"], 1)
        finally:
            os.unlink(temp_file)


if __name__ == '__main__':
    # Run tests with verbose output
    unittest.main(verbosity=2)

