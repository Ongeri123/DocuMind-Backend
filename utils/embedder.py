import requests
import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

def embed_chunks(chunks: list[str]) -> list[list[float]]:
    embeddings = []

    for chunk in chunks:
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent?key={GEMINI_API_KEY}",
            json={
                "content": {
                    "parts": [{"text": chunk}]
                }
            }
        )

        if response.status_code != 200:
            raise Exception(f"Embedding failed: {response.status_code} {response.text}")

        vector = response.json()['embedding']['values']
        embeddings.append(vector)

    return embeddings