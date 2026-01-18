"""Application settings and configuration management."""

import os
from pathlib import Path
from typing import Dict, Any
import yaml
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Ollama Configuration
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    
    # ClickHouse Configuration
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_database: str = "scrum_helper"
    clickhouse_user: str = "default"
    clickhouse_password: str = ""
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    log_level: str = "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


class SystemContext:
    """Manages system context configuration loaded from YAML."""
    
    def __init__(self, config_path: str = None):
        """Initialize system context from YAML file."""
        if config_path is None:
            config_path = Path(__file__).parent / "system_context.yaml"
        
        with open(config_path, 'r') as f:
            self._config = yaml.safe_load(f)
    
    def get_context(self) -> Dict[str, Any]:
        """Get the full system context dictionary."""
        return self._config.get('system_context', {})
    
    def get_context_text(self) -> str:
        """Get system context as formatted text for LLM prompts."""
        ctx = self.get_context()
        
        text = f"""System Context (Internal Use Only):
Industry: {ctx.get('industry', 'N/A')}
Domain: {ctx.get('domain', 'N/A')}

Tech Stack:
{chr(10).join(f'- {item}' for item in ctx.get('tech_stack', []))}

Architecture:
Type: {ctx.get('architecture', {}).get('type', 'N/A')}
Patterns: {', '.join(ctx.get('architecture', {}).get('patterns', []))}

Constraints:
{chr(10).join(f'- {item}' for item in ctx.get('constraints', []))}

Quality Standards:
{chr(10).join(f'- {item}' for item in ctx.get('quality_standards', []))}
"""
        return text
    
    def get_industry(self) -> str:
        """Get industry context."""
        return self.get_context().get('industry', '')
    
    def get_tech_stack(self) -> list:
        """Get tech stack list."""
        return self.get_context().get('tech_stack', [])


# Global instances
settings = Settings()
system_context = SystemContext()
