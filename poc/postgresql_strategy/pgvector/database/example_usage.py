"""
Example usage of the similarity search functionality
"""

from similarity_search import SimilaritySearchService
import json

def example_usage():
    """
    Demonstrate how to use the SimilaritySearchService
    """
    
    # Initialize the service (make sure your database connection is configured)
    search_service = SimilaritySearchService()
    
    # List of question IDs to test
    test_questions = ["Q01", "Q02", "Q03", "Q04", "Q05"]
    
    print("=== Similarity Search Examples ===\n")
    
    for question_id in test_questions:
        print(f"🔍 Searching for similarities to {question_id}:")
        
        try:
            # Check question status first
            status = search_service.get_question_status(question_id)
            
            if not status:
                print(f"   ❌ Question {question_id} not found\n")
                continue
                
            if status['status'] != 'new':
                print(f"   ⚠️  Question {question_id} has status '{status['status']}' (expected 'new')\n")
                continue
                
            if not status['has_vector']:
                print(f"   ⚠️  Question {question_id} has no vector embedding\n")
                continue
            
            # Find similar questions
            results = search_service.find_similar_questions(
                question_id=question_id,
                similarity_threshold=0.6,  # Lower threshold for demo
                limit=2
            )
            
            if results:
                print(f"   ✅ Found {len(results)} similar questions:")
                for i, result in enumerate(results, 1):
                    print(f"      {i}. {result['similar_question_id']} "
                          f"(similarity: {result['cosine_similarity']:.3f})")
                    print(f"         Text: {result['similar_question_text'][:80]}...")
                    if result['prompt_text']:
                        print(f"         Prompt: {result['prompt_text'][:80]}...")
                    print()
            else:
                print(f"   ❌ No similar questions found above threshold\n")
                
        except Exception as e:
            print(f"   ❌ Error: {e}\n")


def batch_similarity_search(question_ids: list, threshold: float = 0.7):
    """
    Perform batch similarity search for multiple questions
    
    Args:
        question_ids: List of question IDs to search for
        threshold: Similarity threshold
    """
    
    search_service = SimilaritySearchService()
    results = {}
    
    for question_id in question_ids:
        try:
            similar = search_service.find_similar_questions(
                question_id=question_id,
                similarity_threshold=threshold,
                limit=5
            )
            results[question_id] = similar
        except Exception as e:
            results[question_id] = {"error": str(e)}
    
    return results


if __name__ == "__main__":
    print("Make sure you have:")
    print("1. PostgreSQL running with pgvector extension")
    print("2. Database connection configured in environment variables")
    print("3. Sample data loaded in the assessment.question_prompts table")
    print("4. Required packages installed: pip install -r requirements_similarity.txt")
    print("\n" + "="*60 + "\n")
    
    # Run the examples
    try:
        example_usage()
    except Exception as e:
        print(f"Failed to run examples: {e}")
        print("\nPlease check your database connection and configuration.")