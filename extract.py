import json
import os
from pathlib import Path

from dotenv import load_dotenv
from netfree_unstrict_ssl import unstrict_ssl
from llama_index.core.program import LLMTextCompletionProgram
from llama_index.llms.cohere import Cohere

from schema import DecisionList, RuleList, WarningList

load_dotenv()
unstrict_ssl()

ANGULAR_PROJECT = Path(r"C:\Users\Brand New\Documents\יד לימודים\אנגולר\עבודות שלי\workshop-management")
RECORDS_FILE = Path(__file__).parent / "data" / "records.json"

TOOL_FOLDERS = {
    "claude-code": ANGULAR_PROJECT / "docs",
    "copilot": ANGULAR_PROJECT / ".github" / "docs",
}

FILE_SCHEMAS = {
    "decisions": DecisionList,
    "rules": RuleList,
    "warnings": WarningList,
}

PROMPT = """Extract every entry from this markdown file.
Each ### heading is one entry. Keep the text in Hebrew.

{text}"""

llm = Cohere(
    api_key=os.environ["COHERE_API_KEY"],
    model="command-a-03-2025",
    temperature=0,
)

records = {"decisions": [], "rules": [], "warnings": []}

for tool, folder in TOOL_FOLDERS.items():
    for kind, schema in FILE_SCHEMAS.items():
        text = (folder / f"{kind}.md").read_text(encoding="utf-8")

        program = LLMTextCompletionProgram.from_defaults(
            output_cls=schema,
            llm=llm,
            prompt_template_str=PROMPT,
        )
        result = program(text=text)

        items = result.model_dump()[kind]
        for item in items:
            item["tool"] = tool
            records[kind].append(item)

        print(tool, kind, len(items))

RECORDS_FILE.parent.mkdir(exist_ok=True)
RECORDS_FILE.write_text(
    json.dumps(records, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"Saved to {RECORDS_FILE}")
