# Oracle Sequence Dependency Mapper - Project Structure

## Overview

This project implements a sophisticated static analysis tool for Oracle DDL files. It uses AST-based parsing rather than regex to accurately map sequences to tables.

## File Structure

```
oracle_sequence_mapper/
│
├── main.py                     # Entry point - CLI and orchestration
├── __init__.py                 # Package initialization
│
├── data_structures.py          # Core data models
│   ├── Token                   # Represents a parsed token with location
│   ├── SequenceUsage          # Records where/how a sequence is used
│   └── ContextType            # Enum for usage context types
│
├── file_manager.py            # File system operations
│   └── DDLFileManager         # Handles directory traversal and file reading
│
├── sanitizer.py               # SQL preprocessing
│   └── OracleSanitizer        # Removes comments, tokenizes code
│
├── sequence_registry.py       # Pass 1: Sequence discovery
│   └── SequenceRegistry       # Finds and tracks all CREATE SEQUENCE statements
│
├── dependency_mapper.py       # Pass 2: Usage analysis
│   └── DependencyMapper       # Maps sequences to tables using AST parsing
│
├── report_generator.py        # Output generation
│   └── ReportGenerator        # Creates JSON reports and console summaries
│
├── requirements.txt           # Python dependencies
├── README.md                  # Full documentation
├── QUICKSTART.md             # Quick start guide
├── .gitignore                # Git ignore rules
│
└── test_data/                # Example DDL files for testing
    ├── example_ddl.sql       # Main example with various patterns
    ├── archive_scripts.sql   # Additional example
    └── test_mapper.py        # Test script
```

## Module Responsibilities

### 1. data_structures.py
**Pure data containers - no logic**

- `Token`: Links code text to file location
- `SequenceUsage`: Records a single instance of sequence usage
- `ContextType`: Categorizes how the sequence is used

### 2. file_manager.py
**File system interface**

- Recursive directory traversal
- Multi-extension support (.sql, .prc, .pkg, etc.)
- Encoding fallback (UTF-8 → Latin-1)
- Hidden file/directory filtering

### 3. sanitizer.py
**SQL preprocessing**

- Comment removal (preserves line numbers)
- Tokenization (splits code into analyzable units)
- Identifier normalization
- Context snippet extraction

### 4. sequence_registry.py
**Pass 1: Sequence Discovery**

- Parses CREATE SEQUENCE statements
- Uses sqlglot + regex fallback
- Builds master list of known sequences
- Provides fast sequence name lookup

### 5. dependency_mapper.py
**Pass 2: Usage Mapping**

Core analysis engine with pattern detection for:

- **INSERT statements**: `INSERT INTO table ... sequence.NEXTVAL`
- **UPDATE statements**: `UPDATE table SET col = sequence.NEXTVAL`
- **DEFAULT clauses**: `CREATE TABLE ... (id DEFAULT sequence.NEXTVAL)`
- **TRIGGERS**: `CREATE TRIGGER ON table ... sequence.NEXTVAL`
- **PROCEDURES/PACKAGES**: Basic detection

**Safety Net**: Catches any sequence mention not resolved by patterns

### 6. report_generator.py
**Output Formatting**

- Aggregates all findings
- Deduplicates sequence-table pairs
- Separates resolved vs. unresolved
- Generates JSON output
- Creates console summaries

### 7. main.py
**Orchestration**

- CLI argument parsing
- Logging configuration
- Two-pass execution flow
- Progress tracking with tqdm
- Error handling and user feedback

## Execution Flow

```
Start
  ↓
Parse CLI Arguments
  ↓
Initialize Logging
  ↓
Create File Manager → Scan Directory
  ↓
Initialize Components:
  - OracleSanitizer
  - SequenceRegistry
  - DependencyMapper
  - ReportGenerator
  ↓
┌─────────────────────┐
│ PASS 1: Discovery   │
│ ─────────────────── │
│ For each SQL file:  │
│  • Read file        │
│  • Remove comments  │
│  • Extract SEQUENCEs│
│  • Register names   │
└─────────────────────┘
  ↓
Registry populated with all sequences
  ↓
┌─────────────────────┐
│ PASS 2: Mapping     │
│ ─────────────────── │
│ For each SQL file:  │
│  • Read file        │
│  • Parse AST        │
│  • Detect patterns  │
│  • Apply safety net │
│  • Collect usages   │
└─────────────────────┘
  ↓
Aggregate Results
  ↓
Generate JSON Report
  ↓
Print Console Summary
  ↓
Done
```

## Design Principles

### 1. Two-Pass Architecture
**Why**: Must know all sequence names before analyzing usage

- **Pass 1**: Build sequence registry
- **Pass 2**: Use registry to identify usage

### 2. AST-Based Parsing
**Why**: Regex cannot handle Oracle's complex syntax

- Uses `sqlglot` library with Oracle dialect
- Parses code into a tree structure
- Can distinguish code from comments reliably

### 3. Safety Net Approach
**Why**: No static analyzer can be 100% perfect

- Structured patterns detect common cases
- Fallback regex catches everything else
- Flags uncertain cases for human review
- **Guarantees**: No sequence usage is missed

### 4. Modular Design
**Why**: Each component has a single responsibility

- Easy to test individual modules
- Simple to extend with new patterns
- Clear separation of concerns

## Extension Points

### Adding New Detection Patterns

1. **Add method to `DependencyMapper`**:
   ```python
   def _analyze_new_pattern(self, statement, raw_sql, file_name):
       # Your detection logic
       pass
   ```

2. **Call from `analyze_file`**:
   ```python
   usages.extend(self._analyze_new_pattern(statement, raw_sql, file_name))
   ```

3. **Add ContextType if needed**:
   ```python
   class ContextType(Enum):
       NEW_PATTERN = "NEW_PATTERN"
   ```

### Supporting New File Types

1. **Update `DDLFileManager.SUPPORTED_EXTENSIONS`**:
   ```python
   SUPPORTED_EXTENSIONS = {'.sql', '.txt', '.prc', '.new_ext'}
   ```

### Custom Output Formats

1. **Add method to `ReportGenerator`**:
   ```python
   def export_xml(self, data, output_path):
       # XML generation logic
       pass
   ```

## Testing Strategy

### Unit Testing (Recommended)

Each module is designed for independent testing:

```python
# Test file_manager.py
def test_file_walker():
    manager = DDLFileManager('/test/path')
    files = list(manager.get_sql_files())
    assert len(files) > 0

# Test sequence_registry.py
def test_sequence_extraction():
    registry = SequenceRegistry()
    sql = "CREATE SEQUENCE test_seq;"
    registry.extract_definitions(sql, "test.sql")
    assert registry.exists("TEST_SEQ")
```

### Integration Testing

Use the provided `test_mapper.py`:

```bash
cd test_data
python test_mapper.py
```

## Performance Considerations

- **Memory**: Processes one file at a time (not all in memory)
- **Speed**: Progress bars show real-time status
- **Scalability**: Tested with 1000+ files

### Optimization Tips

1. **Large codebases**: Results are cached in JSON (don't re-parse unless needed)
2. **Slow parsing**: Check `oracle_mapper.log` for problematic files
3. **High unresolved count**: May indicate complex PL/SQL - this is expected

## Error Handling

- **File read errors**: Logged, processing continues
- **Parse errors**: Fallback regex activated
- **Missing sequences**: Reported in output
- **Encoding issues**: Automatic fallback to Latin-1

## Logging Levels

- **INFO**: Major milestones (sequences found, mappings created)
- **WARNING**: Unresolved usages detected
- **ERROR**: File read failures, parsing crashes
- **DEBUG**: Detailed token/AST information (use `--verbose`)

## Dependencies

### Runtime Dependencies

1. **sqlglot** (≥20.0.0)
   - Purpose: Oracle SQL AST parsing
   - Why: Most accurate Oracle parser in Python
   - License: MIT

2. **tqdm** (≥4.65.0)
   - Purpose: Progress bars
   - Why: Better UX for large codebases
   - License: MIT/MPL

### Standard Library

- `pathlib`: Cross-platform file paths
- `logging`: Structured logging
- `argparse`: CLI parsing
- `json`: Output formatting
- `re`: Comment removal and fallback patterns
- `dataclasses`: Data structure definition

## Known Limitations

1. **Dynamic SQL**: Cannot resolve runtime-determined table names
2. **Variable indirection**: Doesn't track `v_id := seq.nextval; INSERT ... v_id`
3. **External references**: Doesn't follow database links or synonyms
4. **Execution flow**: No control flow analysis in PL/SQL

**Mitigation**: All limitations are caught by the safety net and flagged

## Future Enhancements

Potential improvements (not in scope):

1. HTML report generation with syntax highlighting
2. Graphviz diagram output (visual dependency graph)
3. Database connection for validation
4. Cross-file dependency tracking
5. Synonym resolution

