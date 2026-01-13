"""
Log analysis API routes.
"""

import logging
import re
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.core.rag_pipeline import RAGPipeline
from app.core.embeddings import EmbeddingsGenerator
from app.core.vector_store import VectorStore
from app.core.llm_client import LLMClient
from app.models.schemas import (
    LogAnalysisRequest,
    RemoteLogRequest,
    LogAnalysisResponse
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/logs", tags=["Log Analysis"])


@router.post("/analyze", response_model=LogAnalysisResponse)
async def analyze_error_log(request: LogAnalysisRequest):
    """
    Analyze an error log and find related code.
    
    Parses the error log, finds relevant code, and provides analysis.
    """
    try:
        # Initialize components
        vector_store = VectorStore()
        embeddings = EmbeddingsGenerator()
        llm = LLMClient()
        
        pipeline = RAGPipeline(
            vector_store=vector_store,
            embeddings_generator=embeddings,
            llm_client=llm
        )
        
        result = pipeline.analyze_error(
            error_log=request.error_log
        )
        
        # Extract suggested fixes from analysis
        suggested_fixes = _extract_suggestions(result['analysis'])
        
        return LogAnalysisResponse(
            analysis=result['analysis'],
            error_info=result.get('error_info', {}),
            related_code=result.get('related_code', []),
            affected_tables=result.get('affected_tables', []),
            root_cause=result.get('error_info', {}).get('message', ''),
            suggested_fixes=suggested_fixes
        )
    
    except Exception as e:
        logger.exception("Error analyzing log")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze-remote", response_model=LogAnalysisResponse)
async def analyze_remote_log(request: RemoteLogRequest):
    """
    Connect to remote server and analyze log file.
    
    Uses SSH to connect, fetch log content around timestamp/error, then analyzes.
    """
    try:
        import paramiko
        
        # Connect to remote server
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        logger.info(f"Connecting to {request.host}:{request.port}...")
        
        ssh.connect(
            hostname=request.host,
            port=request.port,
            username=request.username,
            password=request.password,
            timeout=30
        )
        
        # Build grep command
        if request.timestamp:
            # Search for lines around the timestamp
            grep_cmd = f"grep -A {request.context_lines} -B 10 '{request.timestamp}' {request.log_file_path}"
        elif request.error_pattern:
            # Search for error pattern
            grep_cmd = f"grep -A {request.context_lines} -B 10 '{request.error_pattern}' {request.log_file_path}"
        else:
            # Get last N lines
            grep_cmd = f"tail -n {request.context_lines} {request.log_file_path}"
        
        logger.info(f"Executing: {grep_cmd}")
        
        stdin, stdout, stderr = ssh.exec_command(grep_cmd)
        log_content = stdout.read().decode('utf-8', errors='replace')
        error_output = stderr.read().decode('utf-8', errors='replace')
        
        ssh.close()
        
        if error_output and not log_content:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to read log file: {error_output}"
            )
        
        if not log_content:
            raise HTTPException(
                status_code=404,
                detail="No matching log content found"
            )
        
        # Now analyze the log content
        vector_store = VectorStore()
        embeddings = EmbeddingsGenerator()
        llm = LLMClient()
        
        pipeline = RAGPipeline(
            vector_store=vector_store,
            embeddings_generator=embeddings,
            llm_client=llm
        )
        
        result = pipeline.analyze_error(error_log=log_content)
        suggested_fixes = _extract_suggestions(result['analysis'])
        
        return LogAnalysisResponse(
            analysis=result['analysis'],
            error_info=result.get('error_info', {}),
            related_code=result.get('related_code', []),
            affected_tables=result.get('affected_tables', []),
            root_cause=result.get('error_info', {}).get('message', ''),
            suggested_fixes=suggested_fixes
        )
    
    except paramiko.AuthenticationException:
        raise HTTPException(status_code=401, detail="SSH authentication failed")
    except paramiko.SSHException as e:
        raise HTTPException(status_code=500, detail=f"SSH connection error: {str(e)}")
    except Exception as e:
        logger.exception("Error analyzing remote log")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/parse")
async def parse_log_content(request: LogAnalysisRequest):
    """
    Parse log content without LLM analysis.
    
    Returns structured information extracted from the log.
    """
    log_entries = _parse_log4j_log(request.error_log)
    
    return {
        "entries": log_entries,
        "total_entries": len(log_entries),
        "error_count": sum(1 for e in log_entries if e.get('level') == 'ERROR'),
        "exception_count": sum(1 for e in log_entries if e.get('has_exception'))
    }


def _parse_log4j_log(log_content: str) -> list:
    """Parse Log4j format log content."""
    entries = []
    
    # Common Log4j patterns
    patterns = [
        # Pattern: 2024-01-01 12:00:00 ERROR com.example.Class - Message
        r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:,\d{3})?)\s+(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+([\w.]+)\s+-\s+(.+)',
        # Pattern: [timestamp] [level] [logger] message
        r'\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\]\s+\[(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\]\s+\[([\w.]+)\]\s+(.+)',
    ]
    
    lines = log_content.split('\n')
    current_entry = None
    
    for line in lines:
        matched = False
        
        for pattern in patterns:
            match = re.match(pattern, line)
            if match:
                if current_entry:
                    entries.append(current_entry)
                
                current_entry = {
                    'timestamp': match.group(1),
                    'level': match.group(2),
                    'logger': match.group(3),
                    'message': match.group(4),
                    'stacktrace': [],
                    'has_exception': 'Exception' in match.group(4) or 'Error' in match.group(4)
                }
                matched = True
                break
        
        if not matched and current_entry:
            # This is likely a stacktrace line
            if line.strip().startswith('at ') or line.strip().startswith('Caused by:'):
                current_entry['stacktrace'].append(line.strip())
                current_entry['has_exception'] = True
            elif line.strip():
                current_entry['message'] += ' ' + line.strip()
    
    if current_entry:
        entries.append(current_entry)
    
    return entries


def _extract_suggestions(analysis: str) -> list:
    """Extract suggested fixes from analysis text."""
    suggestions = []
    
    # Look for numbered suggestions or bullet points
    lines = analysis.split('\n')
    in_suggestions = False
    
    for line in lines:
        line = line.strip()
        
        # Check if we're in a suggestions section
        if 'fix' in line.lower() or 'suggest' in line.lower() or 'solution' in line.lower():
            in_suggestions = True
            continue
        
        if in_suggestions:
            # Look for numbered items or bullets
            if re.match(r'^[\d]+[.)]\s+', line) or line.startswith('- ') or line.startswith('* '):
                suggestion = re.sub(r'^[\d]+[.)]\s+|^[-*]\s+', '', line)
                if suggestion:
                    suggestions.append(suggestion)
    
    return suggestions[:5]  # Limit to 5 suggestions
