"""RAG Engine for Bug Knowledge Base with ChromaDB"""

import os
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import OllamaEmbeddings, OpenAIEmbeddings
from langchain_core.documents import Document
from langchain_community.embeddings.openai import OpenAIEmbeddings

from .config import Config

logger = logging.getLogger(__name__)

@dataclass
class BugInfo:
    """Bug information for RAG"""
    bug_id: str
    title: str
    error_type: str
    error_message: str
    stack_trace: str
    root_cause: str
    solution: str
    tags: List[str]

@dataclass
class SearchResult:
    """RAG search result"""
    bug_info: BugInfo
    semantic_score: float
    stack_score: float
    combined_score: float

class EnhancedRAGEngine:
    """RAG engine for bug knowledge with ChromaDB"""
    
    def __init__(
        self,
        persist_directory: str = None,
        semantic_weight: float = None,
        stack_weight: float = None
    ):
        self.persist_directory = persist_directory or Config.VECTOR_STORE_PATH
        self.semantic_weight = semantic_weight or Config.SEMANTIC_WEIGHT
        self.stack_weight = stack_weight or Config.STACK_WEIGHT
        self.vector_store = None
        self.embeddings = None
        self.bug_cache: Dict[str, BugInfo] = {}
        self._initialized = False
        
        # Create persist directory if needed
        os.makedirs(self.persist_directory, exist_ok=True)
        
        logger.info(f"RAG Engine initialized with persist dir: {self.persist_directory}")
    
    async def initialize(self):
        """Initialize vector store and embeddings"""
        if self._initialized:
            logger.debug("RAG Engine already initialized")
            return
        
        try:
            # Initialize embeddings based on LLM provider
            if Config.LLM_PROVIDER == "ollama":
                logger.info(f"Initializing Ollama embeddings: {Config.OLLAMA_MODEL}")
                self.embeddings = OllamaEmbeddings(
                    model=Config.OLLAMA_MODEL,
                    base_url=Config.OLLAMA_BASE_URL
                )
            
            elif Config.LLM_PROVIDER in ["openai", "azure"]:
                if not Config.OPENAI_API_KEY:
                    raise ValueError("OPENAI_API_KEY required for embeddings")
                
                logger.info("Initializing OpenAI embeddings")
                self.embeddings = OpenAIEmbeddings(
                    openai_api_key=Config.OPENAI_API_KEY
                )
            
            else:
                raise ValueError(f"Unsupported provider for embeddings: {Config.LLM_PROVIDER}")
            
            # Initialize ChromaDB vector store
            self.vector_store = Chroma(
                persist_directory=self.persist_directory,
                embedding_function=self.embeddings,
                collection_name="bug_knowledge"
            )
            
            self._initialized = True
            logger.info("RAG Engine initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize RAG engine: {e}", exc_info=True)
            raise
    
    async def add_bug_knowledge(self, bug: BugInfo):
        """Add bug to knowledge base"""
        try:
            await self.initialize()
            
            # Add to cache
            self.bug_cache[bug.bug_id] = bug
            
            # Create document
            doc_text = f"""Bug ID: {bug.bug_id}
Title {bug.title}
Error Type: {bug.error_type}
Error Message: {bug.error_message}
Stack Trace:
{bug.stack_trace}
Root Cause: {bug.root_cause}
Solution: {bug.solution}
Tags: {', '.join(bug.tags)}
"""
            
            document = Document(
                page_content=doc_text,
                metadata={
                    'bug_id': bug.bug_id,
                    'error_type': bug.error_type,
                    'title': bug.title,
                    'tags': ','.join(bug.tags)
                }
            )
            
            # Add to vector store
            self.vector_store.add_documents([document], ids=[bug.bug_id])
            
            logger.info(f"Bug {bug.bug_id} added to knowledge base")
            
        except Exception as e:
            logger.error(f"Failed to add bug {bug.bug_id}: {e}", exc_info=True)
            raise
    
    async def search_similar_bugs(
        self,
        error_message: str,
        stack_trace: str,
        k: int = 5,
        semantic_threshold: float = 0.7,
        stack_threshold: float = 0.6
    ) -> List[SearchResult]:
        """Search for similar bugs using vector similarity"""
        try:
            await self.initialize()
            
            # Combine error message and stack trace for search
            search_text = f"Error: {error_message}\nStack Trace:\n{stack_trace}"
            
            # Search by semantic similarity
            similar_docs = self.vector_store.similarity_search_with_score(
                search_text,
                k=k
            )
            
            results = []
            for doc, score in similar_docs:
                # Extract bug_id from metadata
                bug_id = doc.metadata.get('bug_id')
                
                if not bug_id or bug_id not in self.bug_cache:
                    continue
                
                # Calculate combined score
                semantic_score = score  # 0-1, higher is better
                
                # Stack similarity (simplified - could use diff library)
                stack_score = self._calculate_stack_similarity(stack_trace, doc.page_content)
                
                combined_score = (
                    (self.semantic_weight * semantic_score) +
                    (self.stack_weight * stack_score)
                )
                
                # Apply threshold
                if combined_score < max(semantic_threshold, stack_threshold):
                    continue
                
                results.append(SearchResult(
                    bug_info=self.bug_cache[bug_id],
                    semantic_score=semantic_score,
                    stack_score=stack_score,
                    combined_score=combined_score
                ))
            
            # Sort by combined score
            results.sort(key=lambda x: x.combined_score, reverse=True)
            
            logger.debug(f"Found {len(results)} similar bugs for query")
            return results[:k]
            
        except Exception as e:
            logger.error(f"Failed to search similar bugs: {e}", exc_info=True)
            return []
    
    def _calculate_stack_similarity(self, stack1: str, stack2: str) -> float:
        """Calculate simple stack trace similarity"""
        if not stack1 or not stack2:
            return 0.0
        
        # Extract function names from stack
        functions1 = set(self._extract_function_names(stack1))
        functions2 = set(self._extract_function_names(stack2))
        
        if not functions1 or not functions2:
            return 0.0
        
        # Calculate Jaccard similarity
        intersection = len(functions1 & functions2)
        union = len(functions1 | functions2)
        
        return intersection / union if union > 0 else 0.0
    
    def _extract_function_names(self, stack: str) -> List[str]:
        """Extract function names from stack trace"""
        import re
        
        # Common patterns for function names
        patterns = [
            r'at\s+([a-zA-Z0-9_.]+)\s*\(',
            r'([a-zA-Z0-9_.]+)\.java:',
            r'([a-zA-Z0-9_.]+)\.py:',
            r'([a-zA-Z0-9_.]+)\.js:'
        ]
        
        functions = []
        for pattern in patterns:
            matches = re.findall(pattern, stack)
            functions.extend(matches)
        
        return functions
    
    async def add_bug_if_not_exists(
        self,
        error_message: str,
        stack_trace: str,
        solution: str,
        root_cause: str,
        title: Optional[str] = None,
        error_type: Optional[str] = None
    ) -> tuple[bool, str, Optional[SearchResult]]:
        """Add bug if not similar in knowledge base"""
        try:
            # Check for similar bugs
            similar_results = await self.search_similar_bugs(
                error_message=error_message,
                stack_trace=stack_trace,
                k=1,
                semantic_threshold=0.85,  # Higher threshold for deduplication
                stack_threshold=0.8
            )
            
            if similar_results and similar_results[0].combined_score > 0.85:
                # Similar bug exists
                similar = similar_results[0]
                logger.info(
                    f"Similar bug exists: {similar.bug_info.bug_id} "
                    f"(score: {similar.combined_score:.2f})"
                )
                return False, similar.bug_info.bug_id, similar
            
            # Add new bug
            bug_id = f"BUG-{len(self.bug_cache) + 1:04d}"
            
            bug = BugInfo(
                bug_id=bug_id,
                title=title or error_message[:50],
                error_type=error_type or "unknown",
                error_message=error_message,
                stack_trace=stack_trace,
                root_cause=root_cause,
                solution=solution,
                tags=["auto-added"]
            )
            
            await self.add_bug_knowledge(bug)
            
            logger.info(f"New bug added: {bug_id}")
            return True, bug_id, None
            
        except Exception as e:
            logger.error(f"Failed to add bug if not exists: {e}", exc_info=True)
            raise
    
    def get_stats(self) -> Dict[str, Any]:
        """Get knowledge base statistics"""
        return {
            'total_bugs': len(self.bug_cache),
            'persist_directory': self.persist_directory,
            'initialized': self._initialized,
            'semantic_weight': self.semantic_weight,
            'stack_weight': self.stack_weight
        }
