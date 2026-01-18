"""ClickHouse service for vector storage and RAG retrieval."""

import uuid
from typing import List, Dict, Any, Optional
import clickhouse_connect
from sentence_transformers import SentenceTransformer
import numpy as np
from loguru import logger
from config.settings import settings, system_context
from datetime import datetime


class ClickHouseService:
    """Service for ClickHouse operations including vector storage and retrieval."""
    
    def __init__(self):
        """Initialize ClickHouse connection and embedding model."""
        self.client = None
        self.embedding_model = None
        self._initialize()
    
    def _initialize(self):
        """Initialize ClickHouse client and embedding model."""
        try:
            # Initialize embedding model first (this should always work)
            self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
            
            # Initialize ClickHouse client (connect without database first)
            self.client = clickhouse_connect.get_client(
                host=settings.clickhouse_host,
                port=settings.clickhouse_port,
                username=settings.clickhouse_user,
                password=settings.clickhouse_password
            )
            
            # Create tables if they don't exist
            self._create_tables()
            
            # Reconnect with database specified
            self.client = clickhouse_connect.get_client(
                host=settings.clickhouse_host,
                port=settings.clickhouse_port,
                username=settings.clickhouse_user,
                password=settings.clickhouse_password,
                database=settings.clickhouse_database
            )
            
            logger.info("ClickHouse service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize ClickHouse service: {e}")
            # Don't raise - allow service to work without ClickHouse in development
            logger.warning("Continuing without ClickHouse - RAG features will be limited")
            self.client = None
            # Still try to initialize embedding model if it failed
            if not hasattr(self, 'embedding_model') or self.embedding_model is None:
                try:
                    self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
                except Exception as emb_error:
                    logger.error(f"Failed to initialize embedding model: {emb_error}")
                    self.embedding_model = None
            self.client = None
            # Still try to initialize embedding model if it failed
            if not hasattr(self, 'embedding_model') or self.embedding_model is None:
                try:
                    self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
                except Exception as emb_error:
                    logger.error(f"Failed to initialize embedding model: {emb_error}")
                    self.embedding_model = None
    
    def _create_tables(self):
        """Create necessary tables in ClickHouse."""
        # Create database if it doesn't exist
        try:
            self.client.command(f"CREATE DATABASE IF NOT EXISTS {settings.clickhouse_database}")
        except Exception:
            pass  # Database might already exist
        
        # Table for user stories
        self.client.command("""
            CREATE TABLE IF NOT EXISTS user_stories (
                id String,
                session_id String,
                title String,
                description String,
                size String,
                embedding Array(Float32),
                created_at DateTime
            ) ENGINE = MergeTree()
            ORDER BY (session_id, created_at)
        """)
        
        # Table for tasks
        self.client.command("""
            CREATE TABLE IF NOT EXISTS tasks (
                id String,
                session_id String,
                story_id String,
                title String,
                description String,
                acceptance_criteria String,
                embedding Array(Float32),
                created_at DateTime
            ) ENGINE = MergeTree()
            ORDER BY (session_id, story_id, created_at)
        """)
        
        logger.info("ClickHouse tables created/verified")
    
    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text."""
        if not self.embedding_model:
            raise RuntimeError("Embedding model not initialized")
        embedding = self.embedding_model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    
    def store_user_story(self, session_id: str, story_id: str, title: str, 
                        description: str, size: str) -> bool:
        """Store user story with embedding."""
        if not self.client:
            logger.warning("ClickHouse client not available, skipping storage")
            return False
        try:
            # Generate embedding from title + description
            text = f"{title} {description}"
            embedding = self._generate_embedding(text)
            
            self.client.insert(
                "user_stories",
                [[story_id, session_id, title, description, size, embedding, datetime.now()]],
                column_names=["id", "session_id", "title", "description", "size", "embedding", "created_at"]
            )
            
            logger.info(f"Stored user story: {story_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to store user story: {e}")
            return False
    
    def store_tasks(self, session_id: str, story_id: str, tasks: List[Dict[str, Any]]) -> bool:
        """Store tasks with embeddings."""
        if not self.client:
            logger.warning("ClickHouse client not available, skipping storage")
            return False
        try:
            rows = []
            for task in tasks:
                text = f"{task['title']} {task['description']}"
                embedding = self._generate_embedding(text)
                
                # Convert acceptance criteria list to string
                criteria_str = " | ".join(task.get('acceptance_criteria', []))
                
                rows.append([
                    task['id'],
                    session_id,
                    story_id,
                    task['title'],
                    task['description'],
                    criteria_str,
                    embedding,
                    datetime.now()
                ])
            
            self.client.insert(
                "tasks",
                rows,
                column_names=["id", "session_id", "story_id", "title", "description", 
                             "acceptance_criteria", "embedding", "created_at"]
            )
            
            logger.info(f"Stored {len(tasks)} tasks for story: {story_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to store tasks: {e}")
            return False
    
    def find_similar_stories(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find similar user stories using vector similarity search."""
        if not self.client:
            logger.warning("ClickHouse client not available, returning empty results")
            return []
        try:
            query_embedding = self._generate_embedding(query)
            query_embedding_np = np.array(query_embedding)
            
            # Get all stories and calculate cosine similarity
            results = self.client.query("""
                SELECT 
                    id,
                    session_id,
                    title,
                    description,
                    size,
                    embedding
                FROM user_stories
            """)
            
            similar_stories = []
            for row in results.result_rows:
                story_embedding = np.array(row[5])
                
                # Calculate cosine similarity
                dot_product = np.dot(query_embedding_np, story_embedding)
                norm_query = np.linalg.norm(query_embedding_np)
                norm_story = np.linalg.norm(story_embedding)
                similarity = dot_product / (norm_query * norm_story) if (norm_query * norm_story) > 0 else 0
                
                similar_stories.append({
                    'id': row[0],
                    'session_id': row[1],
                    'title': row[2],
                    'description': row[3],
                    'size': row[4],
                    'similarity': float(similarity)
                })
            
            # Sort by similarity and return top results
            similar_stories.sort(key=lambda x: x['similarity'], reverse=True)
            similar_stories = similar_stories[:limit]
            
            logger.info(f"Found {len(similar_stories)} similar stories")
            return similar_stories
        except Exception as e:
            logger.error(f"Failed to find similar stories: {e}")
            return []
    
    def find_similar_tasks(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Find similar tasks using vector similarity search."""
        if not self.client:
            logger.warning("ClickHouse client not available, returning empty results")
            return []
        try:
            query_embedding = self._generate_embedding(query)
            query_embedding_np = np.array(query_embedding)
            
            # Get all tasks and calculate cosine similarity
            results = self.client.query("""
                SELECT 
                    id,
                    session_id,
                    story_id,
                    title,
                    description,
                    acceptance_criteria,
                    embedding
                FROM tasks
            """)
            
            similar_tasks = []
            for row in results.result_rows:
                task_embedding = np.array(row[6])
                
                # Calculate cosine similarity
                dot_product = np.dot(query_embedding_np, task_embedding)
                norm_query = np.linalg.norm(query_embedding_np)
                norm_task = np.linalg.norm(task_embedding)
                similarity = dot_product / (norm_query * norm_task) if (norm_query * norm_task) > 0 else 0
                
                similar_tasks.append({
                    'id': row[0],
                    'session_id': row[1],
                    'story_id': row[2],
                    'title': row[3],
                    'description': row[4],
                    'acceptance_criteria': row[5].split(' | ') if row[5] else [],
                    'similarity': float(similarity)
                })
            
            # Sort by similarity and return top results
            similar_tasks.sort(key=lambda x: x['similarity'], reverse=True)
            similar_tasks = similar_tasks[:limit]
            
            logger.info(f"Found {len(similar_tasks)} similar tasks")
            return similar_tasks
        except Exception as e:
            logger.error(f"Failed to find similar tasks: {e}")
            return []
    
    def get_story_tasks(self, story_id: str) -> List[Dict[str, Any]]:
        """Get all tasks for a specific story."""
        if not self.client:
            logger.warning("ClickHouse client not available, returning empty results")
            return []
        try:
            results = self.client.query(f"""
                SELECT 
                    id,
                    title,
                    description,
                    acceptance_criteria
                FROM tasks
                WHERE story_id = '{story_id}'
                ORDER BY created_at ASC
            """)
            
            tasks = []
            for row in results.result_rows:
                tasks.append({
                    'id': row[0],
                    'title': row[1],
                    'description': row[2],
                    'acceptance_criteria': row[3].split(' | ') if row[3] else []
                })
            
            return tasks
        except Exception as e:
            logger.error(f"Failed to get story tasks: {e}")
            return []


# Global ClickHouse service instance
# Initialize lazily to handle cases where ClickHouse is not available
_clickhouse_service = None

def get_clickhouse_service():
    """Get or create ClickHouse service instance."""
    global _clickhouse_service
    if _clickhouse_service is None:
        try:
            _clickhouse_service = ClickHouseService()
        except Exception as e:
            logger.warning(f"ClickHouse service initialization failed: {e}")
            # Create a dummy service that returns empty results
            class DummyClickHouseService:
                def store_user_story(self, *args, **kwargs): return False
                def store_tasks(self, *args, **kwargs): return False
                def find_similar_stories(self, *args, **kwargs): return []
                def find_similar_tasks(self, *args, **kwargs): return []
                def get_story_tasks(self, *args, **kwargs): return []
            _clickhouse_service = DummyClickHouseService()
    return _clickhouse_service

clickhouse_service = get_clickhouse_service()
