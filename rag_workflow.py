import os
from dotenv import load_dotenv
from netfree_unstrict_ssl import unstrict_ssl
from pinecone import Pinecone
from llama_index.core import VectorStoreIndex
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.core.schema import NodeWithScore
from llama_index.core.workflow import Event, StartEvent, StopEvent, Workflow, step
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.core import PromptTemplate
from llama_index.core.response_synthesizers import get_response_synthesizer, ResponseMode
from llama_index.llms.cohere import Cohere

load_dotenv()
unstrict_ssl()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")

if not PINECONE_API_KEY:
    raise ValueError("PINECONE_API_KEY is missing from the environment")
if not COHERE_API_KEY:
    raise ValueError("COHERE_API_KEY is missing from the environment")

TEXT_QA_TEMPLATE = PromptTemplate(
    """You are a helpful assistant.
    Answer the user's question using only the context below.
    If the context does not contain the answer, say that you do not know.
    Always answer in Hebrew.

    Context:
    {context_str}

    Question:
    {query_str}

    Answer:"""
    )

def load_index():
    pc = Pinecone(api_key=PINECONE_API_KEY)
    pinecone_index = pc.Index("first")

    vector_store = PineconeVectorStore(
        pinecone_index=pinecone_index,
        namespace="workshop-management",
    )

    embed_model = CohereEmbedding(
        api_key=COHERE_API_KEY,
        model_name="embed-multilingual-v3.0",
        input_type="search_query",
    )

    return VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        embed_model=embed_model,
    )

index = load_index()
retriever = index.as_retriever(similarity_top_k=5)
CONFIDENCE_THRESHOLD = 0.45
postprocessor = SimilarityPostprocessor(similarity_cutoff=CONFIDENCE_THRESHOLD)
llm = Cohere(
    api_key=COHERE_API_KEY,
    model="command-a-03-2025",
    temperature=0.1,
)
response_synthesizer = get_response_synthesizer(
    llm=llm,
    text_qa_template=TEXT_QA_TEMPLATE,
    response_mode=ResponseMode.COMPACT,
)

class QueryEvent(Event):
    query: str


class RetrievedEvent(Event):
    query: str
    nodes: list[NodeWithScore]


class FilteredEvent(Event):
    query: str
    nodes: list[NodeWithScore]

class RAGWorkflow(Workflow):

    @step
    async def validate_input(self, ev: StartEvent) -> QueryEvent | StopEvent:
        query = ev.get("query", "").strip()
        if not query:
            return StopEvent(result="נא לכתוב שאלה.")
        return QueryEvent(query=query)

    @step
    async def retrieve(self, ev: QueryEvent) -> RetrievedEvent | StopEvent:
                
        nodes = await retriever.aretrieve(ev.query)
        if not nodes:
            return StopEvent(result="לא נמצא מידע במסמכים.")
        return RetrievedEvent(query=ev.query, nodes=nodes)


    @step
    async def filter_nodes(self, ev: RetrievedEvent) -> FilteredEvent | StopEvent:
        nodes = postprocessor.postprocess_nodes(ev.nodes)
        if not nodes:
            return StopEvent(result="לא מצאתי במסמכים מידע מספיק רלוונטי לשאלה.")
        return FilteredEvent(query=ev.query, nodes=nodes)
    
    @step
    async def synthesize(self, ev: FilteredEvent) -> StopEvent:
        response = await response_synthesizer.asynthesize(ev.query, nodes=ev.nodes)
        return StopEvent(result=str(response))
    
if __name__ == "__main__":
    import asyncio

    async def main():
        workflow = RAGWorkflow(timeout=60)
        print(await workflow.run(query="איזו ספריית UI בחרנו?"))
        print(await workflow.run(query="   "))
        print(await workflow.run(query="מה מזג האוויר מחר?"))
    asyncio.run(main())