"""
J1939 Message Decoder
Handles decoding of raw CAN messages into J1939 format and PGN identification
"""

import logging
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

from utils import CANMessage, J1939Message, J1939Utils, PGNDefinition, SignalDefinition


class J1939Decoder:
    """Decoder for J1939 CAN messages"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.pgn_database = self._load_pgn_database()
        self.proprietary_pgns = set()
    
    def decode_messages(self, can_messages: List[CANMessage]) -> List[J1939Message]:
        """
        Decode raw CAN messages into J1939 messages
        
        Args:
            can_messages: List of raw CAN messages
            
        Returns:
            List of decoded J1939 messages
        """
        j1939_messages = []
        
        for can_msg in can_messages:
            try:
                # Check if this is a J1939 frame
                if not J1939Utils.is_j1939_frame(can_msg.can_id):
                    continue
                
                # Extract J1939 fields
                pgn = J1939Utils.extract_pgn(can_msg.can_id)
                source_addr = J1939Utils.extract_source_address(can_msg.can_id)
                dest_addr = J1939Utils.extract_destination_address(can_msg.can_id)
                priority = J1939Utils.extract_priority(can_msg.can_id)
                
                # Create J1939 message
                j1939_msg = J1939Message(
                    timestamp=can_msg.timestamp,
                    can_id=can_msg.can_id,
                    pgn=pgn,
                    source_address=source_addr,
                    destination_address=dest_addr,
                    priority=priority,
                    data=can_msg.data,
                    dlc=can_msg.dlc
                )
                
                j1939_messages.append(j1939_msg)
                
                # Track proprietary PGNs
                if self.is_proprietary_pgn(pgn):
                    self.proprietary_pgns.add(pgn)
                
            except Exception as e:
                self.logger.warning(f"Error decoding CAN message {can_msg.can_id:08X}: {e}")
                continue
        
        self.logger.info(f"Decoded {len(j1939_messages)} J1939 messages")
        if self.proprietary_pgns:
            self.logger.info(f"Found {len(self.proprietary_pgns)} proprietary PGNs")
        
        return j1939_messages
    
    def get_pgn_info(self, pgn: int) -> Dict:
        """
        Get information about a PGN
        
        Args:
            pgn: Parameter Group Number
            
        Returns:
            Dictionary with PGN information
        """
        if pgn in self.pgn_database:
            pgn_def = self.pgn_database[pgn]
            return {
                'name': pgn_def.name,
                'description': pgn_def.description,
                'length': pgn_def.length,
                'transmission_rate': pgn_def.transmission_rate,
                'type': 'Proprietary' if pgn_def.is_proprietary else 'Standard',
                'format': 'PDU1' if pgn_def.is_pdu1 else 'PDU2',
                'signals': list(pgn_def.signals.keys())
            }
        else:
            # Unknown PGN - try to classify
            return {
                'name': f'Unknown_PGN_{pgn:05X}',
                'description': f'Unknown PGN {pgn} (0x{pgn:05X})',
                'length': 8,  # Default length
                'transmission_rate': 'Unknown',
                'type': 'Proprietary' if self.is_proprietary_pgn(pgn) else 'Unknown',
                'format': 'PDU1' if (pgn & 0xFF00) < 0xF000 else 'PDU2',
                'signals': []
            }
    
    def is_proprietary_pgn(self, pgn: int) -> bool:
        """Check if PGN is proprietary"""
        # Proprietary PGN ranges
        proprietary_ranges = [
            (0xFF00, 0xFFFF),  # Proprietary A
            (0xEF00, 0xEFFF),  # Proprietary B (some ranges)
        ]
        
        return any(start <= pgn <= end for start, end in proprietary_ranges)
    
    def decode_message_signals(self, message: J1939Message) -> Dict[str, float]:
        """
        Decode signals from a J1939 message
        
        Args:
            message: J1939 message to decode
            
        Returns:
            Dictionary of signal name to value
        """
        signals = {}
        
        if message.pgn in self.pgn_database:
            pgn_def = self.pgn_database[message.pgn]
            
            for signal_name, signal_def in pgn_def.signals.items():
                try:
                    value = signal_def.extract_value(message.data)
                    if value is not None:
                        signals[signal_name] = value
                except Exception as e:
                    self.logger.warning(f"Error extracting signal {signal_name}: {e}")
        
        return signals
    
    def _load_pgn_database(self) -> Dict[int, PGNDefinition]:
        """Load PGN database with known J1939 messages"""
        pgn_db = {}
        
        # Engine Temperature 1 (PGN 65262 / 0xFEEE)
        pgn_db[65262] = PGNDefinition(
            pgn=65262,
            name="Engine_Temperature_1",
            description="Engine coolant temperature, fuel temperature, engine oil temperature, turbo oil temperature",
            length=8,
            transmission_rate="1 s",
            signals={
                "Engine_Coolant_Temperature": SignalDefinition(
                    name="Engine_Coolant_Temperature",
                    start_bit=0,
                    length=8,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1.0,
                    offset=-40.0,
                    min_value=-40.0,
                    max_value=210.0,
                    unit="°C",
                    description="Engine coolant temperature"
                ),
                "Fuel_Temperature": SignalDefinition(
                    name="Fuel_Temperature",
                    start_bit=8,
                    length=8,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1.0,
                    offset=-40.0,
                    min_value=-40.0,
                    max_value=210.0,
                    unit="°C",
                    description="Fuel temperature"
                ),
                "Engine_Oil_Temperature": SignalDefinition(
                    name="Engine_Oil_Temperature",
                    start_bit=16,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=0.03125,
                    offset=-273.0,
                    min_value=-273.0,
                    max_value=1735.0,
                    unit="°C",
                    description="Engine oil temperature"
                ),
                "Turbo_Oil_Temperature": SignalDefinition(
                    name="Turbo_Oil_Temperature",
                    start_bit=32,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=0.03125,
                    offset=-273.0,
                    min_value=-273.0,
                    max_value=1735.0,
                    unit="°C",
                    description="Turbocharger oil temperature"
                )
            }
        )
        
        # Electronic Engine Controller 1 (PGN 61444 / 0xF004)
        pgn_db[61444] = PGNDefinition(
            pgn=61444,
            name="Electronic_Engine_Controller_1",
            description="Engine torque, speed, and driver demand information",
            length=8,
            transmission_rate="10 ms",
            signals={
                "Engine_Torque_Mode": SignalDefinition(
                    name="Engine_Torque_Mode",
                    start_bit=0,
                    length=4,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1.0,
                    offset=0.0,
                    min_value=0.0,
                    max_value=15.0,
                    unit="",
                    description="Engine torque mode"
                ),
                "Driver_Demand_Engine_Percent_Torque": SignalDefinition(
                    name="Driver_Demand_Engine_Percent_Torque",
                    start_bit=8,
                    length=8,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1.0,
                    offset=-125.0,
                    min_value=-125.0,
                    max_value=125.0,
                    unit="%",
                    description="Driver's demand engine percent torque"
                ),
                "Actual_Engine_Percent_Torque": SignalDefinition(
                    name="Actual_Engine_Percent_Torque",
                    start_bit=16,
                    length=8,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1.0,
                    offset=-125.0,
                    min_value=-125.0,
                    max_value=125.0,
                    unit="%",
                    description="Actual engine percent torque"
                ),
                "Engine_Speed": SignalDefinition(
                    name="Engine_Speed",
                    start_bit=24,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=0.125,
                    offset=0.0,
                    min_value=0.0,
                    max_value=8031.875,
                    unit="rpm",
                    description="Engine speed"
                )
            }
        )
        
        # Vehicle Distance (PGN 65248 / 0xFEE0)
        pgn_db[65248] = PGNDefinition(
            pgn=65248,
            name="Vehicle_Distance",
            description="Total vehicle distance and trip distance",
            length=8,
            transmission_rate="5 s",
            signals={
                "Total_Vehicle_Distance": SignalDefinition(
                    name="Total_Vehicle_Distance",
                    start_bit=0,
                    length=32,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=0.125,
                    offset=0.0,
                    min_value=0.0,
                    max_value=526385151.875,
                    unit="km",
                    description="Total vehicle distance"
                ),
                "Trip_Distance": SignalDefinition(
                    name="Trip_Distance",
                    start_bit=32,
                    length=32,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=0.125,
                    offset=0.0,
                    min_value=0.0,
                    max_value=526385151.875,
                    unit="km",
                    description="Trip distance"
                )
            }
        )
        
        # Vehicle Speed (PGN 65265 / 0xFEF1)
        pgn_db[65265] = PGNDefinition(
            pgn=65265,
            name="Vehicle_Speed",
            description="Wheel-based and ground speed information",
            length=8,
            transmission_rate="100 ms",
            signals={
                "Wheel_Based_Vehicle_Speed": SignalDefinition(
                    name="Wheel_Based_Vehicle_Speed",
                    start_bit=8,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1/256,
                    offset=0.0,
                    min_value=0.0,
                    max_value=250.996,
                    unit="km/h",
                    description="Wheel-based vehicle speed"
                ),
                "Cruise_Control_Set_Speed": SignalDefinition(
                    name="Cruise_Control_Set_Speed",
                    start_bit=24,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1/256,
                    offset=0.0,
                    min_value=0.0,
                    max_value=250.996,
                    unit="km/h",
                    description="Cruise control set speed"
                )
            }
        )
        
        # Engine Fluid Level/Pressure 1 (PGN 65263 / 0xFEEF)
        pgn_db[65263] = PGNDefinition(
            pgn=65263,
            name="Engine_Fluid_Level_Pressure_1",
            description="Engine oil pressure, crankcase pressure, coolant pressure, fuel pressure",
            length=8,
            transmission_rate="500 ms",
            signals={
                "Engine_Fuel_Delivery_Pressure": SignalDefinition(
                    name="Engine_Fuel_Delivery_Pressure",
                    start_bit=0,
                    length=8,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=4.0,
                    offset=0.0,
                    min_value=0.0,
                    max_value=1000.0,
                    unit="kPa",
                    description="Engine fuel delivery pressure"
                ),
                "Engine_Oil_Pressure": SignalDefinition(
                    name="Engine_Oil_Pressure",
                    start_bit=24,
                    length=8,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=4.0,
                    offset=0.0,
                    min_value=0.0,
                    max_value=1000.0,
                    unit="kPa",
                    description="Engine oil pressure"
                ),
                "Engine_Crankcase_Pressure": SignalDefinition(
                    name="Engine_Crankcase_Pressure",
                    start_bit=32,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=0.00390625,
                    offset=-125.0,
                    min_value=-125.0,
                    max_value=130.0,
                    unit="kPa",
                    description="Engine crankcase pressure"
                ),
                "Engine_Coolant_Pressure": SignalDefinition(
                    name="Engine_Coolant_Pressure",
                    start_bit=48,
                    length=8,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=2.0,
                    offset=0.0,
                    min_value=0.0,
                    max_value=500.0,
                    unit="kPa",
                    description="Engine coolant pressure"
                )
            }
        )
        
        # Fuel Economy (PGN 65266 / 0xFEF2)
        pgn_db[65266] = PGNDefinition(
            pgn=65266,
            name="Fuel_Economy",
            description="Fuel rate and instantaneous fuel economy",
            length=8,
            transmission_rate="1 s",
            signals={
                "Engine_Fuel_Rate": SignalDefinition(
                    name="Engine_Fuel_Rate",
                    start_bit=0,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=0.05,
                    offset=0.0,
                    min_value=0.0,
                    max_value=3212.75,
                    unit="L/h",
                    description="Engine fuel rate"
                ),
                "Engine_Instantaneous_Fuel_Economy": SignalDefinition(
                    name="Engine_Instantaneous_Fuel_Economy",
                    start_bit=16,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1/512,
                    offset=0.0,
                    min_value=0.0,
                    max_value=125.5,
                    unit="km/L",
                    description="Engine instantaneous fuel economy"
                ),
                "Engine_Average_Fuel_Economy": SignalDefinition(
                    name="Engine_Average_Fuel_Economy",
                    start_bit=32,
                    length=16,
                    byte_order="little_endian",
                    value_type="unsigned",
                    scale=1/512,
                    offset=0.0,
                    min_value=0.0,
                    max_value=125.5,
                    unit="km/L",
                    description="Engine average fuel economy"
                )
            }
        )
        
        # Add more standard PGNs as needed...
        
        return pgn_db
    
    def add_custom_pgn(self, pgn_def: PGNDefinition):
        """Add a custom PGN definition to the database"""
        self.pgn_database[pgn_def.pgn] = pgn_def
        self.logger.info(f"Added custom PGN {pgn_def.pgn:05X}: {pgn_def.name}")
    
    def get_all_pgns(self) -> List[int]:
        """Get list of all known PGNs"""
        return list(self.pgn_database.keys())
    
    def get_pgn_signals(self, pgn: int) -> Dict[str, SignalDefinition]:
        """Get signal definitions for a PGN"""
        if pgn in self.pgn_database:
            return self.pgn_database[pgn].signals
        return {}
    
    def analyze_unknown_pgn(self, messages: List[J1939Message]) -> Dict:
        """
        Analyze an unknown PGN to infer signal structure
        
        Args:
            messages: List of messages for the same PGN
            
        Returns:
            Dictionary with analysis results
        """
        if not messages:
            return {}
        
        pgn = messages[0].pgn
        analysis = {
            'pgn': pgn,
            'message_count': len(messages),
            'data_length': messages[0].dlc,
            'byte_analysis': {},
            'potential_signals': []
        }
        
        # Analyze each byte position
        for byte_pos in range(messages[0].dlc):
            byte_values = []
            for msg in messages:
                if byte_pos < len(msg.data):
                    byte_values.append(msg.data[byte_pos])
            
            if byte_values:
                analysis['byte_analysis'][byte_pos] = {
                    'min': min(byte_values),
                    'max': max(byte_values),
                    'unique_values': len(set(byte_values)),
                    'constant': len(set(byte_values)) == 1,
                    'values': byte_values[:10]  # Sample values
                }
                
                # Detect potential signal types
                if len(set(byte_values)) == 1:
                    # Constant value - might be reserved or status
                    signal_type = "constant"
                elif len(set(byte_values)) <= 16:
                    # Few unique values - might be enumeration or status
                    signal_type = "enumeration"
                elif max(byte_values) - min(byte_values) > 200:
                    # Large range - might be sensor data
                    signal_type = "sensor_data"
                else:
                    signal_type = "unknown"
                
                analysis['byte_analysis'][byte_pos]['signal_type'] = signal_type
        
        return analysis
