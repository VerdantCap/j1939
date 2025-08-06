"""
Signal Analyzer for J1939 Messages
Analyzes message data to identify and characterize signals
"""

import logging
import statistics
from typing import Dict, List, Optional, Tuple, Set
from collections import defaultdict, Counter
import numpy as np

from utils import J1939Message, SignalDefinition, DataValidator, COMMON_SCALES, COMMON_OFFSETS


class SignalAnalyzer:
    """Analyzer for identifying signals in J1939 message data"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.analysis_cache = {}
    
    def analyze_all_pgns(self, messages_by_pgn: Dict[int, List[J1939Message]]) -> Dict[int, Dict]:
        """
        Analyze signals for all PGNs
        
        Args:
            messages_by_pgn: Dictionary mapping PGN to list of messages
            
        Returns:
            Dictionary mapping PGN to signal analysis results
        """
        analyzed_signals = {}
        
        for pgn, messages in messages_by_pgn.items():
            try:
                self.logger.info(f"Analyzing PGN {pgn:05X} with {len(messages)} messages")
                signals = self.analyze_pgn_signals(pgn, messages)
                if signals:
                    analyzed_signals[pgn] = signals
                    self.logger.info(f"Found {len(signals)} signals in PGN {pgn:05X}")
            except Exception as e:
                self.logger.error(f"Error analyzing PGN {pgn:05X}: {e}")
                continue
        
        return analyzed_signals
    
    def analyze_pgn_signals(self, pgn: int, messages: List[J1939Message]) -> Dict[str, Dict]:
        """
        Analyze signals within a specific PGN
        
        Args:
            pgn: Parameter Group Number
            messages: List of messages for this PGN
            
        Returns:
            Dictionary of signal definitions
        """
        if not messages:
            return {}
        
        # Cache key for this analysis
        cache_key = f"{pgn}_{len(messages)}_{hash(tuple(msg.data for msg in messages[:10]))}"
        if cache_key in self.analysis_cache:
            return self.analysis_cache[cache_key]
        
        signals = {}
        data_length = messages[0].dlc
        
        # Analyze each byte position
        for byte_pos in range(data_length):
            byte_signals = self._analyze_byte_position(messages, byte_pos)
            signals.update(byte_signals)
        
        # Analyze multi-byte patterns
        multi_byte_signals = self._analyze_multi_byte_patterns(messages)
        signals.update(multi_byte_signals)
        
        # Filter and refine signals
        refined_signals = self._refine_signals(signals, messages)
        
        # Cache results
        self.analysis_cache[cache_key] = refined_signals
        
        return refined_signals
    
    def _analyze_byte_position(self, messages: List[J1939Message], byte_pos: int) -> Dict[str, Dict]:
        """Analyze a single byte position across all messages"""
        byte_values = []
        timestamps = []
        
        for msg in messages:
            if byte_pos < len(msg.data):
                byte_values.append(msg.data[byte_pos])
                timestamps.append(msg.timestamp)
        
        if not byte_values:
            return {}
        
        # Basic statistics
        stats = self._calculate_byte_statistics(byte_values)
        
        # Determine signal characteristics
        signal_info = self._characterize_byte_signal(byte_values, timestamps, byte_pos)
        
        if signal_info:
            signal_name = f"Signal_Byte_{byte_pos}"
            return {signal_name: {**stats, **signal_info}}
        
        return {}
    
    def _analyze_multi_byte_patterns(self, messages: List[J1939Message]) -> Dict[str, Dict]:
        """Analyze multi-byte patterns (16-bit, 32-bit values)"""
        signals = {}
        data_length = messages[0].dlc
        
        # Analyze 16-bit patterns
        for start_byte in range(0, data_length - 1, 2):
            signal_info = self._analyze_16bit_pattern(messages, start_byte)
            if signal_info:
                signal_name = f"Signal_16bit_{start_byte}_{start_byte+1}"
                signals[signal_name] = signal_info
        
        # Analyze 32-bit patterns
        for start_byte in range(0, data_length - 3, 4):
            signal_info = self._analyze_32bit_pattern(messages, start_byte)
            if signal_info:
                signal_name = f"Signal_32bit_{start_byte}_{start_byte+3}"
                signals[signal_name] = signal_info
        
        return signals
    
    def _analyze_16bit_pattern(self, messages: List[J1939Message], start_byte: int) -> Optional[Dict]:
        """Analyze 16-bit value pattern"""
        values_le = []  # Little endian
        values_be = []  # Big endian
        timestamps = []
        
        for msg in messages:
            if start_byte + 1 < len(msg.data):
                # Little endian
                val_le = msg.data[start_byte] | (msg.data[start_byte + 1] << 8)
                values_le.append(val_le)
                
                # Big endian
                val_be = (msg.data[start_byte] << 8) | msg.data[start_byte + 1]
                values_be.append(val_be)
                
                timestamps.append(msg.timestamp)
        
        if not values_le:
            return None
        
        # Determine which endianness makes more sense
        le_analysis = self._analyze_value_pattern(values_le, timestamps)
        be_analysis = self._analyze_value_pattern(values_be, timestamps)
        
        # Choose the endianness that shows more variation or better patterns
        if le_analysis['variation_score'] > be_analysis['variation_score']:
            chosen_analysis = le_analysis
            chosen_analysis['byte_order'] = 'little_endian'
        else:
            chosen_analysis = be_analysis
            chosen_analysis['byte_order'] = 'big_endian'
        
        chosen_analysis.update({
            'start_bit': start_byte * 8,
            'length': 16,
            'data_type': '16-bit'
        })
        
        return chosen_analysis
    
    def _analyze_32bit_pattern(self, messages: List[J1939Message], start_byte: int) -> Optional[Dict]:
        """Analyze 32-bit value pattern"""
        values_le = []  # Little endian
        values_be = []  # Big endian
        timestamps = []
        
        for msg in messages:
            if start_byte + 3 < len(msg.data):
                # Little endian
                val_le = (msg.data[start_byte] |
                         (msg.data[start_byte + 1] << 8) |
                         (msg.data[start_byte + 2] << 16) |
                         (msg.data[start_byte + 3] << 24))
                values_le.append(val_le)
                
                # Big endian
                val_be = ((msg.data[start_byte] << 24) |
                         (msg.data[start_byte + 1] << 16) |
                         (msg.data[start_byte + 2] << 8) |
                         msg.data[start_byte + 3])
                values_be.append(val_be)
                
                timestamps.append(msg.timestamp)
        
        if not values_le:
            return None
        
        # Determine which endianness makes more sense
        le_analysis = self._analyze_value_pattern(values_le, timestamps)
        be_analysis = self._analyze_value_pattern(values_be, timestamps)
        
        # Choose the endianness that shows more variation or better patterns
        if le_analysis['variation_score'] > be_analysis['variation_score']:
            chosen_analysis = le_analysis
            chosen_analysis['byte_order'] = 'little_endian'
        else:
            chosen_analysis = be_analysis
            chosen_analysis['byte_order'] = 'big_endian'
        
        chosen_analysis.update({
            'start_bit': start_byte * 8,
            'length': 32,
            'data_type': '32-bit'
        })
        
        return chosen_analysis
    
    def _calculate_byte_statistics(self, values: List[int]) -> Dict:
        """Calculate basic statistics for byte values"""
        return {
            'min_value': min(values),
            'max_value': max(values),
            'mean_value': statistics.mean(values),
            'median_value': statistics.median(values),
            'unique_count': len(set(values)),
            'total_count': len(values),
            'is_constant': len(set(values)) == 1,
            'value_range': max(values) - min(values)
        }
    
    def _characterize_byte_signal(self, values: List[int], timestamps: List[float], byte_pos: int) -> Optional[Dict]:
        """Characterize the signal type and properties of a byte"""
        unique_values = set(values)
        
        # Skip if constant (unless it's a meaningful constant)
        if len(unique_values) == 1:
            constant_val = list(unique_values)[0]
            if constant_val in [0, 0xFF]:  # Common padding/error values
                return None
            return {
                'signal_type': 'constant',
                'description': f'Constant value at byte {byte_pos}',
                'scale': 1.0,
                'offset': 0.0,
                'unit': '',
                'start_bit': byte_pos * 8,
                'length': 8
            }
        
        # Analyze value patterns
        analysis = self._analyze_value_pattern(values, timestamps)
        
        # Determine signal type
        if len(unique_values) <= 16:
            signal_type = 'enumeration'
            description = f'Enumeration signal at byte {byte_pos}'
        elif analysis.get('is_counter', False):
            signal_type = 'counter'
            description = f'Counter signal at byte {byte_pos}'
        elif analysis.get('has_trend', False):
            signal_type = 'sensor'
            description = f'Sensor data at byte {byte_pos}'
        else:
            signal_type = 'data'
            description = f'Data signal at byte {byte_pos}'
        
        # Detect scaling
        scale, offset = self._detect_scaling(values, signal_type)
        
        return {
            'signal_type': signal_type,
            'description': description,
            'scale': scale,
            'offset': offset,
            'unit': self._guess_unit(values, signal_type),
            'start_bit': byte_pos * 8,
            'length': 8,
            **analysis
        }
    
    def _analyze_value_pattern(self, values: List[int], timestamps: List[float]) -> Dict:
        """Analyze patterns in value sequences"""
        analysis = {
            'variation_score': 0,
            'is_counter': False,
            'has_trend': False,
            'is_periodic': False,
            'change_rate': 0
        }
        
        if len(values) < 2:
            return analysis
        
        # Calculate variation score
        if len(set(values)) > 1:
            analysis['variation_score'] = len(set(values)) / len(values)
        
        # Check for counter pattern
        differences = [values[i+1] - values[i] for i in range(len(values)-1)]
        positive_diffs = sum(1 for d in differences if d > 0)
        negative_diffs = sum(1 for d in differences if d < 0)
        
        if positive_diffs > len(differences) * 0.8:  # Mostly increasing
            analysis['is_counter'] = True
            analysis['has_trend'] = True
        elif negative_diffs > len(differences) * 0.8:  # Mostly decreasing
            analysis['has_trend'] = True
        
        # Calculate change rate
        if len(timestamps) == len(values) and len(timestamps) > 1:
            time_span = timestamps[-1] - timestamps[0]
            if time_span > 0:
                value_change = abs(values[-1] - values[0])
                analysis['change_rate'] = value_change / time_span
        
        # Check for periodic patterns
        if len(values) > 10:
            analysis['is_periodic'] = self._detect_periodicity(values)
        
        return analysis
    
    def _detect_periodicity(self, values: List[int]) -> bool:
        """Detect if values show periodic behavior"""
        try:
            # Simple autocorrelation check
            if len(values) < 20:
                return False
            
            # Look for repeating patterns
            for period in range(2, min(len(values) // 4, 20)):
                matches = 0
                for i in range(len(values) - period):
                    if values[i] == values[i + period]:
                        matches += 1
                
                if matches > len(values) * 0.6:  # 60% match threshold
                    return True
            
            return False
        except:
            return False
    
    def _detect_scaling(self, values: List[int], signal_type: str) -> Tuple[float, float]:
        """Detect appropriate scaling factor and offset"""
        scale = 1.0
        offset = 0.0
        
        if signal_type in ['enumeration', 'constant']:
            return scale, offset
        
        value_range = max(values) - min(values)
        
        # Check common J1939 scaling patterns
        if signal_type == 'sensor':
            # Temperature signals often have -40°C offset
            if min(values) < 50 and max(values) < 300:
                offset = -40.0  # Common temperature offset
            
            # Pressure signals often use specific scales
            if value_range > 200:
                scale = 0.5  # Common pressure scale (0.5 kPa/bit)
        
        # Try to detect scaling from value patterns
        if value_range > 0:
            # Look for common scaling factors
            for scale_name, scale_val in COMMON_SCALES.items():
                scaled_range = value_range * scale_val
                if 1 <= scaled_range <= 10000:  # Reasonable physical range
                    scale = scale_val
                    break
        
        return scale, offset
    
    def _guess_unit(self, values: List[int], signal_type: str) -> str:
        """Guess the unit based on value patterns and signal type"""
        if signal_type in ['enumeration', 'constant', 'counter']:
            return ''
        
        value_range = max(values) - min(values)
        max_val = max(values)
        
        # Heuristics for common units
        if max_val <= 100 and value_range > 10:
            return '%'  # Percentage
        elif max_val <= 8000 and value_range > 100:
            return 'rpm'  # Engine speed
        elif max_val <= 300 and min(values) < 100:
            return '°C'  # Temperature
        elif max_val > 1000:
            return 'kPa'  # Pressure
        elif max_val <= 255 and value_range > 50:
            return 'km/h'  # Speed
        
        return ''  # Unknown unit
    
    def _refine_signals(self, signals: Dict[str, Dict], messages: List[J1939Message]) -> Dict[str, Dict]:
        """Refine and filter signal definitions"""
        refined = {}
        
        for signal_name, signal_info in signals.items():
            # Skip signals with very low variation (likely noise or padding)
            if signal_info.get('variation_score', 0) < 0.1 and signal_info.get('signal_type') != 'constant':
                continue
            
            # Skip signals that are likely error values
            if signal_info.get('max_value', 0) == 255 and signal_info.get('min_value', 0) == 255:
                continue
            
            # Add confidence score
            confidence = self._calculate_confidence_score(signal_info)
            signal_info['confidence'] = confidence
            
            # Only include signals with reasonable confidence
            if confidence > 0.3:
                refined[signal_name] = signal_info
        
        return refined
    
    def _calculate_confidence_score(self, signal_info: Dict) -> float:
        """Calculate confidence score for a signal definition"""
        score = 0.0
        
        # Base score from variation
        variation = signal_info.get('variation_score', 0)
        score += min(variation * 2, 0.5)  # Max 0.5 from variation
        
        # Bonus for recognized patterns
        if signal_info.get('is_counter', False):
            score += 0.3
        elif signal_info.get('has_trend', False):
            score += 0.2
        
        # Bonus for reasonable value ranges
        value_range = signal_info.get('value_range', 0)
        if 1 < value_range < 200:
            score += 0.2
        
        # Bonus for non-constant signals
        if not signal_info.get('is_constant', False):
            score += 0.1
        
        # Penalty for very small ranges (likely noise)
        if value_range < 2:
            score -= 0.2
        
        return max(0.0, min(1.0, score))
    
    def create_signal_definition(self, signal_name: str, signal_info: Dict) -> SignalDefinition:
        """Create a SignalDefinition object from analysis results"""
        return SignalDefinition(
            name=signal_name,
            start_bit=signal_info.get('start_bit', 0),
            length=signal_info.get('length', 8),
            byte_order=signal_info.get('byte_order', 'little_endian'),
            value_type='unsigned',  # Default to unsigned
            scale=signal_info.get('scale', 1.0),
            offset=signal_info.get('offset', 0.0),
            min_value=signal_info.get('min_value'),
            max_value=signal_info.get('max_value'),
            unit=signal_info.get('unit', ''),
            description=signal_info.get('description', f'Analyzed signal {signal_name}')
        )
    
    def detect_multiplexing(self, messages: List[J1939Message]) -> Dict:
        """Detect multiplexed signals in message data"""
        if not messages:
            return {}
        
        # Look for multiplexing patterns
        # Typically, one byte acts as a multiplexer switch
        multiplex_info = {}
        
        for mux_byte in range(messages[0].dlc):
            mux_values = [msg.data[mux_byte] for msg in messages if mux_byte < len(msg.data)]
            unique_mux = set(mux_values)
            
            if 2 <= len(unique_mux) <= 8:  # Reasonable number of multiplex values
                # Analyze data patterns for each multiplex value
                patterns = {}
                for mux_val in unique_mux:
                    matching_msgs = [msg for msg in messages 
                                   if mux_byte < len(msg.data) and msg.data[mux_byte] == mux_val]
                    
                    if len(matching_msgs) > 5:  # Enough samples
                        patterns[mux_val] = self._analyze_multiplexed_data(matching_msgs, mux_byte)
                
                if len(patterns) > 1:
                    multiplex_info[mux_byte] = {
                        'multiplexer_byte': mux_byte,
                        'multiplex_values': list(unique_mux),
                        'patterns': patterns
                    }
        
        return multiplex_info
    
    def _analyze_multiplexed_data(self, messages: List[J1939Message], mux_byte: int) -> Dict:
        """Analyze data pattern for a specific multiplex value"""
        # Analyze non-multiplexer bytes
        analysis = {}
        
        for byte_pos in range(messages[0].dlc):
            if byte_pos == mux_byte:
                continue  # Skip multiplexer byte
            
            byte_values = [msg.data[byte_pos] for msg in messages if byte_pos < len(msg.data)]
            if byte_values:
                stats = self._calculate_byte_statistics(byte_values)
                analysis[f'byte_{byte_pos}'] = stats
        
        return analysis
