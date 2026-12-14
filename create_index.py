import os

from dotenv import load_dotenv
from netfree_unstrict_ssl import unstrict_ssl
from pinecone import Pinecone, ServerlessSpec

load_dotenv()
unstrict_ssl()

# Run once: creates the Pinecone index that prepare.py fills
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])

pc.create_index(
    name="first",
    dimension=1024,                # size of a Cohere embed-multilingual-v3.0 vector
    metric="cosine",
    spec=ServerlessSpec(cloud="aws", region="us-east-1"),
)

print("Index 'first' created")
