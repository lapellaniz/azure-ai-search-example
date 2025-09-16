import os
import requests
import numpy as np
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

# === Step 1: Vectorize the query ===
def get_query_embedding(query_text: str) -> list:
    response = client.embeddings.create(
        input=[query_text],
        model=openai_deployment
    )
    return response.data[0].embedding

# === Step 2: Search all documents (or use filters to narrow down) ===
def fetch_all_documents():
    url = f"{search_endpoint}/indexes/{index_name}/docs/search?api-version={search_version}"
    headers = {
        "Content-Type": "application/json",
        "api-key": search_key
    }
    body = {
        "search": "*",
        "select": "promptId,questionId,questionText,questionTextVector",
        "top": 1000  # adjust based on expected volume
    }
    response = requests.post(url, headers=headers, json=body)
    payload = response.json()
    print(payload)
    return payload["value"]

# === Step 3: Compute cosine similarity ===
def cosine_similarity(vec1, vec2):
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    return float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)))

# === Step 4: Run vector search manually ===
def vector_search(query_text):
    query_vector = get_query_embedding(query_text)
    documents = fetch_all_documents()

    scored_docs = []
    for doc in documents:
        if "questionTextVector" in doc:
            score = cosine_similarity(query_vector, doc["questionTextVector"])
            if score >= SEARCH_SIMILARITY_THRESHOLD:
                scored_docs.append((score, doc))

    # Sort by similarity score descending
    top_results = sorted(scored_docs, key=lambda x: x[0], reverse=True)[:3]
    return [{"score": s, "questionId": d["questionId"], "questionText": d["questionText"], "promptId": d["promptId"]} for s, d in top_results]


# === Example Usage ===
questionSearchText="Do you feel safe at home?"
print(f"Searching for: {questionSearchText}")
results = vector_search(questionSearchText)
for r in results:
    print(f"Score: {r['score']:.3f} | ID: {r['questionId']} | Text: {r['questionText']} | PromptId: {r['promptId']}")
print("Search completed.")    