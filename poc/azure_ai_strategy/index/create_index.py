import os
import json
import re
from urllib import response
import requests
from dotenv import load_dotenv

def replace_tokens_in_string(s):
    # Replace all tokens in the format __ENV_VAR__ with their environment variable values
    tokens = re.findall(r'__([A-Z0-9_]+)__', s)
    for token in tokens:
        env_value = os.getenv(token, '')
        s = s.replace(f'__{token}__', env_value)
    return s

def create_index(schema_file, endpoint, api_key, api_version):    
    # Load the JSON file as a string
    with open(schema_file, 'r') as f:
        json_str = f.read()

    # Apply the replacement
    updated_json_str = replace_tokens_in_string(json_str)

    # Convert the updated string back to a JSON object
    updated_schema = json.loads(updated_json_str)

    headers = {
        'Content-Type': 'application/json',
        'api-key': api_key
    }

    response = requests.put(f"{endpoint}/indexes/{updated_schema['name']}?api-version={api_version}", headers=headers, json=updated_schema) 
    
    if response.status_code in (201, 204, 200):
        print(f"Index '{updated_schema['name']}' created/updated successfully.")
    else:
        print(f"Failed to create index '{updated_schema['name']}': {response.text}")

if __name__ == "__main__":
    schema_file = os.path.join(os.path.dirname(__file__), "question_index_schema.json")    
    # Azure Search service configuration
    load_dotenv()
    endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
    api_key = os.getenv("AZURE_SEARCH_API_KEY")
    api_version = os.getenv("AZURE_SEARCH_API_VERSION")

    create_index(schema_file, endpoint, api_key, api_version)
