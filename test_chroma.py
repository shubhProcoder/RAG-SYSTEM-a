import os
import chromadb
from chromadb.utils import embedding_functions
import time

ef = embedding_functions.DefaultEmbeddingFunction()

for i in range(5):
    try:
        print(f"Attempt {i+1} to initialize and download model...")
        embeddings = ef(["Test initialization"])
        print("Model downloaded and initialized successfully!")
        break
    except Exception as e:
        print(f"Error: {e}")
        time.sleep(2)
else:
    print("Failed to initialize embedding function after 5 attempts.")
