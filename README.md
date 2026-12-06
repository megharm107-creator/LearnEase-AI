# LearnEase AI – Your Personal Study Assistant

## About the Project

LearnEase AI is a student learning assistant that I developed using Python, Streamlit and IBM watsonx Orchestrate.

The main idea behind this project is to make studying easier. Sometimes students find it difficult to understand lengthy study materials or prepare for exams. LearnEase AI provides different study tools in one application.

Students can upload their PDF study materials, ask questions, understand difficult topics in simple language, practise quizzes, create flashcards and get revision suggestions.

I used IBM watsonx Orchestrate to connect the application with my AI agent. The application provides a simple interface where students can access the learning features.

## Features

### 1. Home

- Simple welcome page.
- Upload study material in PDF format.
- Summarise the uploaded PDF.
- Explain the PDF in simple language.
- Access the different learning tools.

### 2. Question Mode

- Upload a PDF and ask questions about its content.
- Get answers based on the uploaded study material.
- Maintains the conversation during the current application session.
- Avoids adding unsupported information when answering from the PDF.

### 3. Learn

- Enter any topic to learn.
- Learn from an uploaded PDF or choose general topic learning.
- Get step-by-step explanations.
- Select English, Kannada or Hindi.
- Select Beginner, Intermediate or Advanced learning level.
- Get examples, important terms and practice questions.

### 4. Quiz Generator

- Generate multiple-choice practice questions.
- Choose between uploaded PDF content and a general topic.
- Select the number of questions and difficulty level.
- Answer questions and check your score.
- View the correct answers and explanations.

### 5. Flashcards

- Generate flashcards from a topic.
- Create cards using uploaded PDF content or general knowledge.
- View terms and their explanations.
- Use flashcards for revision and remembering important concepts.

### 6. Personalised Revision

- Get AI-generated revision suggestions.
- Focus on selected study topics.
- Use the suggestions to organise revision.

### 7. My Documents

- View the names of PDFs uploaded during the current application session.
- Keep track of the study materials used in the application.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Streamlit | Frontend and user interface |
| IBM watsonx Orchestrate | AI agent and response generation |
| IBM Cloud IAM | Authentication and access token generation |
| PyPDF | Extracting text from PDF files |
| Requests | Sending API requests to IBM services |
| Python-dotenv | Loading environment variables |
| JSON | Handling structured quiz and flashcard responses |

## System Architecture

The following diagram shows how the different parts of LearnEase AI communicate with each other.

```text
┌──────────────────────────────────────────────────────────────────────┐
│                         STUDENT / USER                               │
│                                                                      │
│                    Opens LearnEase AI Application                    │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     STREAMLIT WEB APPLICATION                        │
│                              app.py                                  │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                │
│  │ PDF Upload   │  │ Question Mode│  │ Learn        │                │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘                │
│         │                 │                 │                        │
│  ┌──────▼───────┐  ┌──────▼───────┐  ┌──────▼───────┐                │
│  │ Summary      │  │ Quiz         │  │ Flashcards   │                │
│  └──────────────┘  └──────────────┘  └──────────────┘                │
│                                                                      │
│                 Personalised Revision / My Documents                │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
                 ┌─────────────┴─────────────┐
                 │                           │
                 ▼                           ▼
┌──────────────────────────────┐  ┌───────────────────────────────────┐
│       PDF PROCESSING         │  │       GENERAL TOPIC INPUT         │
│                              │  │                                   │
│  PDF Upload                  │  │  Student enters a topic or        │
│       │                      │  │  learning request                 │
│       ▼                      │  │                                   │
│  PyPDF Text Extraction       │  └─────────────────┬─────────────────┘
│       │                      │                    │
│       ▼                      │                    │
│  Extracted PDF Text          │                    │
└──────────────┬───────────────┘                    │
               │                                    │
               └────────────────┬───────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│                       REQUEST PREPARATION                            │
│                              app.py                                  │
│                                                                      │
│           Prepares the prompt using the selected feature             │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    IBM CONNECTION SERVICE                            │
│                       orchestrate_service.py                         │
│                                                                      │
│  ┌─────────────────────────────┐                                     │
│  │       IBM Cloud IAM         │                                     │
│  │                             │                                     │
│  │       API Key               │                                     │
│  │          │                  │                                     │
│  │          ▼                  │                                     │
│  │    Bearer Access Token      │                                     │
│  └──────────────┬──────────────┘                                     │
│                 │                                                    │
│                 ▼                                                    │
│  ┌─────────────────────────────┐                                     │
│  │  watsonx Orchestrate API    │                                     │
│  │      Chat Completions       │                                     │
│  └──────────────┬──────────────┘                                     │
└─────────────────┼────────────────────────────────────────────────────┘
                  │
                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    IBM watsonx Orchestrate                            │
│                                                                      │
│                      LearnEase AI Agent                              │
│                               │                                      │
│                               ▼                                      │
│                     Processes User Request                           │
│                               │                                      │
│                               ▼                                      │
│                      Generates AI Response                           │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│                         OUTPUT                                       │
│                                                                      │
│                   AI-Generated Response                              │
│                              │                                       │
│                              ▼                                       │
│                    Streamlit Results Page                            │
│                              │                                       │
│                              ▼                                       │
│                          STUDENT                                     │
└──────────────────────────────────────────────────────────────────────┘
```

## How the Application Works

1. The student opens the LearnEase AI application through the Streamlit interface.
2. The student uploads a PDF or enters a general topic, depending on the selected feature.
3. For PDF-based features, the application extracts selectable text from the uploaded PDF using PyPDF.
4. The application prepares a prompt based on the student's selected feature and input.
5. The prompt is passed to `orchestrate_service.py`.
6. The IBM connection service reads the required configuration from environment variables.
7. It uses the IBM Cloud API key to request an IAM access token.
8. The service sends the request to the deployed watsonx Orchestrate agent through its Chat Completions API.
9. The agent processes the request and returns a response.
10. The response is displayed to the student through the Streamlit interface.

For general topic learning, the student can enter a topic without uploading a PDF.

## Project Folder Structure

```text
LearnEase-AI/
│
├── app.py
│   └── Main Streamlit application
│
├── orchestrate_service.py
│   └── IBM watsonx Orchestrate API connection
│
├── document_handler.py
│   └── PDF text extraction and helper functions
│
├── requirements.txt
│   └── Required Python packages
│
├── .env.example
│   └── Environment configuration template
│
├── .gitignore
│   └── Files excluded from Git tracking
│
└── README.md
    └── Project documentation
```

## Installation and Setup

Follow these steps to run the project on your computer.

### Step 1: Clone the repository

```bash
git clone https://github.com/megharm107-creator/LearnEase-AI.git
```

Move into the project folder:

```bash
cd LearnEase-AI
```

### Step 2: Create a virtual environment

```bash
python -m venv venv
```

Activate it in Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create your local `.env` file by copying the example file.

For Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure the following values:

```env
IBM_CLOUD_API_KEY=your_ibm_cloud_api_key
IBM_CLOUD_REGION_URL=https://iam.cloud.ibm.com/identity/token

ORCHESTRATE_URL=your_watsonx_orchestrate_api_url

AGENT_UUID=your_agent_uuid
```

The application reads these variables:

- `IBM_CLOUD_API_KEY` – IBM Cloud API key used for IAM authentication.
- `IBM_CLOUD_REGION_URL` – IBM IAM token endpoint. The service has a default value if this is not provided.
- `ORCHESTRATE_URL` – Base URL of the watsonx Orchestrate service.
- `AGENT_UUID` – Identifier of the deployed LearnEase AI agent.

The current Python connection code does not read `ORCHESTRATE_API_KEY`, although that variable is present in the example environment template.

**Important:** Never upload your actual `.env` file or IBM credentials to GitHub.

### Step 5: Run the application

```bash
streamlit run app.py
```

The application will open in your browser:

```text
http://localhost:8501
```

## IBM watsonx Orchestrate Integration

IBM watsonx Orchestrate is used as the AI backend for LearnEase AI.

The integration works through two main steps:

**1. IBM Cloud IAM Authentication**

The application uses the IBM Cloud API key to obtain a temporary IAM Bearer access token.

**2. AI Agent Communication**

The application sends the student's prompt to the configured watsonx Orchestrate agent using the Chat Completions API.

The agent response is then returned to the Streamlit application and displayed to the student.

The connection logic is maintained in `orchestrate_service.py`, keeping the IBM API communication separate from the main user