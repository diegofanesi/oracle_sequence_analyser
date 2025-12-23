# Quick Start Guide - Oracle Sequence Dependency Mapper

## Installation

1. **Navigate to the project directory:**
   ```bash
   cd oracle_sequence_mapper
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## Running the Tool

### Basic Usage
```bash
python main.py /path/to/your/oracle/scripts
```

### With Custom Output
```bash
python main.py /path/to/your/oracle/scripts --output my_report.json
```

### Testing the Installation

Run the included test to verify everything works:

```bash
cd test_data
python test_mapper.py
```

This will analyze the example DDL files and create `test_output.json`.

## Expected Output

The tool will:
1. Scan your directory for SQL files
2. Identify all CREATE SEQUENCE statements
3. Map sequences to tables
4. Generate a JSON report
5. Display a summary in the console

## Example Console Output

```
======================================================================
ORACLE SEQUENCE DEPENDENCY MAPPER
======================================================================

📁 Scanning directory structure...
   Found 15 SQL files to analyze

🔍 Pass 1: Identifying sequence definitions...
   ✓ Found 8 sequence definitions

🔗 Pass 2: Mapping sequences to tables...
   ✓ Analyzed 42 sequence usages

📊 Generating report...

✓ Dependency map exported to: sequence_dependencies.json

======================================================================
ORACLE SEQUENCE DEPENDENCY MAPPER - ANALYSIS SUMMARY
======================================================================

📊 Statistics:
  • Total Sequences Found:     8
  • Resolved Mappings:         38
  • Unique Tables Referenced:  12
  • Unresolved Usages:         4
```

## Understanding the JSON Output

The output file contains three main sections:

1. **summary**: Statistics about the analysis
2. **mappings**: Sequences successfully mapped to tables
3. **unresolved_usages**: Cases requiring manual review (with file locations)

## Common Issues

### "No SQL files found"
- Check that your files have supported extensions (.sql, .prc, .pkg, etc.)
- Verify the directory path is correct

### "No sequences found"
- Ensure your DDL files contain `CREATE SEQUENCE` statements
- Run with `--verbose` to see detailed processing logs

## Next Steps

1. Review the JSON output file
2. Check the "unresolved_usages" section for items requiring manual review
3. Use the file and line number information to locate complex cases
4. The code snippets help understand the context of each usage

## Need Help?

- Check `oracle_mapper.log` for detailed debug information
- Run with `--verbose` flag for more output
- Use `--detailed` flag to see all mappings in the console

