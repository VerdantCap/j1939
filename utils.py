"""
Utility classes and functions for J1939 CAN analysis
"""

import logging
import sys
from dataclasses import dataclass
from typing import Optional, Dict, Any
from enum import Enum


def setup_logging(level: str = "INFO"):
    """Setup logging configuration"""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('j1939_analyzer.log')
        ]
    )


@dataclass
class CANMessage:
    """Represents a raw CAN message"""
    timestamp: float
    can_id: int
    data: bytes
    dlc: int
    
    def __post_init__(self):
        """Validate CAN message data"""
        if self.dlc > 8:
            raise ValueError(f"Invalid DLC: {self.dlc}")
        if len(self.data) > 8:
            raise ValueError(f"Data too long: {len(self.data)} bytes")


@dataclass
class J1939Message:
    """Represents a decoded J1939 message"""
    timestamp: float
    can_id: int
    pgn: int
    source_address: int
    destination_address: Optional[int]
    priority: int
    data: bytes
    dlc: int
    
    @property
    def is_pdu1(self) -> bool:
        """Check if this is a PDU1 format message"""
        return (self.pgn & 0xFF00) < 0xF000
    
    @property
    def is_pdu2(self) -> bool:
        """Check if this is a PDU2 format message"""
        return not self.is_pdu1
    
    @property
    def is_broadcast(self) -> bool:
        """Check if this is a broadcast message"""
        return self.destination_address == 0xFF if self.destination_address is not None else False


class J1939Priority(Enum):
    """J1939 message priorities"""
    HIGHEST = 0
    HIGH = 1
    MEDIUM_HIGH = 2
    MEDIUM = 3
    MEDIUM_LOW = 4
    LOW = 5
    LOWEST = 6
    NETWORK_MANAGEMENT = 7


@dataclass
class SignalDefinition:
    """Definition of a signal within a J1939 message"""
    name: str
    start_bit: int
    length: int
    byte_order: str  # 'little_endian' or 'big_endian'
    value_type: str  # 'unsigned', 'signed', 'float'
    scale: float
    offset: float
    min_value: Optional[float]
    max_value: Optional[float]
    unit: str
    description: str
    
    def extract_value(self, data: bytes) -> Optional[float]:
        """Extract signal value from message data"""
        try:
            if self.start_bit + self.length > len(data) * 8:
                return None
            
            # Extract bits
            start_byte = self.start_bit // 8
            start_bit_in_byte = self.start_bit % 8
            
            # Simple extraction for byte-aligned signals
            if self.length == 8 and start_bit_in_byte == 0:
                raw_value = data[start_byte]
            elif self.length == 16 and start_bit_in_byte == 0:
                if start_byte + 1 < len(data):
                    if self.byte_order == 'little_endian':
                        raw_value = data[start_byte] | (data[start_byte + 1] << 8)
                    else:
                        raw_value = (data[start_byte] << 8) | data[start_byte + 1]
                else:
                    return None
            elif self.length == 32 and start_bit_in_byte == 0:
                if start_byte + 3 < len(data):
                    if self.byte_order == 'little_endian':
                        raw_value = (data[start_byte] | 
                                   (data[start_byte + 1] << 8) |
                                   (data[start_byte + 2] << 16) |
                                   (data[start_byte + 3] << 24))
                    else:
                        raw_value = ((data[start_byte] << 24) |
                                   (data[start_byte + 1] << 16) |
                                   (data[start_byte + 2] << 8) |
                                   data[start_byte + 3])
                else:
                    return None
            else:
                # Complex bit extraction
                raw_value = self._extract_bits(data, self.start_bit, self.length)
            
            # Handle signed values
            if self.value_type == 'signed':
                if raw_value >= (1 << (self.length - 1)):
                    raw_value -= (1 << self.length)
            
            # Apply scaling and offset
            return raw_value * self.scale + self.offset
            
        except Exception:
            return None
    
    def _extract_bits(self, data: bytes, start_bit: int, length: int) -> int:
        """Extract arbitrary bit range from data"""
        value = 0
        for i in range(length):
            bit_pos = start_bit + i
            byte_pos = bit_pos // 8
            bit_in_byte = bit_pos % 8
            
            if byte_pos < len(data):
                if (data[byte_pos] >> bit_in_byte) & 1:
                    value |= (1 << i)
        
        return value


@dataclass
class PGNDefinition:
    """Definition of a J1939 PGN"""
    pgn: int
    name: str
    description: str
    length: int
    transmission_rate: Optional[str]
    signals: Dict[str, SignalDefinition]
    is_proprietary: bool = False
    
    @property
    def is_pdu1(self) -> bool:
        """Check if this PGN uses PDU1 format"""
        return (self.pgn & 0xFF00) < 0xF000
    
    @property
    def is_pdu2(self) -> bool:
        """Check if this PGN uses PDU2 format"""
        return not self.is_pdu1


class BitExtractor:
    """Utility class for extracting bits from byte arrays"""
    
    @staticmethod
    def extract_bits(data: bytes, start_bit: int, length: int, 
                    byte_order: str = 'little_endian') -> int:
        """
        Extract bits from byte array
        
        Args:
            data: Byte array
            start_bit: Starting bit position (0-based)
            length: Number of bits to extract
            byte_order: 'little_endian' or 'big_endian'
            
        Returns:
            Extracted value as integer
        """
        if start_bit + length > len(data) * 8:
            raise ValueError("Bit range exceeds data length")
        
        value = 0
        
        if byte_order == 'little_endian':
            for i in range(length):
                bit_pos = start_bit + i
                byte_pos = bit_pos // 8
                bit_in_byte = bit_pos % 8
                
                if (data[byte_pos] >> bit_in_byte) & 1:
                    value |= (1 << i)
        else:
            # Big endian bit extraction
            for i in range(length):
                bit_pos = start_bit + i
                byte_pos = bit_pos // 8
                bit_in_byte = 7 - (bit_pos % 8)  # Reverse bit order
                
                if (data[byte_pos] >> bit_in_byte) & 1:
                    value |= (1 << (length - 1 - i))
        
        return value
    
    @staticmethod
    def extract_signed(data: bytes, start_bit: int, length: int,
                      byte_order: str = 'little_endian') -> int:
        """Extract signed integer from bit range"""
        value = BitExtractor.extract_bits(data, start_bit, length, byte_order)
        
        # Convert to signed
        if value >= (1 << (length - 1)):
            value -= (1 << length)
        
        return value
    
    @staticmethod
    def extract_float(data: bytes, start_bit: int, length: int,
                     scale: float = 1.0, offset: float = 0.0,
                     byte_order: str = 'little_endian') -> float:
        """Extract scaled float value from bit range"""
        raw_value = BitExtractor.extract_bits(data, start_bit, length, byte_order)
        return raw_value * scale + offset


class J1939Utils:
    """Utility functions for J1939 protocol handling"""
    
    @staticmethod
    def extract_pgn(can_id: int) -> int:
        """Extract PGN from CAN ID"""
        if can_id & 0x10000000:  # Extended frame
            # J1939 uses 29-bit extended frames
            pdu_format = (can_id >> 16) & 0xFF
            pdu_specific = (can_id >> 8) & 0xFF
            
            if pdu_format < 240:  # PDU1 format
                # PGN = PDU Format + 0x00 (PDU Specific is destination)
                return (pdu_format << 8)
            else:  # PDU2 format
                # PGN = PDU Format + PDU Specific
                return (pdu_format << 8) | pdu_specific
        else:
            # Standard frame - not typical for J1939
            return can_id & 0x7FF
    
    @staticmethod
    def extract_source_address(can_id: int) -> int:
        """Extract source address from CAN ID"""
        return can_id & 0xFF
    
    @staticmethod
    def extract_destination_address(can_id: int) -> Optional[int]:
        """Extract destination address from CAN ID (PDU1 only)"""
        if can_id & 0x10000000:  # Extended frame
            pdu_format = (can_id >> 16) & 0xFF
            if pdu_format < 240:  # PDU1 format
                return (can_id >> 8) & 0xFF
        return None
    
    @staticmethod
    def extract_priority(can_id: int) -> int:
        """Extract priority from CAN ID"""
        if can_id & 0x10000000:  # Extended frame
            return (can_id >> 26) & 0x07
        else:
            return 6  # Default priority for standard frames
    
    @staticmethod
    def is_j1939_frame(can_id: int) -> bool:
        """Check if CAN ID represents a J1939 frame"""
        # J1939 uses 29-bit extended frames
        if not (can_id & 0x10000000):
            return False
        
        # Check if it's in the J1939 address range
        # J1939 uses specific PGN ranges
        pgn = J1939Utils.extract_pgn(can_id)
        
        # Common J1939 PGN ranges
        j1939_ranges = [
            (0x0000, 0xEFFF),  # Standard PGNs
            (0xF000, 0xFEFF),  # Network management and diagnostics
            (0xFF00, 0xFFFF),  # Proprietary PGNs
        ]
        
        return any(start <= pgn <= end for start, end in j1939_ranges)
    
    @staticmethod
    def format_pgn(pgn: int) -> str:
        """Format PGN for display"""
        return f"0x{pgn:05X} ({pgn})"
    
    @staticmethod
    def format_can_id(can_id: int) -> str:
        """Format CAN ID for display"""
        if can_id & 0x10000000:
            return f"0x{can_id:08X}"
        else:
            return f"0x{can_id:03X}"


class DataValidator:
    """Utility class for validating extracted data"""
    
    @staticmethod
    def is_valid_range(value: float, min_val: Optional[float], 
                      max_val: Optional[float]) -> bool:
        """Check if value is within valid range"""
        if min_val is not None and value < min_val:
            return False
        if max_val is not None and value > max_val:
            return False
        return True
    
    @staticmethod
    def is_error_value(value: int, length: int) -> bool:
        """Check if value represents an error/invalid state"""
        # Common J1939 error values
        max_value = (1 << length) - 1
        
        # All 1s often indicates error/not available
        if value == max_value:
            return True
        
        # All 1s except LSB often indicates error
        if value == max_value - 1:
            return True
        
        return False
    
    @staticmethod
    def detect_scaling_factor(values: list, expected_range: tuple) -> float:
        """Attempt to detect scaling factor from data"""
        if not values:
            return 1.0
        
        min_val, max_val = min(values), max(values)
        expected_min, expected_max = expected_range
        
        # Simple heuristic for scaling detection
        if max_val > 0:
            scale_candidate = expected_max / max_val
            if 0.001 <= scale_candidate <= 1000:  # Reasonable scaling range
                return scale_candidate
        
        return 1.0


# Common J1939 constants
J1939_BROADCAST_ADDRESS = 0xFF
J1939_NULL_ADDRESS = 0xFE
J1939_GLOBAL_ADDRESS = 0xFF

# Common scaling factors used in J1939
COMMON_SCALES = {
    'percent': 0.4,           # 0.4%/bit
    'rpm': 0.125,             # 0.125 rpm/bit
    'temperature': 1.0,       # 1°C/bit, offset -40
    'pressure': 0.5,          # 0.5 kPa/bit
    'speed': 1/256,           # 1/256 km/h/bit
    'voltage': 0.05,          # 0.05V/bit
    'current': 0.1,           # 0.1A/bit
    'fuel_rate': 0.05,        # 0.05 L/h/bit
    'torque': 1.0,            # 1 Nm/bit
    'power': 0.5,             # 0.5 kW/bit
}

# Common offsets used in J1939
COMMON_OFFSETS = {
    'temperature': -40,       # Temperature offset
    'pressure_gauge': -100,   # Gauge pressure offset
}
