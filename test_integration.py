"""
Integration Tests for Oracle Sequence Dependency Mapper

This module tests the complete workflow end-to-end.
"""

import unittest
import tempfile
import shutil
import json
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from file_manager import DDLFileManager
from sanitizer import OracleSanitizer
from sequence_registry import SequenceRegistry
from dependency_mapper import DependencyMapper
from report_generator import ReportGenerator


class TestEndToEndWorkflow(unittest.TestCase):
    """Test complete analysis workflow."""
    
    def setUp(self):
        """Create temporary directory with test DDL files."""
        self.temp_dir = tempfile.mkdtemp()
        self.test_files = []
        
        # Create test SQL file 1: Basic sequences and usage
        file1 = Path(self.temp_dir) / "sequences.sql"
        file1.write_text("""
-- Create sequences
CREATE SEQUENCE seq_customer_id START WITH 1000 INCREMENT BY 1;
CREATE SEQUENCE seq_order_id START WITH 5000 INCREMENT BY 1;

-- Create tables with defaults
CREATE TABLE customers (
    customer_id NUMBER DEFAULT seq_customer_id.NEXTVAL PRIMARY KEY,
    customer_name VARCHAR2(100) NOT NULL,
    email VARCHAR2(100)
);

CREATE TABLE orders (
    order_id NUMBER PRIMARY KEY,
    customer_id NUMBER REFERENCES customers(customer_id),
    order_date DATE DEFAULT SYSDATE
);
        """)
        self.test_files.append(file1)
        
        # Create test SQL file 2: INSERT/UPDATE usage
        file2 = Path(self.temp_dir) / "dml.sql"
        file2.write_text("""
-- INSERT with sequence
INSERT INTO customers (customer_id, customer_name, email)
VALUES (seq_customer_id.NEXTVAL, 'John Doe', 'john@example.com');

-- INSERT into orders
INSERT INTO orders (order_id, customer_id, order_date)
VALUES (seq_order_id.NEXTVAL, 1001, SYSDATE);

-- UPDATE with sequence (unusual but valid)
UPDATE orders SET order_id = seq_order_id.NEXTVAL WHERE order_id IS NULL;
        """)
        self.test_files.append(file2)
        
        # Create test SQL file 3: Triggers
        file3 = Path(self.temp_dir) / "triggers.sql"
        file3.write_text("""
-- Trigger using sequence
CREATE OR REPLACE TRIGGER trg_customer_id
BEFORE INSERT ON customers
FOR EACH ROW
BEGIN
    IF :new.customer_id IS NULL THEN
        :new.customer_id := seq_customer_id.NEXTVAL;
    END IF;
END;
/
        """)
        self.test_files.append(file3)
        
        # Create test SQL file 4: Unresolved usage
        file4 = Path(self.temp_dir) / "procedures.sql"
        file4.write_text("""
-- Procedure with sequence (will be unresolved)
CREATE OR REPLACE PROCEDURE create_customer(p_name VARCHAR2) AS
    v_id NUMBER;
BEGIN
    v_id := seq_customer_id.NEXTVAL;
    -- This will be flagged as unresolved
    INSERT INTO customers VALUES (v_id, p_name, NULL);
END;
/
        """)
        self.test_files.append(file4)
    
    def tearDown(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.temp_dir)
    
    def test_complete_analysis_workflow(self):
        """Test the complete two-pass analysis workflow."""
        # Initialize components
        file_manager = DDLFileManager(self.temp_dir)
        sanitizer = OracleSanitizer()
        registry = SequenceRegistry()
        
        # Pass 1: Extract sequences
        sql_files = list(file_manager.get_sql_files())
        self.assertEqual(len(sql_files), 4)
        
        for file_path in sql_files:
            raw_sql = file_manager.read_file(file_path)
            clean_sql = sanitizer.remove_comments(raw_sql)
            registry.extract_definitions(clean_sql, str(file_path))
        
        # Verify sequences were found
        sequences = registry.get_all_sequences()
        self.assertEqual(len(sequences), 2)
        self.assertTrue(registry.exists("seq_customer_id"))
        self.assertTrue(registry.exists("seq_order_id"))
        
        # Pass 2: Map usage
        mapper = DependencyMapper(registry)
        all_usages = []
        
        for file_path in sql_files:
            raw_sql = file_manager.read_file(file_path)
            usages = mapper.analyze_file(raw_sql, str(file_path))
            all_usages.extend(usages)
        
        # Verify usages were found
        self.assertGreater(len(all_usages), 0)
        
        # Generate report
        report_gen = ReportGenerator()
        dependency_map = report_gen.build_dependency_map(all_usages)
        
        # Verify report structure
        self.assertIn("summary", dependency_map)
        self.assertIn("mappings", dependency_map)
        self.assertIn("unresolved_usages", dependency_map)
        
        # Verify we found mappings
        self.assertGreater(len(dependency_map["mappings"]), 0)
        
        # Verify sequences are mapped to correct tables
        seq_customer_mapping = next(
            (m for m in dependency_map["mappings"] if "CUSTOMER" in m["sequence_name"]),
            None
        )
        self.assertIsNotNone(seq_customer_mapping)
        self.assertTrue(
            any("CUSTOMER" in table for table in seq_customer_mapping["used_in_tables"])
        )
    
    def test_json_export_and_reload(self):
        """Test exporting to JSON and reloading."""
        # Run analysis
        file_manager = DDLFileManager(self.temp_dir)
        sanitizer = OracleSanitizer()
        registry = SequenceRegistry()
        
        for file_path in file_manager.get_sql_files():
            raw_sql = file_manager.read_file(file_path)
            clean_sql = sanitizer.remove_comments(raw_sql)
            registry.extract_definitions(clean_sql, str(file_path))
        
        mapper = DependencyMapper(registry)
        all_usages = []
        
        for file_path in file_manager.get_sql_files():
            raw_sql = file_manager.read_file(file_path)
            usages = mapper.analyze_file(raw_sql, str(file_path))
            all_usages.extend(usages)
        
        report_gen = ReportGenerator()
        dependency_map = report_gen.build_dependency_map(all_usages)
        
        # Export to JSON
        output_file = Path(self.temp_dir) / "output.json"
        report_gen.export_json(dependency_map, str(output_file))
        
        # Verify file exists
        self.assertTrue(output_file.exists())
        
        # Reload and verify structure
        with open(output_file, 'r') as f:
            loaded_data = json.load(f)
        
        self.assertEqual(loaded_data["summary"], dependency_map["summary"])
        self.assertEqual(len(loaded_data["mappings"]), len(dependency_map["mappings"]))
    
    def test_comment_handling(self):
        """Test that comments are properly ignored."""
        # Create file with sequences in comments
        file_with_comments = Path(self.temp_dir) / "comments.sql"
        file_with_comments.write_text("""
CREATE SEQUENCE seq_real START WITH 1;

-- This is a comment: seq_fake_single.NEXTVAL should be ignored

/* 
 * Multi-line comment
 * seq_fake_multi.NEXTVAL should also be ignored
 */

INSERT INTO test_table VALUES (seq_real.NEXTVAL);
        """)
        
        # Run analysis
        file_manager = DDLFileManager(self.temp_dir)
        sanitizer = OracleSanitizer()
        registry = SequenceRegistry()
        
        raw_sql = file_manager.read_file(file_with_comments)
        clean_sql = sanitizer.remove_comments(raw_sql)
        
        # Verify comments are removed
        self.assertNotIn("seq_fake_single", clean_sql)
        self.assertNotIn("seq_fake_multi", clean_sql)
        self.assertIn("seq_real", clean_sql)
        
        # Verify only real sequence is registered
        registry.extract_definitions(clean_sql, str(file_with_comments))
        self.assertTrue(registry.exists("seq_real"))
        self.assertFalse(registry.exists("seq_fake_single"))
        self.assertFalse(registry.exists("seq_fake_multi"))
    
    def test_multiple_tables_same_sequence(self):
        """Test sequence used in multiple tables."""
        # Create file with same sequence used in multiple tables
        multi_table_file = Path(self.temp_dir) / "multi_table.sql"
        multi_table_file.write_text("""
CREATE SEQUENCE seq_shared START WITH 1;

INSERT INTO table1 (id, data) VALUES (seq_shared.NEXTVAL, 'data1');
INSERT INTO table2 (id, data) VALUES (seq_shared.NEXTVAL, 'data2');
INSERT INTO table3 (id, data) VALUES (seq_shared.NEXTVAL, 'data3');
        """)
        
        # Run analysis
        file_manager = DDLFileManager(self.temp_dir)
        sanitizer = OracleSanitizer()
        registry = SequenceRegistry()
        
        raw_sql = file_manager.read_file(multi_table_file)
        clean_sql = sanitizer.remove_comments(raw_sql)
        registry.extract_definitions(clean_sql, str(multi_table_file))
        
        mapper = DependencyMapper(registry)
        usages = mapper.analyze_file(raw_sql, str(multi_table_file))
        
        report_gen = ReportGenerator()
        dependency_map = report_gen.build_dependency_map(usages)
        
        # Find the shared sequence mapping
        shared_mapping = next(
            (m for m in dependency_map["mappings"] if "SHARED" in m["sequence_name"]),
            None
        )
        
        if shared_mapping:
            # Should have multiple tables
            self.assertGreaterEqual(len(shared_mapping["used_in_tables"]), 2)


class TestRealWorldScenarios(unittest.TestCase):
    """Test realistic Oracle DDL scenarios."""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_complex_trigger_scenario(self):
        """Test complex trigger with multiple sequences."""
        test_file = Path(self.temp_dir) / "complex.sql"
        test_file.write_text("""
CREATE SEQUENCE seq_pk START WITH 1;
CREATE SEQUENCE seq_audit START WITH 1;

CREATE TABLE main_table (
    id NUMBER PRIMARY KEY,
    audit_id NUMBER,
    data VARCHAR2(100)
);

CREATE OR REPLACE TRIGGER trg_complex
BEFORE INSERT ON main_table
FOR EACH ROW
BEGIN
    :new.id := seq_pk.NEXTVAL;
    :new.audit_id := seq_audit.NEXTVAL;
END;
/
        """)
        
        # Analyze
        file_manager = DDLFileManager(self.temp_dir)
        sanitizer = OracleSanitizer()
        registry = SequenceRegistry()
        
        raw_sql = file_manager.read_file(test_file)
        clean_sql = sanitizer.remove_comments(raw_sql)
        registry.extract_definitions(clean_sql, str(test_file))
        
        mapper = DependencyMapper(registry)
        usages = mapper.analyze_file(raw_sql, str(test_file))
        
        # Should find both sequences
        self.assertTrue(registry.exists("seq_pk"))
        self.assertTrue(registry.exists("seq_audit"))
        
        # Should have usages
        self.assertGreater(len(usages), 0)
    
    def test_no_sequences_scenario(self):
        """Test handling files with no sequences."""
        test_file = Path(self.temp_dir) / "no_seq.sql"
        test_file.write_text("""
CREATE TABLE simple_table (
    id NUMBER PRIMARY KEY,
    data VARCHAR2(100)
);

INSERT INTO simple_table VALUES (1, 'test');
        """)
        
        # Analyze
        file_manager = DDLFileManager(self.temp_dir)
        registry = SequenceRegistry()
        
        raw_sql = file_manager.read_file(test_file)
        registry.extract_definitions(raw_sql, str(test_file))
        
        # Should find no sequences
        self.assertEqual(registry.get_sequence_count(), 0)
        
        mapper = DependencyMapper(registry)
        usages = mapper.analyze_file(raw_sql, str(test_file))
        
        # Should have no usages
        self.assertEqual(len(usages), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)

