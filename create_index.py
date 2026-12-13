import os
from dotenv import load_dotenv
load_dotenv()                      # טוען את המפתחות מקובץ .env

from netfree_unstrict_ssl import unstrict_ssl
unstrict_ssl()                     # כדי שהחיבור יעבוד עם NetFree

from pinecone import Pinecone, ServerlessSpec

pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])   # התחברות לחשבון

pc.create_index(
    name="first",                  # שם האינדקס, אותו שם שמופיע ב-prepare.py
    dimension=1024,                # גודל הווקטור ש-Cohere מחזירה
    metric="cosine",               # איך מודדים דמיון בין וקטורים
    spec=ServerlessSpec(cloud="aws", region="us-east-1"),  # חינמי, כמו שראית באתר
)

print("האינדקס נוצר!")
