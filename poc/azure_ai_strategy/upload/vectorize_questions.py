import os
import json
import uuid
import requests
from dotenv import load_dotenv
from openai import AzureOpenAI

# Vectorize using OpenAI
def get_embedding(text, client, open_ai_deployment):
    response = client.embeddings.create(
        input=text,
        model=open_ai_deployment
    )
    return response.data[0].embedding

def create_embedding(question_file, output_path, client, open_ai_deployment):
    with open(question_file, 'r') as f:
        questions = json.load(f)

    # Format for Azure AI Search
    documents = []
    for q in questions:
        print(f"Creating embedding for question ID: {q['questionId']}")
        vector = get_embedding(q["questionText"], client, open_ai_deployment)
        doc = {
            "@search.action": "upload",
            "questionId": q["questionId"],
            "questionText": q["questionText"],
            "promptId": q.get("promptId") or str(uuid.uuid4()),
            "answerType": q["answerType"],
            "format": q.get("format"),
            "questionTextVector": vector
        }
        documents.append(doc)

    # Save to file
    with open(output_path, "w") as f:
        json.dump({"value": documents}, f, indent=2)
    print(f"Finished creating embeddings for all questions. Saved file to {output_path}")

def upload_document(vectorized_file, index_name, azure_search_endpoint, azure_search_api_key, azure_search_api_version):
    # Upload to Azure AI Search
    upload_url = f"{azure_search_endpoint}/indexes/{index_name}/docs/index?api-version={azure_search_api_version}"
    print(f"Uploading vectorized questions to {upload_url}")
    headers = {
        "Content-Type": "application/json",
        "api-key": azure_search_api_key
    }

    with open(vectorized_file, "r") as f:
        payload = f.read()

    response = requests.post(upload_url, headers=headers, data=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")

if __name__ == "__main__":
    print("Starting the embedding creation and upload process...")
    # Load environment variables
    load_dotenv()

    # Set Open AI Configuration    
    client = AzureOpenAI(
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        azure_endpoint= os.getenv("AZURE_OPENAI_ENDPOINT")
    )

    # Load Azure Search Configuration
    azure_search_endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
    azure_search_api_key = os.getenv("AZURE_SEARCH_API_KEY")
    azure_search_api_version = os.getenv("AZURE_SEARCH_API_VERSION")
    azure_open_ai_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    index_name = os.getenv("SEARCH_INDEX_NAME_QUESTIONS")
    vectorized_output = "../sample_data/vectorized_questions_pgvector_new.json"
    input = "../sample_data/new_questions.json"

    # Create embeddings
    create_embedding(input, vectorized_output, client, azure_open_ai_deployment)

    # Upload document to Azure AI Search Index
    #upload_document(vectorized_output, index_name, azure_search_endpoint, azure_search_api_key, azure_search_api_version)

    print("Embedding creation and upload process completed successfully.")

