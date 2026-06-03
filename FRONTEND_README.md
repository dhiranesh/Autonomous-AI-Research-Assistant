# Frontend Architecture & Interface Documentation
## Autonomous AI Research Assistant (UI Layer)

This document provides a comprehensive overview of the Frontend layer, layout design patterns, visual state tokens, client-side interactive component behaviors, and the JSON API integration bridge that drives the **Autonomous AI Research Assistant** platform.

---

## 1. Visual System & Design Pattern

The interface is engineered around a premium **Glassmorphic Dark Mode** design system. It uses blurred semi-transparent layers, neon accents, and responsive layout panels to create an immersive, futuristic dashboard for document and image analysis.

### 1.1 Color Palette Specifications
The visual theme is defined in `static/style.css` using CSS custom properties:

| Token Name | Value (Hex/HSL) | Purpose / UI Role |
| :--- | :--- | :--- |
| `--bg` | `#09090e` | Deep midnight base background |
| `--bg-gradient` | `linear-gradient(135deg, #09090e 0%, #110e21 100%)` | Canvas backdrop gradient |
| `--sidebar-bg` | `rgba(12, 10, 24, 0.7)` | Left side panel transparent layer |
| `--panel` | `rgba(26, 22, 50, 0.45)` | Core glassmorphic card backdrop |
| `--panel-border` | `rgba(255, 255, 255, 0.08)` | Thin subtle boundary borders |
| `--secondary` | `#06b6d4` | Vibrant neon teal glow (interactive accents) |
| `--accent-green` | `#10b981` | Energetic emerald green (success/completions) |
| `--text` | `#f1f5f9` | Primary white text |
| `--text-muted` | `#94a3b8` | Muted silver gray text |

### 1.2 Layout & Structural Grid
The application enforces a rigid, full-height (`100vh`) dashboard view structure:
- **Left Navigation Sidebar**: Fixed width (`260px`), housing the brand branding and top-level session navigators. It utilizes absolute centering for visual stability.
- **Main Workspace Content Grid**: Divided dynamically into a header control block and a double-column interactive widget area.
- **Sliding side-drawer**: Hidden off-canvas on the right edge. Slides in (`right: 0`) when active to display document summaries and inline context-aware chats.

---

## 2. Detailed UI Component & Button Breakdown

The frontend interactions are event-driven, operating asynchronously through Javascript handlers in `static/app.js`.

### 2.1 Navigation Controls
- **Dashboard Button (`/dashboard`)**: Re-initializes the active document feed listing. In a single-page environment, it clears current drawer contexts and returns visual focus to the document database.
- **Upload Navigation Target**: Sets browser scroll focus onto the File Upload Card widget, flashing its borders to emphasize drop capabilities.
- **Logout Action (`/logout`)**: Clears session credentials from cookie headers and redirects the client to the `/login` gateway.

### 2.2 File Upload Panel
- **Drag-and-Drop Container**:
  * Employs `dragenter` and `dragover` listeners.
  * Transitions container background properties dynamically (changing outline borders to neon teal `--secondary` and opacity to `10%`).
- **Choose File Input**: Native hidden `<input type="file">` restricted to `application/pdf,image/png,image/jpeg,image/webp`. 
- **Process Document Button**:
  * Disables itself upon click to prevent double submissions.
  * Displays a loading skeleton spinner: `⟳ Processing...`.
  * Calls the POST `/upload` API using standard multi-part payload encoding (`FormData`).

### 2.3 Document Card Feed (Tracked Item Grid)
Each document card exposes a core file status badge (PDF icon vs. Image preview thumbnail) along with four actions:

```
+--------------------------------------------------------------------+
| 📄 Document_Name.pdf                                               |
| 📅 2026-06-03  👤 admin                                            |
|                                                                    |
| [Summarize 📝]   [Chat 💬]   [Export Brief 📄]   [Delete 🗑️]        |
+--------------------------------------------------------------------+
```

1. **Summarize Button**:
   * Sends a POST `/summarize/<paper_id>` payload.
   * Forces the side-drawer to slide open into the **Summary** tab viewport.
   * Displays dynamic loading text inside the panel before rendering the markdown response payload using `marked.js`.
2. **Chat Button**:
   * Binds the current panel target's `<id>` to the active chat context.
   * Slides the drawer open, highlights the **Chat** tab, and triggers GET `/chats/<paper_id>` to reload session history.
3. **Export Brief Button**:
   * Fetches `/export/<paper_id>`.
   * Formats response markdown text into a client-side Blob memory reference.
   * Automatically streams the generated brief down to local storage (`research_brief_<id>_<filename>.md`).
4. **Delete Button**:
   * Displays a system modal warning confirmation.
   * Triggers a DELETE `/delete/<paper_id>` transaction.
   * Removes the target container element from the DOM and re-renders the document feed.

### 2.4 Side-Drawer Chat Interface
- **Chat History Feed**: Multi-message timeline that supports alternating CSS styling (`.q` for user queries, `.a` for AI answers). Includes automatic auto-scroll features (`hist.scrollTop = hist.scrollHeight`).
- **Question Input Box**: Text capture element that triggers input validation upon keystroke, disabling the submission queue if empty.
- **Send Button**: Serializes questions to `application/json` format, issues a POST `/ask/<paper_id>` call, and locks inputs to prevent duplicate processing while waiting for the AI response.

---

## 3. System Integration & Internal Changes

The front-end user experience is driven by underlying structural upgrades inside the Flask application. Below is the documentation for these system-level modules.

### 3.1 NVIDIA NIM Cloud Migration
The platform has transitioned from slow, local processing constraints (such as Ollama and local Mistral frameworks) to a high-speed cloud-based architecture.

```mermaid
sequenceDiagram
    participant User as UI Client
    participant Flask as Flask Server (app.py)
    participant NVIDIA as NVIDIA NIM Cloud API
    
    User->>Flask: Upload Image/PDF File
    Flask->>Flask: Extends Allowed Formats & Extracts Text
    Flask->>NVIDIA: API Payload (stepfun-ai/step-3.7-flash)
    NVIDIA->>Flask: 200 OK Json Object (Content + Reasoning)
    Flask->>User: Renders Markdown Output (marked.js)
```

- **Core Model**: `stepfun-ai/step-3.7-flash`
- **Impact on UI**: Drastically reduces generation latency for summaries and complex analytical Q&A queries.
- **Multimodal capabilities**: UI elements can now feed raw images along with precise instructional prompts to the model, processing visual tables, mathematical symbols, and diagrams directly inside the web browser.

### 3.2 Multimodal Processing Pipeline
When files are sent from the upload card interface to the `/upload` backend route, the processing splits based on the file type:

1. **Document Pipeline (PDFs)**:
   * File gets uploaded to `uploads/`.
   * The Python backend reads layout maps via `PyPDF2.PdfReader`.
   * Raw text strings are structured and written to the SQLite database storage (`data.db`).
2. **Visual Pipeline (Images)**:
   * Recognizes image extensions (`.png`, `.jpg`, `.jpeg`, `.webp`).
   * The text payload column in SQLite is marked as `[IMAGE_FILE]`.
   * When queried (e.g. during Chat or Summarization), the backend reads the image file and base64-encodes the stream:
     ```python
     def read_image_data_url(path):
         ext = Path(path).suffix.lower()
         mime = IMAGE_MIME_TYPES.get(ext, "image/jpeg")
         with open(path, "rb") as f:
             image_b64 = base64.b64encode(f.read()).decode()
         return f"data:{mime};base64,{image_b64}"
     ```
   * The resulting data URL is sent to the Stepfun NIM endpoint as a standard multimodal image reference.

### 3.3 Resilient Hybrid Fallback Engine
To guarantee uptime in case the cloud server goes offline, the backend implements an automated fallback architecture:

> [!NOTE]
> The UI remains fully functional even during API connection timeouts. If the NVIDIA API key becomes invalid or requests fail, the backend shifts processing from Stepfun cloud-rendering to local heuristics.

- **Regex Sentence Extraction**: Falls back to extracting leading descriptive sentences using regular expression pattern matchers:
  ```python
  def extract_sentences(text, count=3):
      sentences = re.split(r'[.!?]+', text)
      sentences = [s.strip() for s in sentences if len(s.strip()) > 15]
      return " ".join(sentences[:count])
  ```
- **Proximity & Keyword Matching**: Uses search keyword arrays and punctuation boundaries inside raw database text files to draft quick answers to chat inputs.
- **Local Summarizers**: Paragraph text segments and key bullet lists are automatically parsed locally on-the-fly and returned as clean markdown outputs.

---

## 4. API Endpoint Integration Details

The frontend communicates with the Flask API via the following JSON routes:

### 4.1 `/upload` [POST]
- **Payload**: `FormData` containing the file object.
- **Success Response (`200 OK`)**:
  ```json
  {
    "success": true,
    "id": 4
  }
  ```

### 4.2 `/paper/<int:paper_id>` [GET]
- **Success Response (`200 OK`)**:
  ```json
  {
    "id": 4,
    "filename": "chart_distribution.png",
    "text": "[IMAGE_FILE]",
    "uploaded_by": "admin",
    "created_at": "2026-06-03T05:12:00",
    "filepath": "/uploads/174987623_chart_distribution.png",
    "is_image": true
  }
  ```

### 4.3 `/summarize/<int:paper_id>` [POST]
- **Success Response (`200 OK`)**:
  ```json
  {
    "summary": "### Executive Summary\nThis chart details resource allocation over time...",
    "key_points": [
      "Teal representing visual assets peak in Q2.",
      "Green representing data integrations shows uniform growth.",
      "Total CPU overhead spikes during migration."
    ]
  }
  ```

### 4.4 `/ask/<int:paper_id>` [POST]
- **Payload**: `{"question": "What is the peak memory usage shown?"}`
- **Success Response (`200 OK`)**:
  ```json
  {
    "answer": "**Peak memory usage** is listed at **16.4 GB** around index 42."
  }
  ```

### 4.5 `/export/<int:paper_id>` [GET]
- **Success Response (`200 OK`)**:
  ```json
  {
    "filename": "research_brief_4_chart_distribution.md",
    "content": "# Research Brief: chart_distribution.png\n..."
  }
  ```
