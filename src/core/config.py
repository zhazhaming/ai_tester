#!/usr/bin/env python3
"""
Environment variable configuration for AI Test Analyzer
"""
import os
from typing import Optional

class Config:
    """Application configuration loader"""
    
    # LLM Provider
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama").lower()
    
    # Ollama configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
    
    # OpenAI configuration
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")
    
    # Azure OpenAI configuration
    AZURE_OPENAI_API_KEY: Optional[str] = os.getenv("AZURE_OPENAI_API_KEY")
    AZURE_OPENAI_BASE_URL: Optional[str] = os.getenv("AZURE_OPENAI_BASE_URL")
    AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "v1")
    
    # Vector store configuration
    VECTOR_STORE_PATH: str = os.getenv("VECTOR_STORE_PATH", "./data/vector_store")
    SEMANTIC_WEIGHT: float = float(os.getenv("SEMANTIC_WEIGHT", "0.5"))
    STACK_WEIGHT: float = float(os.getenv("STACK_WEIGHT", "0.5"))
    
    # API configuration
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def validate(cls) -> None:
        """Validate configuration"""
        valid_providers = ["ollama", "openai", "azure"]
        if cls.LLM_PROVIDER not in valid_providers:
            raise ValueError(
                f"Invalid LLM_PROVIDER: {cls.LLM_PROVIDER}. "
                f"Valid providers: {valid_providers}"
            )
        
        if cls.LLM_PROVIDER == "openai" and not cls.OPENAI_API_KEY:
            raise ValueError(
                "OPENAI_API_KEY is required when LLM_PROVIDER=openai"
            )
        
        if cls.LLM_PROVIDER == "azure" and not cls.AZURE_OPENAI_API_KEY:
            raise ValueError(
                "AZURE_OPENAI_API_KEY is required when LLM_PROVIDER=azure"
            )
        
        # Validate weights
        total_weight = cls.SEMANTIC_WEIGHT + cls.STACK_WEIGHT
        if abs(total_weight - 1.0) > 0.01:
            raise ValueError(
                f"Semantic and stack weights must sum to 1.0, got {total_weight}"
            )

# Auto-validate on import
try:
    Config.validate()
except ValueError as e:
    print(f"Configuration Error: {e}")
    print("Please check your .env file or environment variables.")
