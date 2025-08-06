# J1939 CAN Traffic Analyzer

A comprehensive Python toolkit for analyzing J1939 CAN traffic from MF4 log files and generating functional DBC files. This tool is designed for reverse engineering J1939 signals from raw CAN data captured from heavy-duty vehicles like tractors, trucks, and construction equipment.

## Features

- **MF4 File Reading**: Support for reading CAN data from MF4 files using asammdf or fallback parser
- **J1939 Protocol Decoding**: Automatic extraction of PGN, source address, priority, and other J1939 fields
- **Signal Analysis**: Intelligent analysis of message data to identify and characterize signals
- **DBC Generation**: Creation of functional DBC files with proper signal definitions
- **Multiplexing Support**: Detection and handling of multiplexed signals
- **Proprietary PGN Handling**: Support for manufacturer-specific PGNs
- **Confidence Scoring**: Analysis confidence metrics for each detected signal
- **Comprehensive Reporting**: Detailed analysis reports with assumptions and findings

## Installation

1. Clone or download the repository
2. Install dependencies (optional but recommended):

```bash
pip install -r requirements.txt
```

The tool can work without external dependencies using fallback implementations, but `asammdf` is highly recommended for robust MF4 file reading.

## Usage

### Basic Usage

```bash
python j1939_analyzer.py input_file.mf4 -o output.dbc
```

### Advanced Usage

```bash
python j1939_analyzer.py input_file.mf4 \
    --output output.dbc \
    --report analysis_report.txt \
    --no-proprietary \
    --min-count 20 \
    --log-level DEBUG
```

### Command Line Options

- `mf4_file`: Input MF4 file path (required)
- `-o, --output`: Output DBC file path (default: output.dbc)
- `-r, --report`: Generate detailed analysis report
- `--no-proprietary`: Exclude proprietary PGNs from output
- `--min-count`: Minimum message count for PGN inclusion (default: 10)
- `--log-level`: Logging level (DEBUG, INFO, WARNING, ERROR)

### Programmatic Usage

```python
from j1939_analyzer import J1939Analyzer
from pathlib import Path

# Initialize analyzer
analyzer = J1939Analyzer("INFO")

# Analyze MF4 file
success = analyzer.analyze_mf4_file(Path("data.mf4"))

if success:
    # Generate DBC file
    analyzer.generate_dbc_file(Path("output.dbc"))

    # Generate analysis report
    analyzer.generate_analysis_report(Path("report.txt"))
```

## Architecture

The toolkit consists of several key modules:

### Core Modules

- **`j1939_analyzer.py`**: Main entry point and orchestration
- **`mf4_reader.py`**: MF4 file reading and CAN data extraction
- **`j1939_decoder.py`**: J1939 protocol decoding and PGN database
- **`signal_analyzer.py`**: Signal pattern analysis and characterization
- **`dbc_generator.py`**: DBC file generation with proper formatting
- **`utils.py`**: Utility classes and common functionality

### Key Classes

- **`J1939Analyzer`**: Main analyzer orchestrating the entire process
- **`MF4Reader`**: Handles MF4 file parsing with asammdf or fallback
- **`J1939Decoder`**: Decodes CAN messages into J1939 format
- **`SignalAnalyzer`**: Analyzes message data to identify signals
- **`DBCGenerator`**: Generates properly formatted DBC files

## Signal Analysis Process

The tool employs sophisticated heuristics to analyze CAN message data:

### 1. Message Decoding

- Extract J1939 fields (PGN, source address, priority)
- Validate message format and structure
- Group messages by PGN for analysis

### 2. Signal Detection

- Analyze each byte position for patterns
- Detect multi-byte signals (16-bit, 32-bit)
- Determine byte order (little/big endian)
- Identify signal types (sensor, counter, enumeration, constant)

### 3. Scaling Detection

- Apply J1939 standard scaling factors
- Analyze value ranges for appropriate scaling
- Detect common offsets (e.g., -40°C for temperature)
- Infer units based on value patterns

### 4. Confidence Scoring

- Calculate confidence metrics for each signal
- Filter low-confidence signals
- Provide transparency in analysis assumptions

## DBC File Features

Generated DBC files include:

- **Proper J1939 formatting** with extended CAN IDs
- **Signal definitions** with scaling, offset, and units
- **Message attributes** including PGN, source address, priority
- **Comments** with analysis details and confidence scores
- **Value tables** for enumeration signals
- **Multiplexing support** where detected
- **Node definitions** based on source addresses

## Assumptions and Limitations

### Assumptions Made

- Signals are byte-aligned unless multi-byte patterns are detected
- Little-endian byte order is preferred unless big-endian shows better patterns
- Standard J1939 scaling factors are applied where appropriate
- Temperature signals use -40°C offset convention
- Enumeration signals have ≤16 unique values

### Limitations

- No physical vehicle testing capability
- Scaling factors are estimated, not measured
- Complex multiplexing may require manual verification
- Proprietary signal meanings are not decoded
- Some edge cases may not be handled perfectly

## File Structure

```
j1939_analyzer/
├── j1939_analyzer.py      # Main entry point
├── mf4_reader.py          # MF4 file reading
├── j1939_decoder.py       # J1939 protocol handling
├── signal_analyzer.py     # Signal analysis logic
├── dbc_generator.py       # DBC file generation
├── utils.py               # Common utilities
├── requirements.txt       # Dependencies
└── README.md             # This file
```

## Example Output

### DBC File Structure

```dbc
// J1939 DBC File Generated on 2024-01-15 10:30:00
// Generated by J1939 CAN Traffic Analyzer

VERSION ""

NS_ :
    NS_DESC_
    CM_
    BA_DEF_
    ...

BU_: Engine Transmission Brakes

BO_ 61444 EEC1: 8 Engine
 SG_ Engine_Speed : 24|16@1+ (0.125,0) [0|8031.875] "rpm" Vector__XXX
 SG_ Actual_Engine_Percent_Torque : 16|8@1+ (1,-125) [-125|125] "%" Vector__XXX

CM_ BO_ 61444 "PGN F004 - 1250 messages analyzed";
CM_ SG_ 61444 Engine_Speed "Engine speed sensor data (Type: sensor, Confidence: 0.95)";
```

### Analysis Report

```
J1939 CAN Traffic Analysis Report
==================================================

Total Messages: 15420
Unique PGNs: 23

PGN Analysis:
--------------------
PGN F004 (61444): 1250 messages
  Name: Electronic_Engine_Controller_1
  Type: Standard
  Signals: 4
    Engine_Speed: Engine speed sensor data
    Actual_Engine_Percent_Torque: Engine torque percentage
```

## Contributing

This is a specialized tool for J1939 analysis. Key areas for enhancement:

1. **Additional PGN Support**: Expand the built-in PGN database
2. **Improved Heuristics**: Better signal detection algorithms
3. **Multiplexing**: Enhanced multiplexed signal handling
4. **Validation**: More comprehensive DBC syntax validation
5. **Performance**: Optimization for large MF4 files

## License

This tool is provided as-is for educational and professional use in J1939 analysis and reverse engineering applications.

## Disclaimer

This tool generates DBC files based on statistical analysis of CAN traffic. The generated signal definitions are estimates and should be validated against actual vehicle behavior and manufacturer specifications where possible. Use in safety-critical applications requires thorough verification.
