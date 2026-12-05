# 🎓 LearnEase AI

An AI-powered student learning assistant built on **IBM watsonx Orchestrate** (Agentic AI).

> Upload a PDF, ask questions, get multilingual explanations, generate quizzes & flashcards, and receive a personalised revision plan — all powered by your IBM watsonx Orchestrate agent.

---

## ✨ Features

| Feature | Description |
|---|---|
| 💬 **Chat Assistant** | Open-ended conversation with the AI agent at your chosen level |
| 📄 **Ask PDF** | Upload a PDF and ask questions about its content |
| 📝 **PDF Summarisation** | Generate brief overviews, detailed summaries, or key-term lists |
| 🧠 **Smart Quiz** | Auto-generate multiple-choice questions from any topic or PDF |
| 🔖 **Flashcards** | Create term/definition cards for active recall |
| 📅 **Personalised Revision** | Day-by-day study plan based on your exam date and weak topics |
| 🌐 **Multilingual** | Responses in English, Kannada (ಕನ್ನಡ), or Hindi (हिंदी) |
| 📚 **Three Learning Levels** | Beginner · Intermediate · Advanced |

---

## 🗂 Project Structure

```
LearnEase_AI_Frontend/
├── app.py                  # Main Streamlit UI
├── orchestrate_service.py  # IBM watsonx Orchestrate API client
├── document_handler.py     # Local PDF text extraction
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── .gitignore
└── README.md
```

---

## ⚡ Quick Start

### 1 — Clone the repository

```bash
git clone https://github.com/<your-username>/LearnEase_AI_Frontend.git
cd LearnEase_AI_Frontend
```

### 2 — Create a virtual environment

```bash
python -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1
```

### 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### 4 — Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your credentials:

```env
IBM_CLOUD_API_KEY=your_ibm_cloud_api_key_here
IBM_CLOUD_REGION_URL=https://iam.cloud.ibm.com/identity/token

ORCHESTRATE_API_KEY=your_orchestrate_api_key_here
ORCHESTRATE_URL=https://api.eu-de.assistant.watson.cloud.ibm.com

AGENT_UUID=your_learnease_agent_uuid_here
```

> **Security note:** `.env` is in `.gitignore` and will never be committed to Git.

### 5 — Run the app

```bash
streamlit run app.py
```

The app opens at [http://localhost:8501](http://localhost:8501).

---

## 🔑 Obtaining Credentials

| Variable | Where to find it |
|---|---|
| `IBM_CLOUD_API_KEY` | [IBM Cloud → Manage → Access → API keys](https://cloud.ibm.com/iam/apikeys) |
| `ORCHESTRATE_API_KEY` | watsonx Orchestrate workspace → Settings → API access |
| `ORCHESTRATE_URL` | watsonx Orchestrate workspace → Settings → API details (Frankfurt = `eu-de`) |
| `AGENT_UUID` | watsonx Orchestrate → your agent → API details |

---

## 🏗 Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    Browser (Streamlit)                    │
│                                                           │
│  ┌────────────┐  ┌──────────────────────────────────┐    │
│  │  PDF Upload │  │   Chat / Quiz / Flashcard UI     │    │
│  │  (local)   │  │   (app.py)                       │    │
│  └─────┬──────┘  └───────────────┬──────────────────┘    │
│        │                         │                        │
│  ┌─────▼──────┐           ┌──────▼──────────────────┐    │
│  │ document_  │           │   orchestrate_service.py │    │
│  │ handler.py │           │                          │    │
│  │ (pypdf)    │           │  IBM Cloud IAM ──► Token │    │
│  └────────────┘           │  watsonx Orchestrate API │    │
│                           │  (Watson Asst v2 format) │    │
│                           └──────────────────────────┘    │
└──────────────────────────────────────────────────────────┘
```

**Data flow:**
1. PDF is extracted locally by `document_handler.py` — bytes never leave your machine until you explicitly send text to the agent.
2. `orchestrate_service.py` exchanges your IBM Cloud API key for a short-lived IAM Bearer token.
3. The Bearer token is used to call the watsonx Orchestrate Agent Chat API (`/v2/assistants/{uuid}/sessions/{sid}/message`).
4. The agent response is displayed in the Streamlit UI.

---

## 🌐 Region URLs

| Region | ORCHESTRATE_URL |
|---|---|
| Frankfurt (eu-de) | `https://api.eu-de.assistant.watson.cloud.ibm.com` |
| Dallas (us-south) | `https://api.us-south.assistant.watson.cloud.ibm.com` |
| London (eu-gb) | `https://api.eu-gb.assistant.watson.cloud.ibm.com` |
| Tokyo (jp-tok) | `https://api.jp-tok.assistant.watson.cloud.ibm.com` |

---

## 🛡 Security

- API keys are **never** hardcoded in source code.
- All secrets are loaded at runtime from the `.env` file via `python-dotenv`.
- `.env` is listed in `.gitignore` to prevent accidental commits.
- For production, consider [Streamlit Secrets](https://docs.streamlit.io/library/advanced-features/secrets-management) or a secrets manager.

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m "Add my feature"`
4. Push: `git push origin feature/my-feature`
5. Open a Pull Request

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

*Built with ❤️ using [Streamlit](https://streamlit.io) and [IBM watsonx Orchestrate](https://www.ibm.com/products/watsonx-orchestrate).*
