"""
Simple test script to verify the Oracle Sequence Dependency Mapper.

This script tests the mapper against the example DDL files.
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from file_manager import DDLFileManager
from sanitizer import OracleSanitizer
from sequence_registry import SequenceRegistry
from dependency_mapper import DependencyMapper
from report_generator import ReportGenerator


def run_test():
    """Run a simple test of the mapper."""
    print("Testing Oracle Sequence Dependency Mapper...")
    print("=" * 60)
    
    # Get the test data directory
    test_dir = Path(__file__).parent / "test_data"
    
    if not test_dir.exists():
        print(f"Error: Test data directory not found: {test_dir}")
        return False
    
    # Initialize components
    file_manager = DDLFileManager(str(test_dir))
    sanitizer = OracleSanitizer()
    registry = SequenceRegistry()
    mapper = DependencyMapper(registry)
    report_gen = ReportGenerator()
    
    # Get all SQL files
    sql_files = list(file_manager.get_sql_files())
    print(f"\nFound {len(sql_files)} test files")
    
    # Pass 1: Extract sequences
    print("\nPass 1: Extracting sequence definitions...")
    for file_path in sql_files:
        raw_sql = file_manager.read_file(file_path)
        clean_sql = sanitizer.remove_comments(raw_sql)
        registry.extract_definitions(clean_sql, str(file_path))
    
    sequences = registry.get_all_sequences()
    print(f"Found {len(sequences)} sequences: {sorted(sequences)}")
    
    # Pass 2: Map usage
    print("\nPass 2: Mapping sequence usage...")
    all_usages = []
    for file_path in sql_files:
        raw_sql = file_manager.read_file(file_path)
        usages = mapper.analyze_file(raw_sql, str(file_path))
        all_usages.extend(usages)
    
    print(f"Found {len(all_usages)} sequence usages")
    
    # Generate report
    print("\nGenerating report...")
    dependency_map = report_gen.build_dependency_map(all_usages)
    
    # Display summary
    print("\n" + "=" * 60)
    print("TEST RESULTS")
    print("=" * 60)
    
    report_gen.print_summary(dependency_map)
    
    # Save to test output file
    output_file = Path(__file__).parent / "test_output.json"
    report_gen.export_json(dependency_map, str(output_file))
    
    print(f"\n✓ Test complete! Results saved to: {output_file}")
    
    return True


if __name__ == "__main__":
    success = run_test()
    sys.exit(0 if success else 1)

