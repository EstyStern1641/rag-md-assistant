import gradio as gr

from rag_workflow import RAGWorkflow

workflow = RAGWorkflow(timeout=60)


async def chat(message, history):
    return await workflow.run(query=message)


demo = gr.ChatInterface(
    fn=chat,
    title="RAG Chat",
    description="Ask a question about the indexed documents.",
)


if __name__ == "__main__":
    demo.launch()