"""
Log parser for Log4j format logs.

Parses log files and extracts structured information for analysis.
"""

import re
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


@dataclass
class LogEntry:
    """A single log entry."""
    timestamp: Optional[datetime] = None
    timestamp_raw: str = ""
    level: str = "INFO"
    logger_name: str = ""
    message: str = ""
    thread: str = ""
    stacktrace: List[str] = field(default_factory=list)
    has_exception: bool = False
    exception_type: Optional[str] = None
    line_number: int = 0
    raw_content: str = ""


@dataclass
class LogAnalysis:
    """Analysis results for a log file or content."""
    entries: List[LogEntry] = field(default_factory=list)
    error_count: int = 0
    warning_count: int = 0
    exception_count: int = 0
    unique_exceptions: Dict[str, int] = field(default_factory=dict)
    time_range: Optional[tuple] = None
    most_active_loggers: Dict[str, int] = field(default_factory=dict)


class Log4jParser:
    """Parser for Log4j format logs."""
    
    # Common Log4j patterns
    PATTERNS = [
        # Standard: 2024-01-01 12:00:00,123 ERROR [thread] logger - message
        re.compile(
            r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:[,\.]\d{3})?)\s+'
            r'(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+'
            r'(?:\[([^\]]+)\]\s+)?'
            r'([\w\.]+)\s+-\s+'
            r'(.*)$'
        ),
        # Alternative: [timestamp] [level] [logger] message
        re.compile(
            r'^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:[,\.]\d{3})?)\]\s+'
            r'\[(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\]\s+'
            r'(?:\[([^\]]+)\]\s+)?'
            r'\[([\w\.]+)\]\s+'
            r'(.*)$'
        ),
        # Simple: timestamp level logger - message (no brackets)
        re.compile(
            r'^(\d{4}-\d{2}-\d{2}[\sT]\d{2}:\d{2}:\d{2}(?:[,\.]\d{3})?)\s+'
            r'(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+'
            r'([\w\.]+)\s+-\s+'
            r'(.*)$'
        ),
        # ISO format: 2024-01-01T12:00:00.123Z LEVEL logger message
        re.compile(
            r'^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+'
            r'(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+'
            r'([\w\.]+)\s+'
            r'(.*)$'
        ),
    ]
    
    # Stacktrace patterns
    STACKTRACE_START = re.compile(r'^([\w\.]+(?:Exception|Error|Throwable)):\s*(.*)$')
    STACKTRACE_AT = re.compile(r'^\s+at\s+([\w\.$]+)\(([\w\.]+):(\d+)\)$')
    CAUSED_BY = re.compile(r'^Caused by:\s*([\w\.]+(?:Exception|Error)):\s*(.*)$')
    
    def __init__(self):
        self.entries: List[LogEntry] = []
    
    def parse(self, content: str) -> LogAnalysis:
        """
        Parse log content.
        
        Args:
            content: Log file content
            
        Returns:
            LogAnalysis with parsed results
        """
        self.entries = []
        lines = content.split('\n')
        current_entry: Optional[LogEntry] = None
        
        for i, line in enumerate(lines, 1):
            if not line.strip():
                continue
            
            # Try to match as a new log entry
            matched = False
            for pattern in self.PATTERNS:
                match = pattern.match(line)
                if match:
                    # Save previous entry
                    if current_entry:
                        self.entries.append(current_entry)
                    
                    groups = match.groups()
                    current_entry = LogEntry(
                        timestamp_raw=groups[0],
                        level=groups[1],
                        thread=groups[2] if len(groups) > 3 else "",
                        logger_name=groups[-2],
                        message=groups[-1],
                        line_number=i,
                        raw_content=line
                    )
                    
                    # Parse timestamp
                    current_entry.timestamp = self._parse_timestamp(groups[0])
                    
                    # Check for exception in message
                    if 'Exception' in current_entry.message or 'Error' in current_entry.message:
                        current_entry.has_exception = True
                        exc_match = self.STACKTRACE_START.search(current_entry.message)
                        if exc_match:
                            current_entry.exception_type = exc_match.group(1)
                    
                    matched = True
                    break
            
            if not matched and current_entry:
                # This is a continuation line (likely stacktrace)
                line_stripped = line.strip()
                
                # Check for stacktrace
                if self.STACKTRACE_AT.match(line) or self.CAUSED_BY.match(line):
                    current_entry.stacktrace.append(line_stripped)
                    current_entry.has_exception = True
                    
                    # Extract exception type from Caused by
                    caused_match = self.CAUSED_BY.match(line)
                    if caused_match:
                        current_entry.exception_type = caused_match.group(1)
                
                # Check for exception start
                elif self.STACKTRACE_START.match(line_stripped):
                    exc_match = self.STACKTRACE_START.match(line_stripped)
                    current_entry.has_exception = True
                    current_entry.exception_type = exc_match.group(1)
                    current_entry.stacktrace.append(line_stripped)
                
                # Otherwise append to message
                elif line_stripped.startswith('at '):
                    current_entry.stacktrace.append(line_stripped)
                    current_entry.has_exception = True
                else:
                    current_entry.message += ' ' + line_stripped
        
        # Save last entry
        if current_entry:
            self.entries.append(current_entry)
        
        return self._analyze()
    
    def _parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """Parse timestamp string to datetime."""
        formats = [
            '%Y-%m-%d %H:%M:%S,%f',
            '%Y-%m-%d %H:%M:%S.%f',
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S.%f',
            '%Y-%m-%dT%H:%M:%S.%fZ',
            '%Y-%m-%dT%H:%M:%S',
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue
        
        return None
    
    def _analyze(self) -> LogAnalysis:
        """Analyze parsed entries."""
        analysis = LogAnalysis(entries=self.entries)
        
        logger_counts: Dict[str, int] = {}
        exception_counts: Dict[str, int] = {}
        timestamps = []
        
        for entry in self.entries:
            # Count levels
            if entry.level == 'ERROR':
                analysis.error_count += 1
            elif entry.level == 'WARN':
                analysis.warning_count += 1
            
            # Count exceptions
            if entry.has_exception:
                analysis.exception_count += 1
                if entry.exception_type:
                    exception_counts[entry.exception_type] = exception_counts.get(entry.exception_type, 0) + 1
            
            # Count loggers
            if entry.logger_name:
                logger_counts[entry.logger_name] = logger_counts.get(entry.logger_name, 0) + 1
            
            # Collect timestamps
            if entry.timestamp:
                timestamps.append(entry.timestamp)
        
        # Set results
        analysis.unique_exceptions = exception_counts
        analysis.most_active_loggers = dict(
            sorted(logger_counts.items(), key=lambda x: -x[1])[:10]
        )
        
        if timestamps:
            analysis.time_range = (min(timestamps), max(timestamps))
        
        return analysis
    
    def get_errors(self) -> List[LogEntry]:
        """Get all ERROR level entries."""
        return [e for e in self.entries if e.level == 'ERROR']
    
    def get_exceptions(self) -> List[LogEntry]:
        """Get all entries with exceptions."""
        return [e for e in self.entries if e.has_exception]
    
    def get_entries_by_logger(self, logger_name: str) -> List[LogEntry]:
        """Get entries from a specific logger."""
        return [e for e in self.entries if logger_name in e.logger_name]
    
    def search(self, pattern: str, case_insensitive: bool = True) -> List[LogEntry]:
        """Search entries by pattern."""
        flags = re.IGNORECASE if case_insensitive else 0
        regex = re.compile(pattern, flags)
        
        results = []
        for entry in self.entries:
            if regex.search(entry.message) or regex.search(entry.raw_content):
                results.append(entry)
        
        return results


def extract_error_context(log_content: str, max_errors: int = 10) -> List[Dict[str, Any]]:
    """
    Extract error context from log content.
    
    Args:
        log_content: Raw log content
        max_errors: Maximum number of errors to extract
        
    Returns:
        List of error contexts with class/method information
    """
    parser = Log4jParser()
    analysis = parser.parse(log_content)
    
    errors = []
    for entry in analysis.entries:
        if not entry.has_exception:
            continue
        
        error_context = {
            'timestamp': entry.timestamp_raw,
            'level': entry.level,
            'exception_type': entry.exception_type,
            'message': entry.message[:500],
            'logger': entry.logger_name,
            'stacktrace': entry.stacktrace[:20],  # Limit stacktrace
            'classes_involved': [],
            'methods_involved': []
        }
        
        # Extract class/method from stacktrace
        for line in entry.stacktrace:
            at_match = Log4jParser.STACKTRACE_AT.match(line)
            if at_match:
                full_class = at_match.group(1)
                # Extract class name (last part before method)
                parts = full_class.rsplit('.', 1)
                if len(parts) == 2:
                    error_context['classes_involved'].append(parts[0].split('.')[-1])
                    error_context['methods_involved'].append(parts[1])
        
        # Deduplicate
        error_context['classes_involved'] = list(set(error_context['classes_involved']))[:5]
        error_context['methods_involved'] = list(set(error_context['methods_involved']))[:5]
        
        errors.append(error_context)
        
        if len(errors) >= max_errors:
            break
    
    return errors
