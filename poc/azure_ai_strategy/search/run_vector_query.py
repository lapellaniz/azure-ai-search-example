import os
import requests
from openai import AzureOpenAI
from dotenv import load_dotenv

print("Starting the search...")
# Load environment variables
load_dotenv()

# === Azure OpenAI Setup ===
client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
)

# === Azure AI Search Setup ===
search_endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
search_key = os.getenv("AZURE_SEARCH_API_KEY")
search_version = os.getenv("AZURE_SEARCH_API_VERSION")
index_name = os.getenv("SEARCH_INDEX_NAME_QUESTIONS")
openai_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
SEARCH_SIMILARITY_THRESHOLD = float(os.getenv("SEARCH_SIMILARITY_THRESHOLD", 0.75))

# === Step 1: Vectorize the query using Azure OpenAI ===
def get_query_embedding(query_text: str) -> list:
    response = client.embeddings.create(
        input=[query_text],
        model=openai_deployment
    )
    return response.data[0].embedding

# === Step 2: Run vector query against Azure AI Search ===
def vector_search(query_text: str):
    query_vector = get_query_embedding(query_text)

    url = f"{search_endpoint}/indexes/{index_name}/docs/search?api-version={search_version}"
    headers = {
        "Content-Type": "application/json",
        "api-key": search_key
    }

    body = {
        "vectorQueries": [
            {
                "kind": "vector",
                "vector": query_vector,
                "fields": "questionTextVector",
                "exhaustive": "true",
                "k": 5,  # retrieve top x to filter by score                
            }
        ],
        "count": "true",        
        "select": "promptId,questionText,questionId"
    }

    response = requests.post(url, headers=headers, json=body)
    print(response.json())
    results = response.json()["value"]

    # Filter by score > SEARCH_SIMILARITY_THRESHOLD and return top 3
    filtered = [r for r in results if r["@search.score"] >= SEARCH_SIMILARITY_THRESHOLD]
    top_3 = sorted(filtered, key=lambda x: x["@search.score"], reverse=True)[:3]

    return top_3

# === Example Usage ===
query = "Do you feel safe at home?"
results = vector_search(query)

for r in results:
    print(f"Score: {r['@search.score']:.3f} | ID: {r['questionId']} | Prompt: {r['promptId']} | Text: {r['questionText']} | promptId: {r['promptId']}")