# RAG על קבצי התיעוד של כלי Agentic Coding

אפליקציית צ'אט שעונה על שאלות לגבי קבצי ה-md שכלי Agentic Coding כותבים בזמן העבודה על פרויקט: הנחיות, החלטות טכניות, כללים ואזהרות.

הנתונים מגיעים מפרויקט Angular (`workshop-management`) שפותח בעזרת **Claude Code** ו-**GitHub Copilot**. כל כלי תיעד את העבודה שלו בתיקייה נפרדת, והאפליקציה יודעת לענות גם על שאלות פתוחות ("למה בחרנו ב-PrimeNG?") וגם על שאלות של ספירה וסינון ("כמה אזהרות high יש?", "מה Copilot החליט?").

**הטכנולוגיות:** Python 3.12, uv, LlamaIndex (כולל Workflow), Cohere (embeddings ו-LLM), Pinecone, Pydantic, Gradio.

---

## מקורות הנתונים

| כלי | קובץ הנחיות | תיקיית תיעוד |
|---|---|---|
| Claude Code | `CLAUDE.md` | `docs/` |
| GitHub Copilot | `.github/copilot-instructions.md` | `.github/docs/` |

בכל תיקיית תיעוד יש חמישה קבצים: `decisions.md`, `rules.md`, `warnings.md` (עם חומרה `low` / `medium` / `high`), `changelog.md` ו-`plan.md`. כל רשומה מתחילה בכותרת `### YYYY-MM-DD · נושא`.

כל כלי כותב רק לתיקייה שלו, ולכן האפליקציה קובעת **איזה כלי כתב כל קטע לפי התיקייה שלו**.

---

## איך זה עובד

### 1. הכנת הנתונים (מריצים פעם אחת)

**חיפוש סמנטי (`prepare.py`):**
1. טעינת 12 קבצי ה-md.
2. חיתוך לפי כותרות (`MarkdownNodeParser`), כך שכל רשומה היא קטע אחד.
3. metadata לכל קטע: `tool` (claude-code או copilot), `file_name` ו-`title`.
4. embeddings עם Cohere `embed-multilingual-v3.0`, שמתאים לעברית.
5. שמירה ב-Pinecone, באינדקס `first` וב-namespace `workshop-management`.

**נתונים מובנים (`extract.py`):**
1. ה-LLM קורא כל אחד מקבצי `decisions.md`, `rules.md` ו-`warnings.md` של שני הכלים.
2. הוא ממלא סכמת Pydantic מתאימה (`schema.py`): החלטה, כלל או אזהרה.
3. הקוד מוסיף לכל רשומה את `tool` לפי התיקייה, ושומר הכול ב-`data/records.json`.

### 2. מענה על שאלה: Workflow מבוסס אירועים

כל שאלה עוברת ב-`RAGWorkflow` (`rag_workflow.py`). כל צעד מקבל אירוע ושולח אירוע לצעד הבא. בכל צעד שבו משהו לא תקין, הוא שולח `StopEvent` עם הודעה מתאימה.

התרשים נוצר אוטומטית מהקוד (`draw_workflow.py`):

```mermaid
flowchart TD
    event_StartEvent(["StartEvent"]):::startEventStyle
    step_validate_input["validate_input"]:::stepStyle
    event_QueryEvent(["QueryEvent"]):::defaultEventStyle
    step_route["route"]:::stepStyle
    event_SemanticQueryEvent(["SemanticQueryEvent"]):::defaultEventStyle
    event_StructuredQueryEvent(["StructuredQueryEvent"]):::defaultEventStyle
    step_retrieve["retrieve"]:::stepStyle
    event_RetrievedEvent(["RetrievedEvent"]):::defaultEventStyle
    step_filter_nodes["filter_nodes"]:::stepStyle
    event_FilteredEvent(["FilteredEvent"]):::defaultEventStyle
    step_synthesize["synthesize"]:::stepStyle
    step_structured_lookup["structured_lookup"]:::stepStyle
    event_StopEvent(["StopEvent"]):::stopEventStyle

    event_StartEvent --> step_validate_input
    step_validate_input --> event_QueryEvent
    step_validate_input --> event_StopEvent
    event_QueryEvent --> step_route
    step_route --> event_SemanticQueryEvent
    step_route --> event_StructuredQueryEvent
    event_SemanticQueryEvent --> step_retrieve
    step_retrieve --> event_RetrievedEvent
    step_retrieve --> event_StopEvent
    event_RetrievedEvent --> step_filter_nodes
    step_filter_nodes --> event_FilteredEvent
    step_filter_nodes --> event_StopEvent
    event_FilteredEvent --> step_synthesize
    step_synthesize --> event_StopEvent
    event_StructuredQueryEvent --> step_structured_lookup
    step_structured_lookup --> event_StopEvent

    classDef stepStyle fill:#ADD8E6,color:#000000
    classDef startEventStyle fill:#E27AFF,color:#000000
    classDef stopEventStyle fill:#FFA07A,color:#000000
    classDef defaultEventStyle fill:#90EE90,color:#000000
```

| צעד | מה הוא עושה | מתי הוא עוצר |
|---|---|---|
| `validate_input` | בודק את השאלה | **קלט ריק**: "נא לכתוב שאלה." |
| `route` | LLM מחליט לאיזה מסלול לשלוח את השאלה | – |
| `retrieve` | מחפש ב-Pinecone את 5 הקטעים הכי דומים | **אין תוצאות**: "לא נמצא מידע במסמכים." |
| `filter_nodes` | משאיר רק קטעים עם ציון דמיון של 0.45 ומעלה | **confidence נמוך**: "לא מצאתי במסמכים מידע מספיק רלוונטי לשאלה." |
| `synthesize` | LLM כותב תשובה רק מתוך הקטעים שנמצאו | – |
| `structured_lookup` | LLM ממלא סינון, הקוד מסנן את `records.json`, ו-LLM מנסח תשובה | **אין רשומות מתאימות**: "לא נמצאו רשומות שמתאימות לשאלה." |

### 3. ה-Router: שני מסלולים

| מסלול | מתאים לשאלות של... | דוגמה |
|---|---|---|
| **semantic** (Pinecone) | למה, איך, מה נעשה | "למה בחרנו ב-PrimeNG?" |
| **structured** (`records.json`) | כמה, אילו, הכול של כלי מסוים, סינון לפי חומרה או מצב | "כמה אזהרות high יש?", "מה Copilot החליט?" |

**למה צריך שני מסלולים?** חיפוש סמנטי מחזיר תמיד את 5 הקטעים הכי דומים לשאלה. לכן הוא לא יודע לספור את כל הרשומות, ולא לסנן לפי כלי או לפי חומרה. בנתונים המובנים הקוד מסנן במדויק, וה-LLM רק מנסח את התשובה.

**הסף 0.45** נקבע לפי בדיקה של 16 שאלות. שאלות על הפרויקט קיבלו ציון של 0.53 ומעלה, ושאלות לא קשורות קיבלו 0.414 לכל היותר.

---

## מבנה הפרויקט

| קובץ | תפקיד |
|---|---|
| `create_index.py` | יוצר את האינדקס ב-Pinecone (1024 ממדים, cosine). מריצים פעם אחת. |
| `prepare.py` | טוען, חותך ושומר את הקטעים ב-Pinecone. |
| `schema.py` | סכמות Pydantic: `Decision`, `Rule`, `ProjectWarning`, `RecordFilter` ו-`Route`. |
| `extract.py` | Structured Extraction מקבצי התיעוד אל `data/records.json`. |
| `rag_workflow.py` | ה-Workflow: אירועים, צעדים, Router וולידציות. |
| `agent.py` | ממשק הצ'אט ב-Gradio. |
| `draw_workflow.py` | יוצר את תרשים הזרימה ב-`docs/`. |
| `data/records.json` | הנתונים המובנים: 13 החלטות, 8 כללים ו-14 אזהרות. |

---

## התקנה והרצה

### דרישות
- Python 3.12 ו-[uv](https://docs.astral.sh/uv/)
- מפתח API של [Cohere](https://dashboard.cohere.com). מפתח Trial מספיק.
- מפתח API של [Pinecone](https://app.pinecone.io)

### הגדרה

1. מתקינים את הספריות:
   ```bash
   uv sync
   ```
2. מעתיקים את `.env.example` לקובץ בשם `.env`, וממלאים בו את שני המפתחות ואת הנתיב לפרויקט ה-Angular:
   ```
   COHERE_API_KEY=...
   PINECONE_API_KEY=...
   ANGULAR_PROJECT_PATH=C:\path\to\workshop-management
   ```

### הכנה (פעם אחת)

```bash
uv run create_index.py   # יוצר את האינדקס ב-Pinecone
uv run prepare.py        # שומר את הקטעים ב-Pinecone
uv run extract.py        # יוצר את data/records.json
```

`data/records.json` כבר נמצא בריפו, ולכן אפשר לדלג על `extract.py`.

**לא מריצים את `prepare.py` פעמיים.** בכל הרצה נוצרים מזהים חדשים לקטעים, והם יישמרו ב-Pinecone פעם נוספת. לפני הרצה חוזרת צריך למחוק את ה-namespace `workshop-management` באתר של Pinecone.

### הפעלת הצ'אט

```bash
uv run agent.py
```

ואז פותחים בדפדפן את `http://127.0.0.1:7860`.

### יצירת תרשים הזרימה מחדש

```bash
uv run draw_workflow.py
```

הפקודה יוצרת שני קבצים: `docs/workflow.html`, תרשים אינטראקטיבי שנפתח בדפדפן, ו-`docs/workflow.mermaid`.

---

## שאלות לדוגמה

| שאלה | מסלול | תוצאה |
|---|---|---|
| למה בחרנו ב-PrimeNG? | semantic | רכיבים מוכנים לטבלה, דיאלוג, Toast ואישור מחיקה |
| כמה אזהרות high יש? | structured | אזהרה אחת: הנתונים נמחקים ברענון |
| תן לי את כל ההחלטות של Copilot | structured | רק ההחלטות ש-Copilot תיעד |
| אילו אזהרות עדיין פתוחות? | structured | 12 אזהרות שלא סומנו כפתורות |
| מה מזג האוויר מחר? | semantic | נעצר ב-`filter_nodes` (confidence נמוך) |

---

## הערות ומגבלות

- **מגבלת קצב:** מפתח Trial של Cohere מוגבל ל-20 קריאות בדקה. כל שאלה צורכת 2 עד 3 קריאות.
- **אין זיכרון שיחה:** כל שאלה מטופלת בנפרד, ושאלת המשך כמו "מאיפה הבאת את זה?" לא יודעת למה היא מתייחסת.
- **שאלות קרובות לנושא:** שאלה כמו "איך מוסיפים קומפוננטה ב-Angular?" מקבלת ציון דמיון גבוה, כי היא קרובה לתוכן, ולכן עוברת את הסינון. במקרה כזה הפרומפט מורה ל-LLM לענות שאין מידע.
- **Cohere:**
  - החילוץ משתמש ב-`LLMTextCompletionProgram` ולא ב-function calling, כי function calling החזיר מחרוזות במקום אובייקטים ברשימות מקוננות.
  - התשובה במסלול המובנה משתמשת ב-`achat` ולא ב-`acomplete`, כי Cohere הסירו את ה-Generate API.
- **NetFree:** הקוד קורא ל-`netfree_unstrict_ssl` כדי לעבוד במחשב עם סינון NetFree. במחשב אחר אפשר להשאיר את הקריאה.
