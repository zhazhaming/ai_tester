"""LLM Client for AI Test Analyzer"""

import logging
from typing import List, Dict, Any
from dataclasses import dataclass

from langchain_openai import ChatOpenAI
from langchain_community.llms import Ollama
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from .config import Config

logger = logging.getLogger(__name__)

@dataclass
class LLMResponse:
    """LLM response wrapper"""
    content: str
    model: str
    tokens_used: Dict[str, int]
    raw_response: Any

class LLMClient:
    """LLM client wrapper for multiple providers"""
    
    def __init__(self):
        self.provider = Config.LLM_PROVIDER
        self.llm = None
        self._initialize_llm()
    
    def _initialize_llm(self):
        """Initialize LLM based on provider"""
        try:
            if self.provider == "ollama":
                logger.info(f"Initializing Ollama: {Config.OLLAMA_MODEL}")
                self.llm = Ollama(
                    model=Config.OLLAMA_MODEL,
                    base_url=Config.OLLAMA_BASE_URL,
                    temperature=0.3,
                    repeat_penalty=1.1
                )
            
            elif self.provider == "openai":
                if not Config.OPENAI_API_KEY:
                    raise ValueError("OPENAI_API_KEY not configured)
                
                logger.info(f"Initializing OpenAI: {Config.OPENAI_MODEL}")
                self.llm = ChatOpenAI(
                    model=Config.OPENAI_MODEL,
                    api_key=Config.OPENAI_API_KEY,
                    temperature=0.3
                )
            
            elif self.provider == "azure":
                if not Config.AZURE_OPENAI_API_KEY:
                    raise ValueError("AZURE_OPENAI_API_KEY not configured")
                
                logger.info(f"Initializing Azure OpenAI")
                self.llm = ChatOpenAI(
                    base_url=Config.AZURE_OPENAI_BASE_URL,
                    api_key=Config.AZURE_OPENAI_API_KEY,
                    api_version=Config.AZURE_OPENAI_API_VERSION,
                    temperature=0.3
                )
            
            else:
                raise ValueError(f"Unsupported provider: {self.provider}")
            
            logger.info(f"LLM initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize LLM: {e}", exc_info=True)
            raise
    
    async def invoke(self, messages: List) -> LLMResponse:
        """Invoke LLM with messages"""
        try:
            logger.debug(f"Invoking LLM with {len(messages)} messages")
            
            # Convert to proper message format
            lc_messages = []
            for msg in messages:
                if hasattr(msg, 'role'):
                    role = msg.role
                    content = msg.content
                    
                    if role == 'system':
                        lc_messages.append(SystemMessage(content=content))
                    elif role == 'user':
                        lc_messages.append(HumanMessage(content=content))
                    elif role == 'assistant':
                        lc_messages.append(AIMessage(content=content))
            
            # Invoke
            response = await self.llm.ainvoke(lc_messages)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # Extract token usage
            tokens_used = {}
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                tokens_used = response.usage_metadata.get('token_usage', {})
            
            logger.debug(f"LLM response received: {len(content)} chars")
            
            return LLMResponse(
                content=content,
                model=getattr(response, 'id', Config.OLLAMA_MODEL),
                tokens_used=tokens_used,
                raw_response=response
            )
            
        except Exception as e:
            logger.error(f"LLM invocation failed: {e}", exc_info=True)
            raise
    
    async def analyze_error(self, error: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze a single error with LLM"""
        
        system_prompt = """你是一个测试日志分析专家，擅长分析软件错误和异常。

分析以下错误信息，提供：
1. 错误的根本原因
2. 修复建议
3. 严重程度 (critical/high/medium/low)
4. 相关代码片段建议

请以JSON格式返回，格式如下：
{
  "root_cause": "错误原因",
  "suggestion": "修复建议",
  "severity": "严重程度",
  "code_suggestion": "代码建议",
  "category": "错误类别"
}"""
        
        user_prompt = f"""错误信息：
类型: {error.get('severity', 'unknown')}
内容: {error.get('line', 'N/A')}
堆栈: {error.get('stack_trace', 'N/A')}

请分析这个错误。"""
        
        try:
            response = await self.invoke([
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ])
            
            # Parse JSON response
            import json
            content = response.content.strip()
            
            # Try to extract JSON if embedded in markdown
            if '```json' in content:
                content = content.split('```json')[1].split('```')[0].strip()
            elif '```' in content:
                content = content.split('```')[1].split('```')[0].strip()
            
            result = json.loads(content)
            
            # Fallback if JSON parsing fails
            if not result:
                result = {
                    'root_cause': 'Analysis failed',
                    'suggestion': '请手动检查日志',
                    'severity': error.get('severity', 'medium'),
                    'code_suggestion': 'N/A',
                    'category': 'unknown'
                }
            
            return result
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM JSON response: {e}")
            return {
                'root_cause': 'JSON解析失败',
                'suggestion': response.content[:500],
                'severity': error.get('severity', 'medium'),
                'code_suggestion': 'N/A',
                'category': 'unknown'
            }
        except Exception as e:
            logger.error(f"Error analysis failed: {e}", exc_info=True)
            raise
    
    async def analyze_batch(self, errors: List[Dict]) -> List[Dict[str, Any]]:
        """Analyze multiple errors in batch for efficiency"""
        
        # Analyze in parallel
        import asyncio
        
        tasks = [self.analyze_error(error) for error in errors]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error analyzing batch item {i}: {result}")
                # Fallback
                final_results.append({
                    'root_cause': 'Analysis failed',
                    'suggestion': str(result)[:200],
                    'severity': errors[i].get('severity', 'medium'),
                    'code_suggestion': 'N/A',
                    'category': 'error'
                })
            else:
                final_results.append(result)
        
        return final_results
