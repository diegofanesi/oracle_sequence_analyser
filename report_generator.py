"""
Report Generator for Oracle Sequence Dependency Mapper.

This module handles:
- Aggregating sequence usage data
- Deduplicating mappings
- Generating JSON output
- Printing summary reports
"""

import json
import logging
from typing import List, Dict, Any
from collections import defaultdict
from data_structures import SequenceUsage, ContextType

logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    Formats and exports the analysis results.
    
    This class aggregates all sequence usages, removes duplicates,
    and generates both JSON output and console summaries.
    """
    
    def __init__(self):
        """Initialize the report generator."""
        logger.info("Initialized ReportGenerator")
    
    def build_dependency_map(self, all_usages: List[SequenceUsage], sequence_registry=None) -> Dict[str, Any]:
        """
        Build the final dependency map structure.
        
        This method:
        - Groups usages by sequence
        - Deduplicates table names
        - Separates resolved from unresolved usages
        
        Args:
            all_usages: Complete list of all detected sequence usages
            sequence_registry: Optional SequenceRegistry to get total sequences defined
            
        Returns:
            Dictionary formatted for JSON export
        """
        # Separate resolved and unresolved usages
        resolved = [u for u in all_usages if u.context_type != ContextType.UNRESOLVED and u.table_name]
        unresolved = [u for u in all_usages if u.context_type == ContextType.UNRESOLVED or not u.table_name]
        
        # Group resolved usages by sequence
        sequence_to_tables = defaultdict(set)
        
        for usage in resolved:
            sequence_to_tables[usage.sequence_name].add(usage.table_name)
        
        # Build mappings list
        mappings = []
        for seq_name in sorted(sequence_to_tables.keys()):
            tables = sorted(list(sequence_to_tables[seq_name]))
            mappings.append({
                "sequence_name": seq_name,
                "used_in_tables": tables
            })
        
        # Build unresolved list
        unresolved_list = []
        seen_unresolved = set()  # Deduplicate by (sequence, file, line)
        
        for usage in unresolved:
            key = (usage.sequence_name, usage.file_name, usage.line_number)
            if key not in seen_unresolved:
                seen_unresolved.add(key)
                unresolved_list.append({
                    "sequence_name": usage.sequence_name,
                    "file": usage.file_name,
                    "line_number": usage.line_number,
                    "context_snippet": usage.snippet
                })
        
        # Sort unresolved by sequence name, then file, then line
        unresolved_list.sort(key=lambda x: (x["sequence_name"], x["file"], x["line_number"]))
        
        # Count total sequences defined (from registry if available)
        total_sequences_defined = 0
        defined_sequences = set()
        if sequence_registry:
            total_sequences_defined = sequence_registry.get_sequence_count()
            defined_sequences = sequence_registry.get_all_sequences()
        
        # Get unique sequences that have any usage (resolved or unresolved)
        all_sequences_with_usage = set()
        for usage in all_usages:
            all_sequences_with_usage.add(usage.sequence_name)
        
        # Identify external/undefined sequences (used but not defined in analyzed files)
        external_sequences = all_sequences_with_usage - defined_sequences
        external_usages = []
        if external_sequences:
            for usage in resolved:
                if usage.sequence_name in external_sequences:
                    external_usages.append({
                        "sequence_name": usage.sequence_name,
                        "table_name": usage.table_name,
                        "file": usage.file_name,
                        "line_number": usage.line_number,
                        "context_type": usage.context_type.value
                    })
        
        # Build lists of sequence names
        all_defined_sequence_names = sorted(list(defined_sequences)) if sequence_registry else []
        sequences_with_usage_names = sorted(list(all_sequences_with_usage))
        sequences_without_usage = sorted(list(defined_sequences - all_sequences_with_usage)) if sequence_registry else []
        external_sequence_names = sorted(list(external_sequences))
        
        # Build final structure
        result = {
            "summary": {
                "total_sequences_defined": total_sequences_defined,
                "sequences_with_resolved_mappings": len(sequence_to_tables),
                "sequences_with_usage": len(all_sequences_with_usage),
                "sequences_without_usage": len(sequences_without_usage),
                "external_sequences_referenced": len(external_sequences),
                "total_resolved_mappings": len(resolved),
                "total_unresolved_usages": len(unresolved_list),
                "unique_tables_referenced": len(set(usage.table_name for usage in resolved if usage.table_name))
            },
            "all_defined_sequences": all_defined_sequence_names,
            "sequences_with_usage": sequences_with_usage_names,
            "sequences_without_usage": sequences_without_usage,
            "external_sequences_used": external_sequence_names,
            "mappings": mappings,
            "external_sequences": sorted([{
                "sequence_name": seq,
                "note": "Used but not defined in analyzed files (may be from different schema)"
            } for seq in external_sequences], key=lambda x: x["sequence_name"]),
            "external_usages": external_usages,
            "unresolved_usages": unresolved_list
        }
        
        logger.info(f"Built dependency map: {len(mappings)} sequences mapped, {len(external_sequences)} external sequences, {len(unresolved_list)} unresolved usages")
        
        return result
    
    def export_json(self, data: Dict[str, Any], output_path: str) -> None:
        """
        Export the dependency map to a JSON file.
        
        Args:
            data: The dependency map dictionary
            output_path: Path where the JSON file should be written
        """
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Successfully exported dependency map to: {output_path}")
            print(f"\n✓ Dependency map exported to: {output_path}")
        
        except Exception as e:
            logger.error(f"Failed to export JSON: {e}")
            raise
    
    def print_summary(self, data: Dict[str, Any]) -> None:
        """
        Print a human-readable summary to the console.
        
        Args:
            data: The dependency map dictionary
        """
        summary = data.get("summary", {})
        mappings = data.get("mappings", [])
        unresolved = data.get("unresolved_usages", [])
        external = data.get("external_sequences", [])
        
        print("\n" + "="*70)
        print("ORACLE SEQUENCE DEPENDENCY MAPPER - ANALYSIS SUMMARY")
        print("="*70)
        
        print(f"\n📊 Statistics:")
        print(f"  • Total Sequences Defined:       {summary.get('total_sequences_defined', 0)}")
        print(f"  • Sequences with Usage Found:    {summary.get('sequences_with_usage', 0)}")
        print(f"  • Sequences WITHOUT Usage:       {summary.get('sequences_without_usage', 0)}")
        print(f"  • Sequences with Auto-Mapping:   {summary.get('sequences_with_resolved_mappings', 0)}")
        print(f"  • External Sequences Referenced: {summary.get('external_sequences_referenced', 0)}")
        print(f"  • Total Resolved Mappings:       {summary.get('total_resolved_mappings', 0)}")
        print(f"  • Unique Tables Referenced:      {summary.get('unique_tables_referenced', 0)}")
        print(f"  • Unresolved Usages:             {summary.get('total_unresolved_usages', 0)}")
        
        # Show sequence-to-table mappings
        if mappings:
            print(f"\n✓ Sequence → Table Mappings:")
            for mapping in mappings[:10]:  # Show first 10
                seq_name = mapping["sequence_name"]
                tables = mapping["used_in_tables"]
                print(f"  • {seq_name}")
                for table in tables:
                    print(f"      → {table}")
            
            if len(mappings) > 10:
                print(f"  ... and {len(mappings) - 10} more sequences")
        
        # Show external sequences (used but not defined in analyzed files)
        if external:
            print(f"\n🔗 External Sequences (used but not defined in analyzed files):")
            for ext_seq in external[:5]:
                print(f"  • {ext_seq['sequence_name']}")
            
            if len(external) > 5:
                print(f"  ... and {len(external) - 5} more external sequences")
        
        # Show unresolved usages (requires manual review)
        if unresolved:
            print(f"\n⚠️  Unresolved Usages (Manual Review Required):")
            for item in unresolved[:5]:  # Show first 5
                print(f"  • {item['sequence_name']}")
                print(f"      File: {item['file']}:{item['line_number']}")
                snippet_preview = item['context_snippet'].split('\n')[0]
                print(f"      Context: {snippet_preview[:60]}...")
            
            if len(unresolved) > 5:
                print(f"  ... and {len(unresolved) - 5} more unresolved usages")
            
            print(f"\n  ℹ️  See full details in the JSON output file")
        
        print("\n" + "="*70)
        
        # Recommendations
        if unresolved:
            print("\n💡 Recommendations:")
            print("  • Review unresolved usages in the JSON output")
            print("  • These may be sequences used in:")
            print("      - Complex PL/SQL variable assignments")
            print("      - Dynamic SQL statements")
            print("      - Indirect table references")
        
        print()
    
    def print_detailed_report(self, data: Dict[str, Any]) -> None:
        """
        Print a detailed report showing all mappings.
        
        Args:
            data: The dependency map dictionary
        """
        mappings = data.get("mappings", [])
        
        print("\n" + "="*70)
        print("DETAILED DEPENDENCY REPORT")
        print("="*70)
        
        for mapping in mappings:
            seq_name = mapping["sequence_name"]
            tables = mapping["used_in_tables"]
            
            print(f"\n{seq_name}:")
            if tables:
                for table in tables:
                    print(f"  → {table}")
            else:
                print("  (no table associations found)")
        
        print("\n" + "="*70)

