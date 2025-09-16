import json

# Read the formatted data
with open('../sample_data/vectorized_questions_pgvector_formatted.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Generate complete SQL INSERT statements
sql_statements = []
sql_statements.append('-- Complete INSERT statements for all questions')
sql_statements.append('-- Set search path to our schema')
sql_statements.append('SET search_path TO assessment, public;')
sql_statements.append('')
sql_statements.append('-- Insert all questions with vectors')

# Build the INSERT statement
values = []
for item in data:
    # Convert vector array to PostgreSQL array format
    vector_str = '[' + ','.join(map(str, item['question_vector'])) + ']'
    
    # Escape single quotes in text fields
    question_text = item['question_text'].replace("'", "''")
    prompt_text = item['prompt_text'].replace("'", "''")
    
    value = f"('{item['question_id']}', '{question_text}', '{prompt_text}', '{item['status']}', '{vector_str}'::vector, '{item['answer_type']}', '{item['format']}')"
    values.append(value)

insert_statement = '''INSERT INTO question_prompts (question_id, question_text, prompt_text, status, question_vector, answer_type, format) VALUES 
''' + ',\n'.join(values) + '''
ON CONFLICT (question_id) DO UPDATE SET
    question_text = EXCLUDED.question_text,
    prompt_text = EXCLUDED.prompt_text,
    status = EXCLUDED.status,
    question_vector = EXCLUDED.question_vector,
    answer_type = EXCLUDED.answer_type,
    format = EXCLUDED.format,
    updated_at = CURRENT_TIMESTAMP;'''

sql_statements.append(insert_statement)
sql_statements.append('')
sql_statements.append('-- Verify the data was inserted')
sql_statements.append('SELECT COUNT(*) as total_questions FROM question_prompts;')
sql_statements.append('')
sql_statements.append('-- Show sample data')
sql_statements.append('''SELECT 
    question_id, 
    LEFT(question_text, 50) as question_preview,
    status,
    answer_type,
    format
FROM question_prompts 
ORDER BY question_id 
LIMIT 5;''')

# Write to file
with open('database/insert_complete_data.sql', 'w', encoding='utf-8') as f:
    f.write('\n'.join(sql_statements))

print(f'Generated SQL script with {len(data)} questions')
print('Created: database/insert_complete_data.sql')
