#!/usr/bin/env python3
"""
Oracle Sequence Dependency Mapper - Main Entry Point

This script analyzes Oracle DDL files to map sequences to tables.
It identifies where sequences are used and flags cases requiring manual review.

Usage:
    python main.py <directory_path> [options]

Example:
    python main.py /path/to/oracle/scripts --output results.json
"""

import argparse
import logging
import sys
from pathlib import Path
from tqdm import tqdm

from file_manager import DDLFileManager
from sanitizer import OracleSanitizer
from sequence_registry import SequenceRegistry
from dependency_mapper import DependencyMapper
from report_generator import ReportGenerator


def setup_logging(verbose: bool = False):
    """
    Configure logging for the application.
    
    Args:
        verbose: If True, set log level to DEBUG; otherwise INFO
    """
    log_level = logging.DEBUG if verbose else logging.INFO
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_format = logging.Formatter('%(levelname)s: %(message)s')
    console_handler.setFormatter(console_format)
    
    # File handler for detailed logs
    file_handler = logging.FileHandler('oracle_mapper.log', mode='w')
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(file_format)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)


def parse_arguments():
    """
    Parse command-line arguments.
    
    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description='Oracle Sequence Dependency Mapper - Analyze DDL files to map sequences to tables',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s /path/to/oracle/scripts
  %(prog)s /path/to/scripts --output dependencies.json
  %(prog)s /path/to/scripts --verbose --detailed
        """
    )
    
    parser.add_argument(
        'directory',
        type=str,
        help='Root directory containing Oracle DDL files'
    )
    
    parser.add_argument(
        '-o', '--output',
        type=str,
        default='sequence_dependencies.json',
        help='Output JSON file path (default: sequence_dependencies.json)'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose logging (DEBUG level)'
    )
    
    parser.add_argument(
        '-d', '--detailed',
        action='store_true',
        help='Print detailed report to console'
    )
    
    return parser.parse_args()


def main():
    """Main execution flow."""
    # Parse arguments
    args = parse_arguments()
    
    # Setup logging
    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)
    
    print("\n" + "="*70)
    print("ORACLE SEQUENCE DEPENDENCY MAPPER")
    print("="*70)
    
    try:
        # Step 1: Initialize File Manager
        logger.info(f"Initializing file manager for directory: {args.directory}")
        file_manager = DDLFileManager(args.directory)
        
        # Count files for progress bar
        print("\n📁 Scanning directory structure...")
        sql_files = list(file_manager.get_sql_files())
        total_files = len(sql_files)
        
        if total_files == 0:
            print(f"⚠️  No SQL files found in {args.directory}")
            print("   Supported extensions: .sql, .txt, .prc, .pkg, .fnc, .trg, .pks, .pkb")
            return 1
        
        print(f"   Found {total_files} SQL files to analyze")
        
        # Step 2: Initialize components
        sanitizer = OracleSanitizer()
        registry = SequenceRegistry()
        mapper = DependencyMapper(registry)
        report_gen = ReportGenerator()
        
        # Step 3: PASS 1 - Extract sequence definitions
        print("\n🔍 Pass 1: Identifying sequence definitions...")
        
        for file_path in tqdm(sql_files, desc="Scanning for sequences", unit="file"):
            try:
                raw_sql = file_manager.read_file(file_path)
                clean_sql = sanitizer.remove_comments(raw_sql)
                registry.extract_definitions(clean_sql, str(file_path))
            
            except Exception as e:
                logger.error(f"Error processing {file_path} in Pass 1: {e}")
                continue
        
        sequences_found = registry.get_sequence_count()
        print(f"   ✓ Found {sequences_found} sequence definitions")
        
        if sequences_found == 0:
            print("\n⚠️  No sequences found. Nothing to map.")
            return 0
        
        # Step 4: PASS 2 - Map sequence usage to tables
        print("\n🔗 Pass 2: Mapping sequences to tables...")
        
        all_usages = []
        
        for file_path in tqdm(sql_files, desc="Analyzing usage", unit="file"):
            try:
                raw_sql = file_manager.read_file(file_path)
                clean_sql = sanitizer.remove_comments(raw_sql)
                usages = mapper.analyze_file(raw_sql, str(file_path))
                all_usages.extend(usages)
            
            except Exception as e:
                logger.error(f"Error processing {file_path} in Pass 2: {e}")
                continue
        
        print(f"   ✓ Analyzed {len(all_usages)} sequence usages")
        
        # Step 5: Generate report
        print("\n📊 Generating report...")
        
        dependency_map = report_gen.build_dependency_map(all_usages, registry)
        
        # Export JSON
        output_path = Path(args.output)
        report_gen.export_json(dependency_map, str(output_path))
        
        # Print summary
        report_gen.print_summary(dependency_map)
        
        # Print detailed report if requested
        if args.detailed:
            report_gen.print_detailed_report(dependency_map)
        
        logger.info("Analysis complete")
        return 0
    
    except ValueError as e:
        print(f"\n❌ Error: {e}")
        return 1
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Analysis interrupted by user")
        return 130
    
    except Exception as e:
        logger.exception("Unexpected error during analysis")
        print(f"\n❌ Unexpected error: {e}")
        print("   See oracle_mapper.log for details")
        return 1


if __name__ == '__main__':
    sys.exit(main())

