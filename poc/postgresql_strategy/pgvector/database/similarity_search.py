"""
Similarity Search using SQLAlchemy and pgvector
This module provides functionality to find similar questions with existing prompts
based on vector cosine similarity.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from typing import List, Dict, Any, Optional
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class SimilaritySearchService:
    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize the similarity search service.
        
        Args:
            database_url: PostgreSQL connection string. If None, will try to build from env vars.
        """
        if database_url is None:
            # Build database URL from environment variables
            db_host = os.getenv('DB_HOST', 'localhost')
            db_port = os.getenv('DB_PORT', '5432')
            db_name = os.getenv('DB_NAME', 'assessment_db')
            db_user = os.getenv('DB_USER', 'postgres')
            db_password = os.getenv('DB_PASSWORD', '')
            
            database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        
        self.engine = create_engine(database_url)
        self.Session = sessionmaker(bind=self.engine)
    
    def find_similar_questions(
        self, 
        question_id: str, 
        similarity_threshold: float = 0.7, 
        limit: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Find questions similar to the given question_id that have prompts.
        
        Args:
            question_id: The ID of the question to find similarities for
            similarity_threshold: Minimum cosine similarity threshold (default: 0.7)
            limit: Maximum number of results to return (default: 3)
            
        Returns:
            List of dictionaries containing similarity search results
        """
        
        query = text("""
            WITH new_question AS (
                SELECT question_vector,
                       question_text,
                       question_id
                FROM assessment.question_prompts
                WHERE question_id = :question_id
                    AND status = 'new'
                    AND question_vector IS NOT NULL 
            ),
            similarity_search AS (
                SELECT nq.question_id as new_question_id,
                       nq.question_text as new_question_text,
                       qp.question_id as similar_question_id,
                       qp.question_text as similar_question_text,
                       qp.prompt_text,
                       1 - (qp.question_vector <=> nq.question_vector) as cosine_similarity
                FROM new_question nq
                CROSS JOIN assessment.question_prompts qp
                WHERE qp.status = 'prompt_loaded'
                    AND qp.question_vector IS NOT NULL
                    AND qp.question_id != nq.question_id -- Exclude self-matching
            )
            SELECT new_question_id,
                   new_question_text,
                   similar_question_id,
                   similar_question_text,
                   prompt_text,
                   cosine_similarity
            FROM similarity_search
            WHERE cosine_similarity > :similarity_threshold
            ORDER BY cosine_similarity DESC
            LIMIT :limit;
        """)
        
        with self.Session() as session:
            result = session.execute(
                query,
                {
                    'question_id': question_id,
                    'similarity_threshold': similarity_threshold,
                    'limit': limit
                }
            )
            
            # Convert results to list of dictionaries
            columns = result.keys()
            rows = result.fetchall()
            
            return [dict(zip(columns, row)) for row in rows]
    
    def get_question_status(self, question_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the status and basic info of a question.
        
        Args:
            question_id: The ID of the question to check
            
        Returns:
            Dictionary with question info or None if not found
        """
        query = text("""
            SELECT question_id, question_text, status, 
                   CASE WHEN question_vector IS NOT NULL THEN true ELSE false END as has_vector,
                   created_at, updated_at
            FROM assessment.question_prompts 
            WHERE question_id = :question_id
        """)
        
        with self.Session() as session:
            result = session.execute(query, {'question_id': question_id})
            row = result.fetchone()
            
            if row:
                return dict(zip(result.keys(), row))
            return None


def main():
    """
    Example usage of the SimilaritySearchService
    """
    
    # Initialize the service
    search_service = SimilaritySearchService()
    
    # Example question ID to search for
    question_id = "Q05"
    
    try:
        # First, check if the question exists and has the right status
        question_info = search_service.get_question_status(question_id)
        
        if not question_info:
            print(f"Question {question_id} not found in database")
            return
        
        print(f"Question Info:")
        print(f"  ID: {question_info['question_id']}")
        print(f"  Text: {question_info['question_text'][:100]}...")
        print(f"  Status: {question_info['status']}")
        print(f"  Has Vector: {question_info['has_vector']}")
        print()
        
        # Find similar questions
        similar_questions = search_service.find_similar_questions(
            question_id=question_id,
            similarity_threshold=0.7,
            limit=3
        )
        
        if similar_questions:
            print(f"Found {len(similar_questions)} similar questions:")
            print("-" * 80)
            
            for i, result in enumerate(similar_questions, 1):
                print(f"{i}. Similar Question ID: {result['similar_question_id']}")
                print(f"   Question Text: {result['similar_question_text'][:100]}...")
                print(f"   Similarity Score: {result['cosine_similarity']:.4f}")
                print(f"   Prompt Text: {result['prompt_text'][:150] if result['prompt_text'] else 'No prompt'}...")
                print()
        else:
            print(f"No similar questions found for {question_id} above the similarity threshold")
            
    except Exception as e:
        print(f"Error occurred: {e}")


if __name__ == "__main__":
    main()