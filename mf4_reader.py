"""
MF4 File Reader for CAN Data
Handles reading and parsing MF4 files containing CAN bus data
"""

import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import struct
from dataclasses import dataclass

try:
    from asammdf import MDF
    ASAMMDF_AVAILABLE = True
except ImportError:
    ASAMMDF_AVAILABLE = False

from utils import CANMessage


@dataclass
class MF4ChannelInfo:
    """Information about MF4 channels"""
    name: str
    unit: str
    comment: str
    samples: int


class MF4Reader:
    """Reader for MF4 files containing CAN data"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        if not ASAMMDF_AVAILABLE:
            self.logger.warning("asammdf not available, using fallback parser")
    
    def read_can_data(self, mf4_path: Path) -> List[CANMessage]:
        """
        Read CAN data from MF4 file
        
        Args:
            mf4_path: Path to MF4 file
            
        Returns:
            List of CAN messages
        """
        if ASAMMDF_AVAILABLE:
            return self._read_with_asammdf(mf4_path)
        else:
            return self._read_with_fallback(mf4_path)
    
    def _read_with_asammdf(self, mf4_path: Path) -> List[CANMessage]:
        """Read MF4 file using asammdf library"""
        try:
            self.logger.info(f"Reading MF4 file with asammdf: {mf4_path}")
            
            with MDF(mf4_path) as mdf:
                can_messages = []
                
                # Look for CAN channels
                can_channels = self._find_can_channels(mdf)
                
                if not can_channels:
                    self.logger.warning("No CAN channels found in MF4 file")
                    return []
                
                self.logger.info(f"Found {len(can_channels)} CAN channels")
                
                for channel_name in can_channels:
                    try:
                        # Get channel data
                        signal = mdf.get(channel_name)
                        
                        if signal is None or len(signal.samples) == 0:
                            continue
                        
                        # Extract CAN messages from signal
                        messages = self._extract_can_messages_from_signal(signal, channel_name)
                        can_messages.extend(messages)
                        
                    except Exception as e:
                        self.logger.warning(f"Error reading channel {channel_name}: {e}")
                        continue
                
                self.logger.info(f"Extracted {len(can_messages)} CAN messages")
                return sorted(can_messages, key=lambda x: x.timestamp)
                
        except Exception as e:
            self.logger.error(f"Error reading MF4 file with asammdf: {e}")
            return []
    
    def _read_with_fallback(self, mf4_path: Path) -> List[CANMessage]:
        """Fallback MF4 reader implementation"""
        try:
            self.logger.info(f"Reading MF4 file with fallback parser: {mf4_path}")
            
            # Basic MF4 structure parsing
            with open(mf4_path, 'rb') as f:
                # Read MF4 header
                header = f.read(64)
                if not header.startswith(b'MDF     '):
                    self.logger.error("Invalid MF4 file format")
                    return []
                
                # This is a simplified parser - in practice, you'd need
                # to implement full MF4 block structure parsing
                can_messages = self._parse_mf4_blocks(f)
                
            return can_messages
            
        except Exception as e:
            self.logger.error(f"Error reading MF4 file with fallback: {e}")
            return []
    
    def _find_can_channels(self, mdf) -> List[str]:
        """Find CAN-related channels in MDF file"""
        can_channels = []
        
        # Common CAN channel name patterns
        can_patterns = [
            'CAN', 'can', 'Bus', 'bus',
            'ID', 'Data', 'DLC', 'Timestamp'
        ]
        
        for channel_name in mdf.channels_db:
            channel_info = mdf.channels_db[channel_name][0]
            
            # Check if channel name suggests CAN data
            if any(pattern in channel_name for pattern in can_patterns):
                can_channels.append(channel_name)
                continue
            
            # Check channel comment for CAN indicators
            comment = getattr(channel_info, 'comment', '')
            if comment and any(pattern.lower() in comment.lower() for pattern in can_patterns):
                can_channels.append(channel_name)
        
        return can_channels
    
    def _extract_can_messages_from_signal(self, signal, channel_name: str) -> List[CANMessage]:
        """Extract CAN messages from a signal"""
        can_messages = []
        
        try:
            timestamps = signal.timestamps
            samples = signal.samples
            
            # Determine signal type based on channel name and data
            if 'ID' in channel_name.upper():
                # CAN ID channel
                can_messages.extend(self._process_id_channel(timestamps, samples))
            elif 'DATA' in channel_name.upper():
                # CAN data channel
                can_messages.extend(self._process_data_channel(timestamps, samples))
            elif 'DLC' in channel_name.upper():
                # Data Length Code channel
                can_messages.extend(self._process_dlc_channel(timestamps, samples))
            else:
                # Try to auto-detect format
                can_messages.extend(self._auto_detect_format(timestamps, samples, channel_name))
        
        except Exception as e:
            self.logger.warning(f"Error extracting messages from {channel_name}: {e}")
        
        return can_messages
    
    def _process_id_channel(self, timestamps, samples) -> List[CANMessage]:
        """Process CAN ID channel data"""
        messages = []
        
        for i, (timestamp, can_id) in enumerate(zip(timestamps, samples)):
            if isinstance(can_id, (int, float)) and can_id > 0:
                # Create placeholder message (will be completed with data from other channels)
                msg = CANMessage(
                    timestamp=float(timestamp),
                    can_id=int(can_id),
                    data=b'',
                    dlc=0
                )
                messages.append(msg)
        
        return messages
    
    def _process_data_channel(self, timestamps, samples) -> List[CANMessage]:
        """Process CAN data channel"""
        messages = []
        
        for timestamp, data in zip(timestamps, samples):
            if isinstance(data, (bytes, bytearray)):
                msg = CANMessage(
                    timestamp=float(timestamp),
                    can_id=0,  # Will be filled from ID channel
                    data=bytes(data),
                    dlc=len(data)
                )
                messages.append(msg)
            elif isinstance(data, (int, float)):
                # Convert numeric data to bytes
                data_bytes = struct.pack('<Q', int(data))[:8]  # Max 8 bytes
                msg = CANMessage(
                    timestamp=float(timestamp),
                    can_id=0,
                    data=data_bytes,
                    dlc=len(data_bytes)
                )
                messages.append(msg)
        
        return messages
    
    def _process_dlc_channel(self, timestamps, samples) -> List[CANMessage]:
        """Process Data Length Code channel"""
        # DLC is usually combined with other channels
        return []
    
    def _auto_detect_format(self, timestamps, samples, channel_name: str) -> List[CANMessage]:
        """Auto-detect CAN message format"""
        messages = []
        
        try:
            # Analyze sample data to determine format
            if len(samples) == 0:
                return messages
            
            sample = samples[0]
            
            # Check if samples look like CAN IDs (typically 11-bit or 29-bit)
            if isinstance(sample, (int, float)):
                max_val = max(samples) if samples else 0
                if max_val <= 0x7FF:  # 11-bit CAN ID
                    return self._process_id_channel(timestamps, samples)
                elif max_val <= 0x1FFFFFFF:  # 29-bit CAN ID
                    return self._process_id_channel(timestamps, samples)
            
            # Check if samples look like data bytes
            if isinstance(sample, (bytes, bytearray)):
                return self._process_data_channel(timestamps, samples)
            
            # Try to interpret as structured CAN frame
            if hasattr(sample, '__len__') and len(sample) >= 3:
                # Might be structured as [ID, DLC, Data...]
                for timestamp, frame in zip(timestamps, samples):
                    try:
                        can_id = int(frame[0])
                        dlc = int(frame[1])
                        data = bytes(frame[2:2+dlc]) if len(frame) > 2 else b''
                        
                        msg = CANMessage(
                            timestamp=float(timestamp),
                            can_id=can_id,
                            data=data,
                            dlc=dlc
                        )
                        messages.append(msg)
                    except (IndexError, ValueError, TypeError):
                        continue
        
        except Exception as e:
            self.logger.warning(f"Error in auto-detection for {channel_name}: {e}")
        
        return messages
    
    def _parse_mf4_blocks(self, file_handle) -> List[CANMessage]:
        """Parse MF4 file blocks (simplified implementation)"""
        can_messages = []
        
        try:
            # This is a very basic implementation
            # A full implementation would need to parse:
            # - Header Block (HD)
            # - Data Group Blocks (DG)
            # - Channel Group Blocks (CG)
            # - Channel Blocks (CN)
            # - Data Blocks (DT/DZ/DL/DV)
            
            # For now, try to find patterns that look like CAN data
            file_handle.seek(0)
            data = file_handle.read()
            
            # Look for potential CAN message patterns
            # This is a heuristic approach and may not work for all files
            offset = 0
            while offset < len(data) - 16:
                try:
                    # Try to find 8-byte patterns that could be CAN data
                    chunk = data[offset:offset+16]
                    
                    # Look for patterns: timestamp (8 bytes) + CAN ID (4 bytes) + data (8 bytes)
                    if len(chunk) >= 16:
                        timestamp = struct.unpack('<d', chunk[0:8])[0]
                        can_id = struct.unpack('<I', chunk[8:12])[0]
                        can_data = chunk[12:16]
                        
                        # Basic validation
                        if (0 < timestamp < 1e10 and  # Reasonable timestamp
                            0 < can_id < 0x20000000 and  # Valid CAN ID range
                            len(can_data) <= 8):  # Valid data length
                            
                            msg = CANMessage(
                                timestamp=timestamp,
                                can_id=can_id,
                                data=can_data,
                                dlc=len(can_data)
                            )
                            can_messages.append(msg)
                    
                    offset += 1
                    
                except (struct.error, ValueError):
                    offset += 1
                    continue
        
        except Exception as e:
            self.logger.error(f"Error parsing MF4 blocks: {e}")
        
        return can_messages
    
    def get_file_info(self, mf4_path: Path) -> Dict:
        """Get information about the MF4 file"""
        info = {
            'file_size': 0,
            'channels': [],
            'duration': 0,
            'version': 'Unknown'
        }
        
        try:
            info['file_size'] = mf4_path.stat().st_size
            
            if ASAMMDF_AVAILABLE:
                with MDF(mf4_path) as mdf:
                    info['version'] = mdf.version
                    info['channels'] = list(mdf.channels_db.keys())
                    
                    # Calculate duration from first and last timestamps
                    if mdf.channels_db:
                        first_channel = next(iter(mdf.channels_db.keys()))
                        signal = mdf.get(first_channel)
                        if signal and len(signal.timestamps) > 0:
                            info['duration'] = signal.timestamps[-1] - signal.timestamps[0]
            
        except Exception as e:
            self.logger.warning(f"Error getting file info: {e}")
        
        return info
    
    def list_channels(self, mf4_path: Path) -> List[MF4ChannelInfo]:
        """List all channels in the MF4 file"""
        channels = []
        
        try:
            if ASAMMDF_AVAILABLE:
                with MDF(mf4_path) as mdf:
                    for channel_name in mdf.channels_db:
                        channel_info = mdf.channels_db[channel_name][0]
                        
                        info = MF4ChannelInfo(
                            name=channel_name,
                            unit=getattr(channel_info, 'unit', ''),
                            comment=getattr(channel_info, 'comment', ''),
                            samples=0  # Would need to get signal to count samples
                        )
                        channels.append(info)
            
        except Exception as e:
            self.logger.error(f"Error listing channels: {e}")
        
        return channels
