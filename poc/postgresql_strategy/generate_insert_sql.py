import json

def generate_insert_sql():
    """Generate SQL INSERT statements from the formatted JSON data"""
    
    # Load the formatted data
    with open('../sample_data/vectorized_questions_pgvector_new_formatted.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Start building the SQL script
    sql_lines = [
        "-- Insert data into question_prompts table",
        "-- Generated from vectorized_questions_pgvector_new_formatted.json",
        "",
        "SET search_path TO assessment, public;",
        "",
        "-- Insert all questions with vectors",
        "INSERT INTO question_prompts (question_id, question_text, status, question_vector, answer_type, format) VALUES"
    ]
    
    questions = data['questions']
    
    for i, question in enumerate(questions):
        # Format the vector as a PostgreSQL vector literal
        vector_str = '[' + ','.join(map(str, question['question_vector'])) + ']'
        
        # Escape single quotes in text fields
        question_text = question['question_text'].replace("'", "''")
        
        # Build the VALUES clause
        values_clause = f"('{question['question_id']}', '{question_text}', '{question['status']}', '{vector_str}'::vector, "
        
        # Handle nullable fields
        answer_type = f"'{question['answer_type']}'" if question['answer_type'] else 'NULL'
        format_val = f"'{question['format']}'" if question['format'] else 'NULL'
        
        values_clause += f"{answer_type}, {format_val})"
        
        # Add comma except for the last item
        if i < len(questions) - 1:
            values_clause += ","
        else:
            values_clause += ";"
        
        sql_lines.append(values_clause)
    
    # Add some verification queries
    sql_lines.extend([
        "",
        "-- Verify the data was inserted",
        "SELECT COUNT(*) as total_questions FROM question_prompts;",
        "",
        "-- Show sample of inserted data",
        "SELECT question_id, question_text, answer_type, format",
        "FROM question_prompts",
        "ORDER BY question_id",
        "LIMIT 5;",
        "",
        "-- Check vector dimensions",
        "SELECT question_id, array_length(question_vector, 1) as vector_dimension",
        "FROM question_prompts",
        "WHERE question_vector IS NOT NULL",
        "LIMIT 3;"
    ])
    
    # Write the SQL script
    sql_content = '\n'.join(sql_lines)
    
    with open('pgvector/database/insert_new_questions.sql', 'w', encoding='utf-8') as f:
        f.write(sql_content)
    
    print(f"Successfully generated SQL script with {len(questions)} INSERT statements")
    print("SQL script saved to: pgvector/database/insert_new_questions.sql")

if __name__ == "__main__":
    generate_insert_sql()
