# CLAUDE.md

## על הפרויקט

פרויקט RAG עם LlamaIndex, מטלה בקורס AI. האפליקציה טוענת את קבצי ה-md שכלי Agentic Coding כותבים (הנחיות, החלטות, כללים, אזהרות), מאנדקסת אותם ועונה על שאלות לגביהם.

הסטודנטית לומדת את הנושא. **מסבירים כל צעד בעברית ובפשטות**, ומשאירים לה לכתוב ולהבין את הקוד בעצמה, כי זו המטרה הלימודית.

**הסטאק:** Python 3.12, uv, LlamaIndex, Cohere (embeddings ו-LLM), Pinecone, Gradio.
**סינון:** במחשב יש NetFree. לכן `netfree_unstrict_ssl` בקוד, ו-`uv sync --system-certs` בהתקנה (`--native-tls` הוא השם הישן של אותו דגל). הורדת קבצי zip מ-GitHub חסומה.

## שלבי המטלה

1. **שלב א' (MVP):** טעינה ← חיתוך ל-chunks ← Cohere embeddings ← Pinecone (עם metadata: כלי, קובץ, כותרת). צ'אט ב-Gradio: Retriever ← Postprocessor ← Response Synthesizer.
2. **שלב ב':** לשכתב את הקוד כ-Workflow מבוסס אירועים (LlamaIndex Workflow), עם ולידציות: קלט ריק, אין תוצאות, confidence נמוך.
3. **שלב ג':** סכמת Pydantic (החלטות, כללים, אזהרות) ← Structured Extraction ל-JSON ← Router שבוחר בין חיפוש סמנטי לשליפה מהנתונים המובנים.
4. **הגשה:** ריפו ציבורי ב-GitHub, README ותרשים זרימה של ה-Workflow.

## מקורות הנתונים (קבצי md)

פרויקט המקור הוא אפליקציית Angular בנתיב:
`C:\Users\Brand New\Documents\יד לימודים\אנגולר\עבודות שלי\workshop-management`

| כלי | הנחיות | תיעוד |
|---|---|---|
| Claude Code | `CLAUDE.md` | `docs/` |
| GitHub Copilot | `.github/copilot-instructions.md` | `.github/docs/` |

- כל כלי כותב רק לתיקייה שלו. כך אפשר לקבוע את ה-metadata של "איזה כלי" לפי התיקייה.
- קבצי התיעוד: `decisions.md`, `rules.md`, `warnings.md` (עם חומרה low/medium/high), `changelog.md`, `plan.md`. לכל רשומה כותרת `### YYYY-MM-DD · נושא`.

## מצב נוכחי (2026-12-14)

**שלב א' הושלם:**
- **חשבונות:** Cohere (מפתח Trial) ו-Pinecone (Starter). המפתחות ב-`.env`.
- **`create_index.py`:** יוצר את ה-Index `first` (1024, cosine, serverless aws/us-east-1). הוא נוצר מהקוד ולא מהאתר, כי טופס האתר החדש יוצר כברירת מחדל Index עם embedding מובנה של Pinecone. מריצים אותו רק פעם אחת.
- **`prepare.py`:** טוען 12 קבצי md מפרויקט ה-Angular. משתמש ב-`input_files` עם רשימה מפורשת, כי `.github` היא תיקייה מוסתרת. מחלק לקטעים עם `MarkdownNodeParser`, ומסנן קטעים שיש בהם רק כותרת. ה-metadata כולל `tool` (claude-code או copilot, לפי התיקייה), `file_name` ו-`title`. יוצאים 66 קטעים, שנשמרים ב-namespace `workshop-management`.
- **החיפוש:** Retriever (`similarity_top_k=5`) ← `SimilarityPostprocessor(similarity_cutoff=0.45)` ← Response Synthesizer. ה-LLM הוא Cohere `command-a-03-2025`, ולא OpenAI כמו בקוד של הקורס.
- **הסף 0.45 נבדק על 16 שאלות:** שאלות על הפרויקט קיבלו 0.53 ומעלה, ושאלות לא קשורות 0.414 לכל היותר.
- **מגבלות ידועות:**
  - הצ'אט מתעלם מ-`history`.
  - ה-Retriever לא מסנן לפי `tool`, ולכן "מה Copilot שינה?" מחזיר גם קטעים של Claude Code. את זה יפתור ה-Router בשלב ג'.
  - שאלות קרובות לנושא אבל בלי תשובה, כמו "איך מוסיפים קומפוננטה ב-Angular?", עוברות את המסנן. הציון שלהן גבוה (בערך 0.60), ולכן רק הפרומפט עוצר אותן.

**שלב ב' הושלם:**
- **`rag_workflow.py`:** כל הלוגיקה, כ-`RAGWorkflow` של LlamaIndex. שלושה אירועים משלנו (`QueryEvent`, `RetrievedEvent`, `FilteredEvent`) וארבעה צעדים:
  1. `validate_input`: קלט ריק ← StopEvent.
  2. `retrieve`: אין תוצאות ← StopEvent.
  3. `filter_nodes`: confidence נמוך, כלומר כל הקטעים מתחת ל-`CONFIDENCE_THRESHOLD` ← StopEvent.
  4. `synthesize`: מחזיר את התשובה.
- **`agent.py`:** רק ממשק Gradio. קורא ל-`await workflow.run(query=message)`.
- בסוף `rag_workflow.py` יש בדיקה ב-`if __name__ == "__main__":` (`uv run rag_workflow.py`).

**הצעדים הבאים:**
1. commit לשלב ב'.
2. שלב ג': סכמת Pydantic, Structured Extraction ל-JSON, ו-Router.
3. הגשה: תרשים זרימה של ה-Workflow (`draw_all_possible_flows` מ-`llama-index-utils-workflow`, שעוד לא מותקן), README, וריפו ציבורי.

## הערות על הקוד

- `.env` מופיע ב-`.gitignore`, והמפתחות אף פעם לא עולים ל-GitHub.
- ב-`pyproject.toml` מוגדר `[tool.uv] link-mode = "copy"`. NLTK מסרב לפתוח קבצים שהם hardlink, ו-uv יוצר hardlinks כברירת מחדל.
- `prepare.py` ו-`rag_workflow.py` חייבים להשתמש באותו מודל embedding (`embed-multilingual-v3.0`) ובאותו namespace.
