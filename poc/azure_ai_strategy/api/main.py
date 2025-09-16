
from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel, Field
from openai import AzureOpenAI
import requests
import os
import logging
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Azure AI Search API",
    description="API for searching questions using Azure AI Search and OpenAI embeddings.",
    version="1.0.0"
)

# Azure OpenAI client
try:
    client = AzureOpenAI(
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
    )
except Exception as e:
    logger.error("Failed to initialize AzureOpenAI client: %s", e)
    raise


# Azure AI Search config
SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
SEARCH_KEY = os.getenv("AZURE_SEARCH_API_KEY")
SEARCH_VERSION = os.getenv("AZURE_SEARCH_API_VERSION")
INDEX_NAME = os.getenv("SEARCH_INDEX_NAME_QUESTIONS")
DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT")
SEARCH_SIMILARITY_THRESHOLD = float(os.getenv("SEARCH_SIMILARITY_THRESHOLD", 0.75))

class SearchResult(BaseModel):
    questionId: str  = Field(..., description="The ID of the question")
    questionText: str = Field(..., description="The text of the question")
    promptId: str = Field(..., description="The ID of the prompt")
    score: float = Field(..., description="The relevance score of the question")

def get_query_embedding(query_text: str) -> list:    
    try:
        response = client.embeddings.create(
            input=[query_text],
            model=DEPLOYMENT_NAME
        )
        return response.data[0].embedding
    except Exception as e:
        logger.error("Error generating embedding: %s", e)
        raise HTTPException(status_code=500, detail="Failed to generate query embedding")


@app.get("/search", response_model=list[SearchResult], summary="Get search results", description="Retrieve search results based on the query.")
def vector_search(
    query: str = Query(..., description="Query text"), 
    integrated: bool = Query(False, description="Use integrated vector search")
):    
    try:
        logger.info("Received search query: %s", query)

         # Step 1: Vectorize query (if not integrated)
        query_vector = None
        if not integrated:
            query_vector = get_query_embedding(query)

        # Step 2: Use vector query in Azure AI Search
        url = f"{SEARCH_ENDPOINT}/indexes/{INDEX_NAME}/docs/search?api-version={SEARCH_VERSION}"
        headers = {
            "Content-Type": "application/json", 
            "api-key": SEARCH_KEY
        }

        # Build vector query
        vector_query = {
            "fields": "questionTextVector",
            "exhaustive": "true",
            "k": 5
        }

        # Determine query kind
        if integrated:
            vector_query["kind"] = "text"
            vector_query["text"] = query
        else:
            vector_query["kind"] = "vector"
            vector_query["vector"] = query_vector

        # Build request body
        body = {
            "vectorQueries": [vector_query],
            "count": "true",
            "select": "promptId,questionText,questionId"
        }

        # Send request to Azure AI Search
        logger.info("Sending search request to Azure AI Search...")
        response = requests.post(url, headers=headers, json=body)
        response.raise_for_status()
        docs = response.json().get("value", [])

        # Step 3: Filter and return top 3 results with score >= SEARCH_SIMILARITY_THRESHOLD
        filtered = [
            {
                "promptId": doc["promptId"],
                "questionId": doc["questionId"],
                "questionText": doc["questionText"],
                "score": doc["@search.score"]
            }
            for doc in docs if doc["@search.score"] >= SEARCH_SIMILARITY_THRESHOLD
        ]

        top_results = filtered
        #sorted(filtered, key=lambda x: x["score"], reverse=True)[:5]
        logger.info("Returning %d results", len(top_results))
        return top_results

    except requests.exceptions.RequestException as req_err:
        logger.error("Search request failed: %s", req_err)
        raise HTTPException(status_code=502, detail="Search service unavailable")
    except Exception as e:
        logger.error("Unexpected error during search: %s", e)
        raise HTTPException(status_code=500, detail="Internal server error")
