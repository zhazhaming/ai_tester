"""Tests for RAG Engine"""

import pytest
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from core.rag_engine import EnhancedRAGEngine, BugInfo

@pytest.mark.asyncio
async def test_rag_initialization():
    """Test RAG engine initialization"""
    rag = EnhancedRAGEngine(persist_directory="/tmp/test_rag")
    assert rag is not None
    assert rag.persist_directory == "/tmp/test_rag"

@pytest.mark.asyncio
async def test_stack_similarity():
    """Test stack trace similarity calculation"""
    rag = EnhancedRAGEngine()
    
    stack1 = """at com.example.UserService.login(UserService.java:45)
at com.example.AuthController.login(AuthController.java:23)"""
    
    stack2 = """at com.example.UserService.login(UserService.java:45)
at com.example.AuthController.login(AuthController.java:23)"""
    
    similarity = rag._calculate_stack_similarity(stack1, stack2)
    
    assert similarity > 0.8  # High similarity for identical stacks

@pytest.mark.asyncio
async def test_function_name_extraction():
    """Test function name extraction from stack traces"""
    rag = EnhancedRAGEngine()
    
    java_stack = """at com.example.UserService.login(UserService.java:45)
at com.example.AuthController.login(AuthController.java:23)"""
    
    functions = rag._extract_function_names(java_stack)
    
    assert len(functions) >= 2
    assert 'UserService.login' in functions
    assert 'AuthController.login' in functions

@pytest.mark.asyncio
async def test_get_stats():
    """Test statistics retrieval"""
    rag = EnhancedRAGEngine()
    stats = rag.get_stats()
    
    assert 'total_bugs' in stats
    assert 'persist_directory' in stats
    assert 'semantic_weight' in stats
