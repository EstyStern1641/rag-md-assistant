import os
from pathlib import Path

from dotenv import load_dotenv
from netfree_unstrict_ssl import unstrict_ssl
from pinecone import Pinecone
from llama_index.core import SimpleDirectoryReader, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import MarkdownNodeParser
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.vector_stores.pinecone import PineconeVectorStore

load_dotenv()
unstrict_ssl()

ANGULAR_PROJECT = Path(r"C:\Users\Brand New\Documents\יד לימודים\אנגולר\עבודות שלי\workshop-management")
DOC_NAMES = ["decisions.md", "rules.md", "warnings.md", "changelog.md", "plan.md"]


# Loading

files = [ANGULAR_PROJECT / "CLAUDE.md", ANGULAR_PROJECT / ".github" / "copilot-instructions.md"]
files += [ANGULAR_PROJECT / "docs" / name for name in DOC_NAMES]
files += [ANGULAR_PROJECT / ".github" / "docs" / name for name in DOC_NAMES]


def get_metadata(file_path):
    path = Path(file_path)
    if ".github" in path.parts:
        tool = "copilot"
    else:
        tool = "claude-code"
    return {"tool": tool, "file_name": path.name}


reader = SimpleDirectoryReader(input_files=files, file_metadata=get_metadata)
documents = reader.load_data()


# Chunking: one node per markdown heading

node_parser = MarkdownNodeParser()
nodes = node_parser.get_nodes_from_documents(documents=documents, show_progress=True)
nodes = [node for node in nodes if "\n" in node.text.strip()]
for node in nodes:
    first_line = node.text.split("\n")[0]
    node.metadata["title"] = first_line.lstrip("# ")


# Embedding

embed_model = CohereEmbedding(
    api_key=os.environ["COHERE_API_KEY"],
    model_name="embed-multilingual-v3.0",
    input_type="search_document",
)


# Indexing and saving to Pinecone

pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
pinecone_index = pc.Index("first")
pinecone_vector_store = PineconeVectorStore(pinecone_index=pinecone_index, namespace="workshop-management")

storage_context = StorageContext.from_defaults(vector_store=pinecone_vector_store)

index = VectorStoreIndex(
    nodes,
    storage_context=storage_context,
    embed_model=embed_model,
)

print(f"Loaded {len(documents)} files, saved {len(nodes)} chunks to Pinecone")
