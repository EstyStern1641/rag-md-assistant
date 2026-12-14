import json
import os
from pathlib import Path

from dotenv import load_dotenv
from netfree_unstrict_ssl import unstrict_ssl
from pinecone import Pinecone
from llama_index.core import PromptTemplate, VectorStoreIndex
from llama_index.core.llms import ChatMessage
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.core.program import LLMTextCompletionProgram
from llama_index.core.response_synthesizers import ResponseMode, get_response_synthesizer
from llama_index.core.schema import NodeWithScore
from llama_index.core.workflow import Event, StartEvent, StopEvent, Workflow, step
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.llms.cohere import Cohere
from llama_index.vector_stores.pinecone import PineconeVectorStore

from schema import RecordFilter, Route

load_dotenv()
unstrict_ssl()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")

if not PINECONE_API_KEY:
    raise ValueError("PINECONE_API_KEY is missing from the environment")
if not COHERE_API_KEY:
    raise ValueError("COHERE_API_KEY is missing from the environment")

RECORDS_FILE = Path(__file__).parent / "data" / "records.json"
CONFIDENCE_THRESHOLD = 0.45


# Prompts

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

STRUCTURED_TEMPLATE = """Answer the question using only these records from the project documentation.
If the question asks how many, count the records. Always answer in Hebrew.

Records:
{records}

Question: {query}
Answer:"""


# Semantic search: Pinecone + Cohere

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


# Structured data: records extracted by extract.py

with open(RECORDS_FILE, encoding="utf-8") as f:
    RECORDS = json.load(f)

route_program = LLMTextCompletionProgram.from_defaults(
    output_cls=Route,
    llm=llm,
    prompt_template_str="""Choose how to answer this question about project documentation.
Examples:
- "כמה אזהרות high יש?" -> structured
- "תן לי את ההחלטות של Copilot" -> structured
- "למה בחרנו ב-Bootstrap?" -> semantic
Question: {query}""",
)

filter_program = LLMTextCompletionProgram.from_defaults(
    output_cls=RecordFilter,
    llm=llm,
    prompt_template_str="Fill the filter for this question about project documentation.\nQuestion: {query}",
)


async def extract_filter(query):
    return await filter_program.acall(query=query)


def filter_records(record_filter):
    results = []
    for record in RECORDS[record_filter.kind]:
        if record_filter.tool is not None and record["tool"] != record_filter.tool:
            continue
        if record_filter.severity is not None and record.get("severity") != record_filter.severity:
            continue
        if record_filter.resolved is not None and record.get("resolved") != record_filter.resolved:
            continue
        results.append(record)
    return results


# Workflow events

class QueryEvent(Event):
    query: str


class SemanticQueryEvent(Event):
    query: str


class StructuredQueryEvent(Event):
    query: str


class RetrievedEvent(Event):
    query: str
    nodes: list[NodeWithScore]


class FilteredEvent(Event):
    query: str
    nodes: list[NodeWithScore]


# Workflow

class RAGWorkflow(Workflow):

    @step
    async def validate_input(self, ev: StartEvent) -> QueryEvent | StopEvent:
        query = ev.get("query", "").strip()
        if not query:
            return StopEvent(result="נא לכתוב שאלה.")
        return QueryEvent(query=query)

    @step
    async def route(self, ev: QueryEvent) -> SemanticQueryEvent | StructuredQueryEvent:
        decision = await route_program.acall(query=ev.query)
        if decision.route == "structured":
            return StructuredQueryEvent(query=ev.query)
        return SemanticQueryEvent(query=ev.query)

    @step
    async def retrieve(self, ev: SemanticQueryEvent) -> RetrievedEvent | StopEvent:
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

    @step
    async def structured_lookup(self, ev: StructuredQueryEvent) -> StopEvent:
        record_filter = await extract_filter(ev.query)
        records = filter_records(record_filter)
        if not records:
            return StopEvent(result="לא נמצאו רשומות שמתאימות לשאלה.")
        prompt = STRUCTURED_TEMPLATE.format(
            records=json.dumps(records, ensure_ascii=False, indent=2),
            query=ev.query,
        )
        response = await llm.achat([ChatMessage(role="user", content=prompt)])
        return StopEvent(result=response.message.content)
