# Smart Health Assessment Prompt Selector

This project streamlines the selection of prompts for health assessment questions using Azure AI Search and vector embeddings. Its primary goal is to automate and optimize the matching of new health-related questions to existing prompts, improving efficiency and accuracy in prompt generation. Users provide new questions as input, which are vectorized and queried against an indexed database of existing questions. The output is a selected prompt and an updated status for each new question, indicating the prompt generation method used.

**Technologies Used:**
- Python 3.13
- Azure AI Search
- FastAPI & Uvicorn
- JSON for data storage
- Vector embeddings (e.g., OpenAI or Azure models)
- VS Code

## Infrastructure

- Azure AI Search
    - Integrated vectorizer
- Azure OpenAI
    - Embedding deployment for vector queries
    - Embedding deployment for vector index

## Overall Flow

- Convert new question to embedding
- Send vector query
- Save selectet prompt
- Update new question status and set prompt generation method

```mermaid
flowchart TD
    A[User submits query to /search endpoint] --> B[Vectorize query using embedding model]
    B --> C[Send vector query to Azure AI Search]
    C --> D[Receive top matching documents]
    D --> E[Filter results by similarity threshold]
    E --> F[Return top 3 results with promptId, questionId, questionText, score]
```

## Usage

### Activate your virtual environment

```
venv\Scripts\activate
```

### Install dependencies

```
pip install -r requirements.txt
```

### Set your credentials in .env

```
# AI Search
AZURE_SEARCH_ENDPOINT=https://{REPLACE}.search.windows.net
AZURE_SEARCH_API_KEY=
AZURE_SEARCH_API_VERSION=2024-07-01
# OpenAI
AZURE_OPENAI_ENDPOINT=https://{REPLACE}.openai.azure.com/
AZURE_OPENAI_API_VERSION=2025-04-01-preview
AZURE_OPENAI_API_KEY=
AZURE_OPENAI_DEPLOYMENT=text-embedding-ada-002
# IndexName
SEARCH_INDEX_NAME_QUESTIONS=health-questions-index
```

### Then run the script

```
python index\create_index.py
python upload\vectorize_questions.py
python search\get_existing_prompt.py
python search\run_vector_query.py
```

### Run the API

```
uvicorn main:app --port 8081 --reload
```

#### Search using the API endpoint

```
@url = http://127.0.0.1:8081
@search_query_01 = "Do you own a car?"
GET {{url}}/search?query={{search_query_01}} HTTP/1.1
Accept: application/json
```

## Search Index Schema

| Column Name         | Column Type               | Searchable | Retrievable | Notes                                                        |
|---------------------|---------------------------|------------|-------------|--------------------------------------------------------------|
| questionId          | Edm.String                | No         | Yes         | Primary key                                                  |
| questionText        | Edm.String                | Yes        | Yes         | Filterable and sortable                                      |
| promptId            | Edm.String                | No         | Yes         | Filterable                                                   |
| answerType          | Edm.String                | No         | Yes         | Filterable                                                   |
| format              | Edm.String                | No         | Yes         | Filterable                                                   |
| questionTextVector  | Collection(Edm.Single)    | Yes        | Yes         | Vector field; stored; 1536 dimensions; uses vector-profile-01|
| category            | Edm.String                | Yes        | Yes         | Future. Support labels                                       |
| tags                | Collection(Edm.String)    | Yes        | Yes         | Future. Support labels                                       |
| normalizedText      | Edm.String                | Yes        | No          | Future. Normalize question text and vectorize that.          |

## Best Practices

- The Azure OpenAI embeddings model deployment you use for this skill should be ideally separate from the deployment used for other use cases, including the query vectorizer. This helps each deployment to be tailored to its specific use case, leading to optimized performance and identifying traffic from the indexer and the index embedding calls easily.

- Leverage [pre-filters](https://learn.microsoft.com/en-us/azure/search/vector-search-filters?tabs=filter-2024-07-01%2Cprefilter-mode#define-a-filter) based on category.

## Search Logs

```
OperationEven-
| where TIMESTAMP > ago(30m)
| where Name == "Query.Search" and AdditionalInfo["QueryMetadata"]["Vectors"] has "TextLength"
```