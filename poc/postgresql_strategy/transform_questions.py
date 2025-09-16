import json
import re

def generate_prompt_text(question_text, answer_type, format_value):
    """Generate appropriate prompt text based on question content"""
    
    # Clean up the question text for better prompt generation
    clean_question = question_text.strip()
    
    # Check if question is asking for comments/evaluation
    if any(keyword in clean_question.lower() for keyword in ['comments:', 'notes:', 'evaluation']):
        return f"Please provide detailed comments about: {clean_question}"
    
    # Check if question is asking for a response to a quote or statement
    if '"' in clean_question or "'" in clean_question:
        return f"Please provide a detailed response to: {clean_question}"
    
    # For multiple choice or radio button questions
    if answer_type in ['multiple_choice', 'radio', 'single_choice']:
        return f"Select the appropriate option for: {clean_question}"
    
    # For checkbox questions
    if answer_type == 'checkbox':
        return f"Select all applicable options for: {clean_question}"
    
    # For text/freetext questions
    if answer_type in ['freetext', 'text']:
        return f"Please provide a detailed response to: {clean_question}"
    
    # Default fallback
    return f"Please respond to: {clean_question}"

def transform_data():
    """Transform the vectorized questions data to match the database schema"""
    
    # Load the original data
    with open('../sample_data/vectorized_questions_pgvector_new.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    transformed_questions = []
    
    for item in data['value']:
        # Extract and transform the data according to the mapping
        transformed_item = {
            'question_id': item['questionId'],
            'question_text': item['questionText'],
            'prompt_text': generate_prompt_text(
                item['questionText'], 
                item.get('answerType', ''), 
                item.get('format', '')
            ),
            'status': 'prompt_loaded',  # Set status as prompt_loaded since we're generating prompts
            'question_vector': item['questionTextVector'],
            'answer_type': item.get('answerType', '').lower() if item.get('answerType') else None,
            'format': item.get('format', '').lower() if item.get('format') else None
        }
        
        transformed_questions.append(transformed_item)
    
    # Save the transformed data
    output_data = {'questions': transformed_questions}
    
    with open('../sample_data/vectorized_questions_pgvector_new_formatted.json', 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    
    print(f"Successfully transformed {len(transformed_questions)} questions")
    print("Output saved to: ../sample_data/vectorized_questions_pgvector_new_formatted.json")
    
    return transformed_questions

if __name__ == "__main__":
    transform_data()
