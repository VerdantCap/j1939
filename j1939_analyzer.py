"""
J1939 CAN Traffic Analyzer and DBC Generator
Main entry point for analyzing MF4 logs and generating DBC files
"""

import argparse
import logging
from pathlib import Path
from typing import Dict, List, Optional

from mf4_reader import MF4Reader
from j1939_decoder import J1939Decoder
from signal_analyzer import SignalAnalyzer
from dbc_generator import DBCGenerator
from utils import setup_logging, J1939Message


class J1939Analyzer:
    """Main analyzer class for J1939 CAN traffic analysis"""
    
    def __init__(self, log_level: str = "INFO"):
        """Initialize the analyzer with logging configuration"""
        setup_logging(log_level)
        self.logger = logging.getLogger(__name__)
        
        self.mf4_reader = MF4Reader()
        self.j1939_decoder = J1939Decoder()
        self.signal_analyzer = SignalAnalyzer()
        self.dbc_generator = DBCGenerator()
        
        self.messages: Dict[int, List[J1939Message]] = {}
        self.analyzed_signals: Dict[int, Dict] = {}
    
    def analyze_mf4_file(self, mf4_path: Path) -> bool:
        """
        Analyze an MF4 file containing J1939 CAN data
        
        Args:
            mf4_path: Path to the MF4 file
            
        Returns:
            bool: True if analysis successful, False otherwise
        """
        try:
            self.logger.info(f"Starting analysis of {mf4_path}")
            
            # Read CAN data from MF4 file
            can_data = self.mf4_reader.read_can_data(mf4_path)
            if not can_data:
                self.logger.error("No CAN data found in MF4 file")
                return False
            
            self.logger.info(f"Found {len(can_data)} CAN messages")
            
            # Decode J1939 messages
            j1939_messages = self.j1939_decoder.decode_messages(can_data)
            if not j1939_messages:
                self.logger.error("No valid J1939 messages found")
                return False
            
            self.logger.info(f"Decoded {len(j1939_messages)} J1939 messages")
            
            # Group messages by PGN
            self.messages = self._group_messages_by_pgn(j1939_messages)
            self.logger.info(f"Found {len(self.messages)} unique PGNs")
            
            # Analyze signals for each PGN
            self.analyzed_signals = self.signal_analyzer.analyze_all_pgns(self.messages)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error analyzing MF4 file: {e}")
            return False
    
    def generate_dbc_file(self, output_path: Path, 
                         include_proprietary: bool = True,
                         min_message_count: int = 10) -> bool:
        """
        Generate a DBC file from analyzed signals
        
        Args:
            output_path: Path for the output DBC file
            include_proprietary: Whether to include proprietary PGNs
            min_message_count: Minimum message count to include PGN
            
        Returns:
            bool: True if generation successful, False otherwise
        """
        try:
            if not self.analyzed_signals:
                self.logger.error("No analyzed signals available. Run analyze_mf4_file first.")
                return False
            
            # Filter signals based on criteria
            filtered_signals = self._filter_signals(
                self.analyzed_signals, 
                include_proprietary, 
                min_message_count
            )
            
            # Generate DBC content
            dbc_content = self.dbc_generator.generate_dbc(
                filtered_signals, 
                self.messages
            )
            
            # Write to file
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(dbc_content)
            
            self.logger.info(f"DBC file generated: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error generating DBC file: {e}")
            return False
    
    def generate_analysis_report(self, output_path: Path) -> bool:
        """
        Generate a detailed analysis report
        
        Args:
            output_path: Path for the output report
            
        Returns:
            bool: True if generation successful, False otherwise
        """
        try:
            report_lines = []
            report_lines.append("J1939 CAN Traffic Analysis Report")
            report_lines.append("=" * 50)
            report_lines.append("")
            
            # Summary statistics
            total_messages = sum(len(msgs) for msgs in self.messages.values())
            report_lines.append(f"Total Messages: {total_messages}")
            report_lines.append(f"Unique PGNs: {len(self.messages)}")
            report_lines.append("")
            
            # PGN analysis
            report_lines.append("PGN Analysis:")
            report_lines.append("-" * 20)
            
            for pgn, messages in sorted(self.messages.items()):
                pgn_info = self.j1939_decoder.get_pgn_info(pgn)
                report_lines.append(f"PGN {pgn:05X} ({pgn}): {len(messages)} messages")
                report_lines.append(f"  Name: {pgn_info.get('name', 'Unknown')}")
                report_lines.append(f"  Type: {pgn_info.get('type', 'Unknown')}")
                
                if pgn in self.analyzed_signals:
                    signals = self.analyzed_signals[pgn]
                    report_lines.append(f"  Signals: {len(signals)}")
                    for signal_name, signal_info in signals.items():
                        report_lines.append(f"    {signal_name}: {signal_info.get('description', 'No description')}")
                
                report_lines.append("")
            
            # Write report
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(report_lines))
            
            self.logger.info(f"Analysis report generated: {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error generating analysis report: {e}")
            return False
    
    def _group_messages_by_pgn(self, messages: List[J1939Message]) -> Dict[int, List[J1939Message]]:
        """Group messages by PGN"""
        grouped = {}
        for msg in messages:
            if msg.pgn not in grouped:
                grouped[msg.pgn] = []
            grouped[msg.pgn].append(msg)
        return grouped
    
    def _filter_signals(self, signals: Dict[int, Dict], 
                       include_proprietary: bool, 
                       min_message_count: int) -> Dict[int, Dict]:
        """Filter signals based on criteria"""
        filtered = {}
        
        for pgn, pgn_signals in signals.items():
            # Check message count
            if len(self.messages.get(pgn, [])) < min_message_count:
                continue
            
            # Check proprietary status
            if not include_proprietary and self.j1939_decoder.is_proprietary_pgn(pgn):
                continue
            
            filtered[pgn] = pgn_signals
        
        return filtered


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="J1939 CAN Traffic Analyzer")
    parser.add_argument("mf4_file", type=Path, help="Input MF4 file path")
    parser.add_argument("-o", "--output", type=Path, default="output.dbc", 
                       help="Output DBC file path")
    parser.add_argument("-r", "--report", type=Path, 
                       help="Generate analysis report")
    parser.add_argument("--no-proprietary", action="store_true",
                       help="Exclude proprietary PGNs")
    parser.add_argument("--min-count", type=int, default=10,
                       help="Minimum message count for PGN inclusion")
    parser.add_argument("--log-level", default="INFO",
                       choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    
    args = parser.parse_args()
    
    # Validate input file
    if not args.mf4_file.exists():
        print(f"Error: MF4 file not found: {args.mf4_file}")
        return 1
    
    # Initialize analyzer
    analyzer = J1939Analyzer(args.log_level)
    
    # Analyze MF4 file
    if not analyzer.analyze_mf4_file(args.mf4_file):
        print("Error: Failed to analyze MF4 file")
        return 1
    
    # Generate DBC file
    if not analyzer.generate_dbc_file(
        args.output, 
        not args.no_proprietary, 
        args.min_count
    ):
        print("Error: Failed to generate DBC file")
        return 1
    
    # Generate report if requested
    if args.report:
        if not analyzer.generate_analysis_report(args.report):
            print("Error: Failed to generate analysis report")
            return 1
    
    print(f"Analysis complete. DBC file: {args.output}")
    if args.report:
        print(f"Analysis report: {args.report}")
    
    return 0


if __name__ == "__main__":
    exit(main())
