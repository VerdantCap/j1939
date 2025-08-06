#!/usr/bin/env python3
"""
Example usage of the J1939 CAN Traffic Analyzer
Demonstrates various ways to use the analyzer programmatically
"""

import logging
from pathlib import Path
from j1939_analyzer import J1939Analyzer
from mf4_reader import MF4Reader
from j1939_decoder import J1939Decoder
from signal_analyzer import SignalAnalyzer
from dbc_generator import DBCGenerator


def basic_analysis_example():
    """Basic example of analyzing an MF4 file and generating a DBC"""
    print("=== Basic Analysis Example ===")
    
    # Initialize analyzer
    analyzer = J1939Analyzer("INFO")
    
    # Example MF4 file path (replace with your actual file)
    mf4_file = Path("example_data.mf4")
    
    if not mf4_file.exists():
        print(f"Example file {mf4_file} not found. Please provide a valid MF4 file.")
        return
    
    # Analyze the file
    print(f"Analyzing {mf4_file}...")
    success = analyzer.analyze_mf4_file(mf4_file)
    
    if success:
        print("Analysis completed successfully!")
        
        # Generate DBC file
        dbc_output = Path("example_output.dbc")
        analyzer.generate_dbc_file(dbc_output)
        print(f"DBC file generated: {dbc_output}")
        
        # Generate analysis report
        report_output = Path("example_report.txt")
        analyzer.generate_analysis_report(report_output)
        print(f"Analysis report generated: {report_output}")
        
        # Print summary
        total_messages = sum(len(msgs) for msgs in analyzer.messages.values())
        print(f"Total messages analyzed: {total_messages}")
        print(f"Unique PGNs found: {len(analyzer.messages)}")
        print(f"Signals identified: {sum(len(signals) for signals in analyzer.analyzed_signals.values())}")
    else:
        print("Analysis failed!")


def advanced_analysis_example():
    """Advanced example showing individual component usage"""
    print("\n=== Advanced Analysis Example ===")
    
    # Example MF4 file path
    mf4_file = Path("example_data.mf4")
    
    if not mf4_file.exists():
        print(f"Example file {mf4_file} not found. Skipping advanced example.")
        return
    
    # Step 1: Read MF4 file
    print("Step 1: Reading MF4 file...")
    mf4_reader = MF4Reader()
    can_messages = mf4_reader.read_can_data(mf4_file)
    print(f"Read {len(can_messages)} CAN messages")
    
    # Step 2: Decode J1939 messages
    print("Step 2: Decoding J1939 messages...")
    j1939_decoder = J1939Decoder()
    j1939_messages = j1939_decoder.decode_messages(can_messages)
    print(f"Decoded {len(j1939_messages)} J1939 messages")
    
    # Group messages by PGN
    messages_by_pgn = {}
    for msg in j1939_messages:
        if msg.pgn not in messages_by_pgn:
            messages_by_pgn[msg.pgn] = []
        messages_by_pgn[msg.pgn].append(msg)
    
    print(f"Found {len(messages_by_pgn)} unique PGNs")
    
    # Step 3: Analyze signals
    print("Step 3: Analyzing signals...")
    signal_analyzer = SignalAnalyzer()
    analyzed_signals = signal_analyzer.analyze_all_pgns(messages_by_pgn)
    
    total_signals = sum(len(signals) for signals in analyzed_signals.values())
    print(f"Identified {total_signals} signals")
    
    # Step 4: Generate DBC file
    print("Step 4: Generating DBC file...")
    dbc_generator = DBCGenerator()
    dbc_content = dbc_generator.generate_dbc(analyzed_signals, messages_by_pgn)
    
    # Save DBC file
    dbc_output = Path("advanced_output.dbc")
    with open(dbc_output, 'w', encoding='utf-8') as f:
        f.write(dbc_content)
    print(f"DBC file generated: {dbc_output}")
    
    # Validate DBC syntax
    errors = dbc_generator.validate_dbc_syntax(dbc_content)
    if errors:
        print(f"DBC validation found {len(errors)} potential issues:")
        for error in errors[:5]:  # Show first 5 errors
            print(f"  - {error}")
    else:
        print("DBC validation passed!")


def signal_analysis_details_example():
    """Example showing detailed signal analysis"""
    print("\n=== Signal Analysis Details Example ===")
    
    # Create some example J1939 messages for demonstration
    from utils import J1939Message
    import time
    
    # Simulate engine speed messages (PGN 61444)
    example_messages = []
    base_time = time.time()
    
    for i in range(100):
        # Simulate varying engine speed (1000-2000 RPM)
        # Engine speed is at bytes 3-4, scale 0.125 rpm/bit
        rpm = 1000 + (i * 10) % 1000  # Varying RPM
        rpm_raw = int(rpm / 0.125)  # Convert to raw value
        
        # Create message data
        data = bytearray(8)
        data[0] = 0x00  # Engine torque mode
        data[1] = 125   # Driver demand torque (0% = 125)
        data[2] = 125   # Actual torque (0% = 125)
        data[3] = rpm_raw & 0xFF        # Engine speed low byte
        data[4] = (rpm_raw >> 8) & 0xFF # Engine speed high byte
        data[5] = 0xFF  # Reserved
        data[6] = 0xFF  # Reserved
        data[7] = 0xFF  # Reserved
        
        msg = J1939Message(
            timestamp=base_time + i * 0.01,  # 10ms intervals
            can_id=0x18F00400,  # PGN 61444, priority 6, source 0
            pgn=61444,
            source_address=0,
            destination_address=None,
            priority=6,
            data=bytes(data),
            dlc=8
        )
        example_messages.append(msg)
    
    # Analyze these messages
    signal_analyzer = SignalAnalyzer()
    signals = signal_analyzer.analyze_pgn_signals(61444, example_messages)
    
    print(f"Analyzed {len(example_messages)} example messages")
    print(f"Found {len(signals)} signals:")
    
    for signal_name, signal_info in signals.items():
        print(f"\nSignal: {signal_name}")
        print(f"  Type: {signal_info.get('signal_type', 'unknown')}")
        print(f"  Start bit: {signal_info.get('start_bit', 0)}")
        print(f"  Length: {signal_info.get('length', 8)} bits")
        print(f"  Scale: {signal_info.get('scale', 1.0)}")
        print(f"  Offset: {signal_info.get('offset', 0.0)}")
        print(f"  Unit: {signal_info.get('unit', '')}")
        print(f"  Confidence: {signal_info.get('confidence', 0.0):.2f}")
        print(f"  Value range: {signal_info.get('min_value', 0)} - {signal_info.get('max_value', 0)}")
    
    # Detect multiplexing
    multiplex_info = signal_analyzer.detect_multiplexing(example_messages)
    if multiplex_info:
        print(f"\nMultiplexing detected: {len(multiplex_info)} multiplexers")
        for mux_byte, mux_data in multiplex_info.items():
            print(f"  Multiplexer at byte {mux_byte}: {mux_data['multiplex_values']}")


def custom_pgn_example():
    """Example of adding custom PGN definitions"""
    print("\n=== Custom PGN Example ===")
    
    from utils import PGNDefinition, SignalDefinition
    
    # Create a custom PGN definition
    custom_pgn = PGNDefinition(
        pgn=0xFF00,  # Proprietary PGN
        name="Custom_Proprietary_Message",
        description="Example proprietary message from manufacturer",
        length=8,
        transmission_rate="100 ms",
        signals={
            "Custom_Temperature": SignalDefinition(
                name="Custom_Temperature",
                start_bit=0,
                length=16,
                byte_order="little_endian",
                value_type="unsigned",
                scale=0.1,
                offset=-40.0,
                min_value=-40.0,
                max_value=6513.5,
                unit="°C",
                description="Custom temperature sensor"
            ),
            "Custom_Pressure": SignalDefinition(
                name="Custom_Pressure",
                start_bit=16,
                length=16,
                byte_order="little_endian",
                value_type="unsigned",
                scale=0.5,
                offset=0.0,
                min_value=0.0,
                max_value=32767.5,
                unit="kPa",
                description="Custom pressure sensor"
            )
        },
        is_proprietary=True
    )
    
    # Add to decoder
    decoder = J1939Decoder()
    decoder.add_custom_pgn(custom_pgn)
    
    print(f"Added custom PGN: {custom_pgn.name}")
    print(f"PGN: 0x{custom_pgn.pgn:05X}")
    print(f"Signals: {list(custom_pgn.signals.keys())}")
    
    # Get PGN info
    pgn_info = decoder.get_pgn_info(0xFF00)
    print(f"PGN info: {pgn_info}")


def file_info_example():
    """Example of getting MF4 file information"""
    print("\n=== File Info Example ===")
    
    mf4_file = Path("example_data.mf4")
    
    if not mf4_file.exists():
        print(f"Example file {mf4_file} not found. Creating mock file info.")
        # Mock file info for demonstration
        file_info = {
            'file_size': 1024000,
            'channels': ['CAN1.ID', 'CAN1.Data', 'CAN1.DLC', 'CAN1.Timestamp'],
            'duration': 300.5,
            'version': '4.10'
        }
    else:
        mf4_reader = MF4Reader()
        file_info = mf4_reader.get_file_info(mf4_file)
    
    print("MF4 File Information:")
    print(f"  File size: {file_info['file_size']:,} bytes")
    print(f"  Version: {file_info['version']}")
    print(f"  Duration: {file_info['duration']:.1f} seconds")
    print(f"  Channels: {len(file_info['channels'])}")
    
    if len(file_info['channels']) <= 10:
        print("  Channel list:")
        for channel in file_info['channels']:
            print(f"    - {channel}")
    else:
        print("  Sample channels:")
        for channel in file_info['channels'][:5]:
            print(f"    - {channel}")
        print(f"    ... and {len(file_info['channels']) - 5} more")


def main():
    """Run all examples"""
    print("J1939 CAN Traffic Analyzer - Usage Examples")
    print("=" * 50)
    
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    try:
        # Run examples
        basic_analysis_example()
        advanced_analysis_example()
        signal_analysis_details_example()
        custom_pgn_example()
        file_info_example()
        
        print("\n" + "=" * 50)
        print("All examples completed!")
        print("\nTo use with your own data:")
        print("1. Replace 'example_data.mf4' with your MF4 file path")
        print("2. Adjust analysis parameters as needed")
        print("3. Review generated DBC files and reports")
        print("4. Validate results against known vehicle behavior")
        
    except Exception as e:
        print(f"Error running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
