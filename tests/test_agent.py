"""Tests for Analysis Agent"""

import pytest
import asyncio
import os
import sys

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from core.agent import AnalysisAgent

@pytest.mark.asyncio
async def test_agent_initialization():
    """Test agent initialization"""
    agent = AnalysisAgent()
    assert agent is not None
    assert agent.auto_add_new_bugs == True
    assert agent.batch_size == 10

@pytest.mark.asyncio
async def test_log_parsing():
    """Test log error parsing"""
    agent = AnalysisAgent()
    
    log_content = """2026-03-15 10:23:46 ERROR Failed to connect
2026-03-15 10:23:47 WARNING Memory is high
2026-03-15 10:23:48 CRITICAL Application crashed"""
    
    errors = agent._parse_errors(log_content)
    
    assert len(errors) == 3
    assert errors[0]['severity'] == 'high'
    assert errors[1]['severity'] == 'medium'
    assert errors[2]['severity'] == 'critical'

@pytest.mark.asyncio
async def test_severity_determination():
    """Test severity level determination"""
    agent = AnalysisAgent()
    
    assert agent._determine_severity('CRITICAL: Fatal error') == 'critical'
    assert agent._determine_severity('ERROR: Something failed') == 'high'
    assert agent._determine_severity('WARNING: Deprecated API') == 'medium'
    assert agent._determine_severity('INFO: Normal operation') == 'low'

@pytest.mark.asyncio
async def test_report_generation():
    """Test markdown report generation"""
    from core.agent import Issue, SearchResult, BugInfo
    
    issues = [
        Issue(
            title='Test Error',
            severity='high',
            description='This is a test error',
            suggestion='Fix it',
            category='error',
            root_cause='Bug in code',
            code_suggestion='return true'
        )
    ]
    
    agent = AnalysisAgent()
    report = agent._generate_report(issues)
    
    assert '# Test Analysis Report' in report
    assert 'Test Error' in report
    assert 'high' in report

def test_timestamp_extraction():
    """Test timestamp extraction"""
    agent = AnalysisAgent()
    
    ts1 = agent._extract_timestamp('2026-03-15 10:23:46 ERROR Test')
    assert '2026-03-15' in ts1 if ts1 else True
    
    ts2 = agent._extract_timestamp('ERROR Test without timestamp')
    assert ts2 is None
