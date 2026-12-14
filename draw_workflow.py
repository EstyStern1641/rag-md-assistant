from llama_index.utils.workflow import draw_all_possible_flows, draw_all_possible_flows_mermaid

from rag_workflow import RAGWorkflow

# Interactive diagram: open in a browser
draw_all_possible_flows(RAGWorkflow, filename="docs/workflow.html")

# Mermaid diagram: GitHub draws it inside markdown files
draw_all_possible_flows_mermaid(RAGWorkflow, filename="docs/workflow.mermaid")

print("Saved docs/workflow.html and docs/workflow.mermaid")
