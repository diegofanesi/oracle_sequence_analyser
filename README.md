# Oracle Sequence Dependency Mapper

A robust Python tool that statically analyzes Oracle DDL files to create a comprehensive dependency map between Sequence objects and the Tables that use them.

## 🎯 Purpose

This tool addresses the challenge of understanding sequence dependencies in large Oracle database codebases. While sequences are commonly used in INSERT statements, they can also appear in:
- UPDATE statements
- DEFAULT column definitions
- Triggers
- Complex PL/SQL blocks

Traditional text-search approaches fail to accurately identify these relationships. This tool uses Abstract Syntax Tree (AST) parsing to reliably map sequences to tables, while flagging any usage that requires manual review.

## ✨ Features

- **Parallel Processing**: Multi-threaded analysis for fast processing of large codebases
- **Comprehensive Analysis**: Identifies sequences in INSERT, UPDATE, DEFAULT, TRIGGER, and PROCEDURE contexts
- **AST-Based Parsing**: Uses `sqlglot` for reliable Oracle SQL parsing (not regex)
- **Safety Net**: Flags any sequence usage that cannot be automatically resolved
- **Detailed Reporting**: Generates JSON output with line numbers and code snippets
- **Progress Tracking**: Size-based progress bars (MB processed) for accurate time estimates
- **Recursive Scanning**: Automatically finds .sql files in all subdirectories
- **Robust File Handling**: Encoding fallback (UTF-8 → Latin-1) for legacy files
- **Thread-Safe**: Designed for safe parallel execution with proper locking

## 📋 Requirements

- Python 3.7 or higher
- Dependencies (automatically installed):
  - `sqlglot` - Oracle SQL parser
  - `tqdm` - Progress bars

## 🚀 Installation

1. Clone or download this repository
2. Install dependencies:

```bash
pip install -r requirements.txt
```

## 💻 Usage

### Basic Usage

```bash
python main.py /path/to/oracle/scripts
```

### With Custom Output File

```bash
python main.py /path/to/oracle/scripts --output my_dependencies.json
```

### Verbose Mode (Debug Logging)

```bash
python main.py /path/to/oracle/scripts --verbose
```

### Detailed Console Report

```bash
python main.py /path/to/oracle/scripts --detailed
```

### Parallel Processing (Recommended for Large Codebases)

```bash
python main.py /path/to/oracle/scripts --jobs 8
```

### Command-Line Options

| Option | Description |
|--------|-------------|
| `directory` | Root directory containing Oracle DDL files (required) |
| `-o, --output` | Output JSON file path (default: `sequence_dependencies.json`) |
| `-v, --verbose` | Enable verbose logging (DEBUG level) |
| `-d, --detailed` | Print detailed report to console |
| `-j, --jobs` | Number of parallel worker threads (default: CPU count) |

## 📁 Supported File Extensions

The tool automatically scans for files with these extensions:
- `.sql` - Standard SQL scripts (recursively scans all subdirectories)

## 📊 Output Format

**📄 See [Report Format Documentation](REPORT_FORMAT.md) for complete field descriptions and examples.**

The tool generates a comprehensive JSON report containing:
- **Summary statistics**: Total sequences, mappings, unresolved usages
- **Complete sequence inventory**: All defined sequences and their usage status
- **Sequence-to-table mappings**: Clear relationships for refactoring
- **External sequence references**: Cross-schema dependencies
- **Unresolved usages**: Cases requiring manual review with code snippets

The tool generates a JSON file with the following structure:

```json
{
  "summary": {
    "total_sequences_defined": 4,
    "sequences_with_usage": 4,
    "sequences_without_usage": 0,
    "sequences_with_resolved_mappings": 4,
    "total_resolved_mappings": 8
  },
  "all_defined_sequences": [
    "SCHEMA.SEQUENCE_1",
    "SCHEMA.SEQUENCE_2",
    ...
  ],
  "sequences_with_usage": [...],
  "sequences_without_usage": [...],
  "external_sequences_used": [...],
  "mappings": [
    {
      "sequence_name": "SCHEMA.SEQUENCE_NAME",
      "used_in_tables": ["TABLE_1", "TABLE_2"]
    }
  ],
  "unresolved_usages": [...]
}
```

### Output Sections

1. **summary**: High-level statistics about the analysis
2. **mappings**: Sequence-to-table relationships that were successfully resolved
3. **unresolved_usages**: Sequence usages that require manual review (with file locations and code snippets)

## 📚 Documentation

- **[Report Format Guide](REPORT_FORMAT.md)** - Complete JSON output field descriptions and examples
- **[Architecture Overview](ARCHITECTURE.md)** - Technical design and implementation details

## 🏗️ Architecture

The tool is organized into modular components:

### Core Modules

1. **data_structures.py**: Data classes for Token and SequenceUsage
2. **file_manager.py**: File system operations and recursive directory traversal
3. **sanitizer.py**: Comment removal and SQL tokenization
4. **sequence_registry.py**: Pass 1 - Identifies all sequence definitions
5. **dependency_mapper.py**: Pass 2 - Maps sequences to tables using AST analysis
6. **report_generator.py**: Aggregates results and generates output
7. **main.py**: CLI interface and orchestration

### Analysis Process

```
1. File Discovery → Recursively scan directory for SQL files
2. Pass 1 → Extract all CREATE SEQUENCE definitions
3. Pass 2 → Analyze usage contexts (INSERT, UPDATE, etc.)
4. Safety Net → Flag any unresolved sequence mentions
5. Report Generation → Aggregate, deduplicate, and export
```

## 🔍 Detection Capabilities

### ✅ Automatically Resolved Contexts

The tool can automatically map sequences to tables in these contexts:

- **INSERT statements**: `INSERT INTO customers VALUES (seq_id.nextval, ...)`
- **UPDATE statements**: `UPDATE orders SET order_id = seq_order.nextval`
- **DEFAULT clauses**: `CREATE TABLE ... (id NUMBER DEFAULT seq_id.nextval)`
- **Triggers**: `CREATE TRIGGER ... ON customers ... :new.id := seq_id.nextval`

### ⚠️ Unresolved Contexts (Manual Review Required)

These cases are flagged for manual review:

- PL/SQL variable assignments: `v_id := seq_audit.nextval;`
- Dynamic SQL: `EXECUTE IMMEDIATE 'INSERT INTO ' || v_table || ' VALUES (' || seq_id.nextval || ')'`
- Complex procedure logic where the target table is not immediately apparent

## 📝 Logging

The tool generates two types of logs:

1. **Console Output**: Summary statistics and warnings
2. **oracle_mapper.log**: Detailed debug log for troubleshooting

## 🛡️ Robustness Features

- **Encoding Fallback**: Tries UTF-8 first, falls back to Latin-1 for legacy files
- **Comment Stripping**: Removes SQL comments before parsing to prevent false positives
- **Error Isolation**: Individual file parsing errors don't stop the entire analysis
- **100% Coverage**: The "safety net" ensures no sequence usage is missed

## 🤝 Contributing

This tool is designed to be extensible. To add support for new usage patterns:

1. Add a new detection method in `dependency_mapper.py`
2. Create a new `ContextType` if needed in `data_structures.py`
3. Update the report generation logic if necessary

## ⚠️ Limitations

- **Static Analysis Only**: Does not execute code or connect to databases
- **Indirect References**: Cannot track sequence values assigned to variables and used later
- **Dynamic SQL**: Cannot resolve table names determined at runtime
- **Complex PL/SQL**: Some complex control flow may require manual review

These limitations are inherent to static analysis and are mitigated by the "safety net" approach that flags uncertain cases.

## 📄 License

This project is provided as-is for use in Oracle database development and analysis.

## 🙋 Support

For issues or questions:
1. Check the `oracle_mapper.log` file for detailed error information
2. Run with `--verbose` flag for additional debug output
3. Review the "unresolved_usages" section of the JSON output for flagged items

## 🔧 Troubleshooting

### No sequences found
- Verify your DDL files contain `CREATE SEQUENCE` statements
- Check that files have supported extensions
- Run with `--verbose` to see which files are being processed

### High number of unresolved usages
- This is expected for codebases with complex PL/SQL
- Review the JSON output to manually map these cases
- Consider the context snippets provided for each unresolved usage

### Encoding errors
- The tool automatically falls back to Latin-1 encoding
- If issues persist, check the file encoding and consider converting to UTF-8

## 📚 Example Output

```
======================================================================
ORACLE SEQUENCE DEPENDENCY MAPPER - ANALYSIS SUMMARY
======================================================================

📊 Statistics:
  • Total Sequences Found:     12
  • Resolved Mappings:         45
  • Unique Tables Referenced:  18
  • Unresolved Usages:         3

✓ Sequence → Table Mappings:
  • SEQ_CUSTOMER_ID
      → CUSTOMERS
      → ARCHIVE_CUSTOMERS
  • SEQ_ORDER_ID
      → ORDERS

⚠️  Unresolved Usages (Manual Review Required):
  • SEQ_AUDIT_LOG
      File: procedures/audit_proc.sql:45
      Context: v_id := SEQ_AUDIT_LOG.NEXTVAL;

  ℹ️  See full details in the JSON output file

======================================================================
```

