# Autonomous AI Research Assistant

The **Autonomous AI Research Assistant** is a multimodal AI-powered document analysis and research dashboard. It allows users to upload documents (PDFs) and images, extract their contents, and interact with an advanced AI model to summarize, chat, and generate research briefs. 

Powered by the **NVIDIA NIM API** and the **Stepfun (`step-3.7-flash`)** model, the platform combines seamless file handling with powerful generative AI to streamline your research workflows.

---

## 🌟 Key Features

- **Multimodal Uploads**: Support for both PDF documents and Images (PNG, JPG, JPEG, WEBP).
- **AI Summarization**: Automatically generate executive summaries for long documents and complex images.
- **Key Takeaway Extraction**: Instantly pull out the most important points from uploaded files.
- **Interactive Q&A Chat**: Ask questions directly about the content of your documents or images and receive detailed, context-aware answers.
- **Research Brief Exports**: Export your document's summary, key points, and recent Q&A history into a beautifully formatted Markdown (`.md`) research brief.
- **Premium Glassmorphic UI**: Enjoy a modern, sleek, and responsive dark-mode interface designed for optimal user experience.

---

## 🛠️ Technology Stack

- **Backend**: Python, Flask, SQLite
- **Frontend**: HTML5, Vanilla JavaScript, CSS3 (Glassmorphic Design)
- **AI Integration**: NVIDIA NIM API (`stepfun-ai/step-3.7-flash`)
- **Document Processing**: PyPDF2
- **Markdown Rendering**: marked.js

---

## 🚀 Installation & Setup

1. **Clone the Repository** (or download the source code):
   ```bash
   git clone <repository-url>
   cd Autonomous-AI-Research-Assistant
   ```

2. **Install Dependencies**:
   Ensure you have Python 3.8+ installed. Run the following command to install the required Python packages:
   ```bash
   pip install -r requirements.txt
   ```

3. **Set Up NVIDIA API Key**:
   The application requires an NVIDIA NIM API key to interact with the Stepfun model. You can set it as an environment variable or edit `app.py` directly (though env variables are recommended).
   ```bash
   export NVIDIA_API_KEY="your_nvidia_nim_api_key_here"
   export FLASK_SECRET="your_secure_flask_secret_key"
   ```
   *(For Windows Command Prompt, use `set NVIDIA_API_KEY="..."` and for PowerShell use `$env:NVIDIA_API_KEY="..."`)*

4. **Run the Application**:
   Start the Flask development server:
   ```bash
   python app.py
   ```

5. **Access the Dashboard**:
   Open your web browser and navigate to:
   ```
   http://localhost:5000
   ```
   - **Default Login**: 
     - **Username**: `admin`
     - **Password**: `password`

---

## 📂 Project Structure

- `app.py`: The main Flask application containing routing, database initialization, and AI API logic.
- `requirements.txt`: Python dependencies.
- `static/`
  - `app.js`: Frontend JavaScript for handling uploads, chat, summaries, and interactions.
  - `style.css`: The styling for the premium glassmorphic dark mode UI.
- `templates/`
  - `layout.html`: Base HTML template containing global structures and scripts.
  - `login.html`: The login page template.
  - `dashboard.html`: The main dashboard template where all research and document management happens.
- `uploads/`: Directory where uploaded PDFs and Images are temporarily stored.
- `data.db`: SQLite database storing user credentials, document metadata, and chat history.

---

## 🔧 Recent Fixes & Improvements

- **Multimodal File Support**: Fixed an issue in `ALLOWED_EXTENSIONS` to correctly accept image formats (`png`, `jpg`, `jpeg`, `webp`) on the backend, aligning with the frontend's capabilities.
- **NVIDIA Stepfun Integration**: Successfully migrated from local Ollama to the high-performance NVIDIA NIM Cloud API (`stepfun-ai/step-3.7-flash`), unlocking advanced multimodal reasoning capabilities.
- **UI/UX Overhaul**: Transitioned the interface to a sleek dark mode with glassmorphic elements, a sliding side-drawer for document interactions, and improved drag-and-drop file handling.

---

## 📜 License

This project is open-source and available under the MIT License. Feel free to fork, modify, and enhance it for your personal or commercial research needs.
