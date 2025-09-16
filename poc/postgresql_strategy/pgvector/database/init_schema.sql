-- PostgreSQL schema and tables for question-prompt vector similarity search
-- Requires pgvector extension

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create schema for question-prompt data
CREATE SCHEMA IF NOT EXISTS assessment;

-- Set search path to include our schema
SET search_path TO assessment, public;

-- Create question_prompts table
CREATE TABLE IF NOT EXISTS question_prompts (
    question_id VARCHAR(50) PRIMARY KEY,
    question_text TEXT NOT NULL,
    prompt_text TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'new',
    question_vector vector(1536), -- OpenAI embedding dimension
    answer_type VARCHAR(50),
    format VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- Constraints
    CONSTRAINT valid_status CHECK (status IN ('new', 'prompt_loaded', 'processed', 'failed')),
    CONSTRAINT valid_answer_type CHECK (answer_type IN ('radio', 'checkbox', 'freetext', 'single_choice', 'multiple_choice', 'text'))
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_question_prompts_status ON question_prompts(status);
CREATE INDEX IF NOT EXISTS idx_question_prompts_vector ON question_prompts USING ivfflat (question_vector vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_question_prompts_created_at ON question_prompts(created_at);

-- Create trigger to automatically update updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_question_prompts_updated_at 
    BEFORE UPDATE ON question_prompts 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Create a view for easy similarity searches
CREATE OR REPLACE VIEW question_similarity_search AS
WITH base_questions AS (
    SELECT 
        question_id,
        question_text,
        question_vector,
        prompt_text,
        status
    FROM question_prompts
    WHERE question_vector IS NOT NULL
)
SELECT 
    q1.question_id as question_id_1,
    q1.question_text as question_text_1,
    q2.question_id as question_id_2,
    q2.question_text as question_text_2,
    q2.prompt_text,
    1 - (q1.question_vector <=> q2.question_vector) as cosine_similarity
FROM base_questions q1
CROSS JOIN base_questions q2
WHERE q1.question_id != q2.question_id;

-- Grant permissions (adjust as needed for your user)
-- GRANT ALL PRIVILEGES ON SCHEMA assessment TO your_app_user;
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA assessment TO your_app_user;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA assessment TO your_app_user;

-- Sample data insertion function
CREATE OR REPLACE FUNCTION insert_sample_question(
    p_question_id VARCHAR(50),
    p_question_text TEXT,
    p_prompt_text TEXT DEFAULT NULL,
    p_status VARCHAR(20) DEFAULT 'new',
    p_answer_type VARCHAR(50) DEFAULT NULL,
    p_format VARCHAR(50) DEFAULT NULL
)
RETURNS VOID AS $$
BEGIN
    INSERT INTO question_prompts (
        question_id, 
        question_text, 
        prompt_text, 
        status, 
        answer_type, 
        format
    ) VALUES (
        p_question_id, 
        p_question_text, 
        p_prompt_text, 
        p_status, 
        p_answer_type, 
        p_format
    )
    ON CONFLICT (question_id) DO UPDATE SET
        question_text = EXCLUDED.question_text,
        prompt_text = EXCLUDED.prompt_text,
        status = EXCLUDED.status,
        answer_type = EXCLUDED.answer_type,
        format = EXCLUDED.format,
        updated_at = CURRENT_TIMESTAMP;
END;
$$ LANGUAGE plpgsql;

-- Function to update question vector
CREATE OR REPLACE FUNCTION update_question_vector(
    p_question_id VARCHAR(50),
    p_vector_array FLOAT[]
)
RETURNS VOID AS $$
BEGIN
    UPDATE question_prompts 
    SET question_vector = p_vector_array::vector,
        updated_at = CURRENT_TIMESTAMP
    WHERE question_id = p_question_id;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Question ID % not found', p_question_id;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Display table structure
\d question_prompts;

-- Show that pgvector is enabled
SELECT * FROM pg_extension WHERE extname = 'vector';

COMMENT ON TABLE question_prompts IS 'Stores questions, their vector embeddings, and associated prompts for similarity matching';
COMMENT ON COLUMN question_prompts.question_vector IS 'Vector embedding of the question text (1536 dimensions for OpenAI embeddings)';
COMMENT ON COLUMN question_prompts.status IS 'Processing status: new, prompt_loaded, processed, failed';
