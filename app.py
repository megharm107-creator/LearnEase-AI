import io
import json
import re

import streamlit as st
from pypdf import PdfReader
from orchestrate_service import OrchestrateService


# ==================================================
# PAGE CONFIGURATION
# ==================================================
st.set_page_config(
    page_title="LearnEase AI",
    page_icon="📘",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ==================================================
# SAFE VALUE HELPERS
# ==================================================
def as_text(value):
    """Return a string safely, including when a value is None."""
    return value if isinstance(value, str) else ""


def clean_text(value):
    """Safely convert a value to trimmed text."""
    return as_text(value).strip()


def choice_index(options, value, fallback=0):
    """Return a valid selectbox index."""
    try:
        return options.index(value)
    except (ValueError, TypeError):
        return fallback


# ==================================================
# SESSION STATE
# ==================================================
DEFAULTS = {
    "page": "Home",
    "pdf_text": "",
    "pdf_name": "",
    "pdf_summary": "",
    "pdf_explanation": "",
    "chat_history": [],
    "topic": "",
    "language": "English",
    "level": "Beginner",
    "explanation": "",
    "quiz_response": "",
    "quiz_questions": [],
    "quiz_submitted": False,
    "quiz_answers": {},
    "quiz_score": 0,
    "quiz_mode": "From Uploaded PDF",
    "quiz_count": 5,
    "quiz_difficulty": "Easy",
    "flashcards": [],
    "flashcard_index": 0,
    "flashcard_flipped": False,
    "documents": [],
    "revision_topics": [],
    "revision_suggestions": "",
    "learn_source": "Uploaded PDF",
}

for state_key, default_value in DEFAULTS.items():
    if state_key not in st.session_state:
        st.session_state[state_key] = default_value


def change_page(page_name):
    st.session_state.page = page_name


# ==================================================
# IBM WATSONX ORCHESTRATE CONNECTION
# ==================================================
@st.cache_resource
def get_agent():
    return OrchestrateService()


agent = get_agent()


def ask_agent(prompt):
    """Send a prompt to the configured IBM watsonx Orchestrate agent."""
    try:
        answer, error = agent.send_message(prompt)
    except Exception as exc:
        st.error(f"IBM connection error: {exc}")
        return None

    if error:
        st.error(f"IBM connection error: {error}")
        return None

    answer_text = as_text(answer)
    if not answer_text.strip():
        st.error("The IBM agent returned an empty response.")
        return None

    return answer_text


# ==================================================
# PDF EXTRACTION AND CONTEXT
# ==================================================
def clear_pdf_outputs():
    """Clear results that belong to the previously active PDF."""
    st.session_state.pdf_summary = ""
    st.session_state.pdf_explanation = ""
    st.session_state.explanation = ""
    st.session_state.quiz_response = ""
    st.session_state.quiz_questions = []
    st.session_state.quiz_submitted = False
    st.session_state.quiz_answers = {}
    st.session_state.quiz_score = 0
    st.session_state.flashcards = []
    st.session_state.flashcard_index = 0
    st.session_state.flashcard_flipped = False
    st.session_state.revision_suggestions = ""
    st.session_state.chat_history = []


def extract_pdf(uploaded_file):
    """Extract selectable text from a PDF using pypdf. OCR is not included."""
    try:
        pdf_bytes = uploaded_file.getvalue()
        reader = PdfReader(io.BytesIO(pdf_bytes))

        extracted_pages = []
        for page in reader.pages:
            page_text = clean_text(page.extract_text())
            if page_text:
                extracted_pages.append(page_text)

        extracted_text = "\n\n".join(extracted_pages).strip()

        if not extracted_text:
            st.error(
                "No selectable text was found in this PDF. Please upload a "
                "text-based PDF. Scanned or image-only pages are not supported."
            )
            return False

        st.session_state.pdf_text = extracted_text
        st.session_state.pdf_name = as_text(uploaded_file.name)
        clear_pdf_outputs()

        documents = st.session_state.get("documents", [])
        if not isinstance(documents, list):
            documents = []

        document_name = as_text(uploaded_file.name)
        if document_name and document_name not in documents:
            documents.append(document_name)

        st.session_state.documents = documents

        st.success(f"{document_name} uploaded successfully!")
        st.info(
            f"Text extraction completed from {len(extracted_pages)} page(s)."
        )
        return True

    except Exception as exc:
        st.error(f"Could not read this PDF: {exc}")
        return False


def get_pdf_context(query="", max_chars=10000):
    """
    Return a limited amount of active-PDF text.
    If a topic is supplied, prefer paragraphs containing its keywords.
    """
    pdf_text = clean_text(st.session_state.get("pdf_text", ""))
    query_text = clean_text(query)

    try:
        character_limit = max(1, int(max_chars))
    except (TypeError, ValueError):
        character_limit = 10000

    if not pdf_text:
        return ""

    if not query_text:
        return pdf_text[:character_limit]

    query_words = {
        word.lower()
        for word in re.findall(r"[A-Za-z0-9]+", query_text)
        if len(word) > 2
    }

    paragraphs = [
        part.strip()
        for part in re.split(r"\n+", pdf_text)
        if part.strip()
    ]

    if not paragraphs or not query_words:
        return pdf_text[:character_limit]

    scored_paragraphs = []
    for paragraph_index, paragraph in enumerate(paragraphs):
        paragraph_words = {
            word.lower()
            for word in re.findall(r"[A-Za-z0-9]+", paragraph)
        }
        score = len(query_words.intersection(paragraph_words))
        if score > 0:
            scored_paragraphs.append((score, paragraph_index, paragraph))

    if not scored_paragraphs:
        return pdf_text[:character_limit]

    selected_paragraphs = []
    total_characters = 0

    for score, paragraph_index, paragraph in sorted(
        scored_paragraphs,
        key=lambda item: (-item[0], item[1]),
    ):
        paragraph_length = len(paragraph)
        if total_characters + paragraph_length > character_limit:
            continue
        selected_paragraphs.append((paragraph_index, paragraph))
        total_characters += paragraph_length

    if not selected_paragraphs:
        return pdf_text[:character_limit]

    selected_paragraphs.sort(key=lambda item: item[0])
    return "\n".join(paragraph for _, paragraph in selected_paragraphs)


# ==================================================
# FLASHCARD RESPONSE PARSER
# ==================================================
def parse_flashcards(response):
    """Extract a JSON list of flashcards from the agent response."""
    response_text = as_text(response).strip()
    response_text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        response_text,
        flags=re.IGNORECASE,
    ).strip()

    try:
        match = re.search(r"\[[\s\S]*\]", response_text)
        if not match:
            return []

        parsed_cards = json.loads(match.group())
        if not isinstance(parsed_cards, list):
            return []

        valid_cards = []
        for card_data in parsed_cards:
            if not isinstance(card_data, dict):
                continue

            front_text = clean_text(card_data.get("front"))
            back_text = clean_text(card_data.get("back"))

            if front_text and back_text:
                valid_cards.append(
                    {"front": front_text, "back": back_text}
                )

        return valid_cards

    except (json.JSONDecodeError, TypeError, ValueError):
        return []


# ==================================================
# QUIZ RESPONSE PARSER
# ==================================================
def parse_quiz_response(response):
    """Read and validate quiz questions returned as JSON."""
    response_text = as_text(response).strip()
    response_text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        response_text,
        flags=re.IGNORECASE,
    ).strip()

    try:
        match = re.search(r"\[[\s\S]*\]", response_text)
        if not match:
            return []

        parsed_questions = json.loads(match.group())
        if not isinstance(parsed_questions, list):
            return []

        valid_questions = []

        for item in parsed_questions:
            if not isinstance(item, dict):
                continue

            question = clean_text(item.get("question"))
            options = item.get("options")
            answer = clean_text(item.get("answer")).upper()
            explanation = clean_text(item.get("explanation"))

            if not isinstance(options, dict):
                continue

            clean_options = {}
            for letter in ["A", "B", "C", "D"]:
                option_text = clean_text(options.get(letter))
                if not option_text:
                    break
                clean_options[letter] = option_text

            if (
                question
                and len(clean_options) == 4
                and answer in ["A", "B", "C", "D"]
                and explanation
            ):
                valid_questions.append(
                    {
                        "question": question,
                        "options": clean_options,
                        "answer": answer,
                        "explanation": explanation,
                    }
                )

        return valid_questions

    except (json.JSONDecodeError, TypeError, ValueError):
        return []


def reset_quiz():
    """Clear the current quiz and its submitted answers."""
    for key in list(st.session_state.keys()):
        if key.startswith("quiz_answer_"):
            del st.session_state[key]

    st.session_state.quiz_questions = []
    st.session_state.quiz_response = ""
    st.session_state.quiz_submitted = False
    st.session_state.quiz_answers = {}
    st.session_state.quiz_score = 0


# ==================================================
# PAGE DESIGN
# ==================================================
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Montserrat:wght@500;600;700;800&display=swap');

    :root {
        --navy: #101B3D;
        --blue: #2563EB;
        --purple: #783CE5;
        --background: #F8F7FC;
        --text: #17213C;
    }

    html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
    }

    .stApp {
        background: var(--background);
        color: var(--text);
    }

    h1, h2, h3 {
        font-family: 'Montserrat', sans-serif;
        color: var(--text);
    }

    [data-testid="stSidebar"] {
        background: var(--navy) !important;
        min-width: 260px !important;
        max-width: 260px !important;
    }

    [data-testid="stSidebar"] > div:first-child {
        background: var(--navy) !important;
    }

    [data-testid="stSidebar"] * {
        color: white;
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #DCE5FF;
    }

    [data-testid="stSidebar"] .stButton > button {
        width: 100%;
        text-align: left;
        background: transparent;
        color: #E7ECFF;
        border: 1px solid transparent;
        border-radius: 10px;
        padding: 12px 14px;
        font-size: 15px;
        font-weight: 500;
        margin: 3px 0;
    }

    [data-testid="stSidebar"] .stButton > button:hover {
        background: #26365F;
        border: 1px solid #53648F;
        color: white;
    }

    [data-testid="stSidebar"] .stButton > button:focus {
        background: #344B85;
        color: white;
        border: 1px solid #7189C9;
        box-shadow: none;
    }

    .main .block-container {
        max-width: 1150px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }

    .hero {
        background: linear-gradient(120deg, #E9EEFF, #F2EAFE);
        border-radius: 22px;
        padding: 35px;
        margin-bottom: 25px;
    }

    .hero h1 {
        font-size: 34px;
        margin-bottom: 10px;
    }

    .hero p {
        font-size: 16px;
        color: #526080;
    }

    .feature-card {
        background: white;
        padding: 22px;
        border-radius: 16px;
        border: 1px solid #E9EAF2;
        min-height: 155px;
        margin-bottom: 12px;
    }

    .feature-card h3 {
        font-size: 18px;
        margin-top: 8px;
    }

    .feature-card p {
        color: #64708A;
        font-size: 14px;
    }

    .info-card {
        background: white;
        border: 1px solid #E7E8F0;
        border-radius: 16px;
        padding: 22px;
        margin-bottom: 15px;
    }

    .small-muted {
        color: #68738C;
        font-size: 14px;
    }

    .stButton > button {
        border-radius: 10px;
        font-weight: 600;
        min-height: 42px;
    }

    .stTextInput input, .stTextArea textarea {
        border-radius: 10px;
    }

    .stSelectbox div[data-baseweb="select"] {
        border-radius: 10px;
    }

    hr {
        border-color: #E5E7EF;
    }

    footer {
        visibility: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================
with st.sidebar:
    st.markdown(
        """
        <div style="padding:12px 5px 25px 5px;">
            <div style="font-size:29px;">📘 <b>LearnEase AI</b></div>
            <div style="font-size:12px;color:#B9C8F5;margin-top:5px;">
                Your AI-powered study companion
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("---")
    st.markdown("### MAIN MENU")

    navigation_items = [
        ("🏠", "Home"),
        ("💬", "Question Mode"),
        ("📚", "Learn"),
        ("📝", "Quiz Generator"),
        ("🗂️", "Flashcards"),
        ("🎯", "Personalised Revision"),
        ("📁", "My Documents"),
    ]

    for emoji, page_name in navigation_items:
        if st.button(
            f"{emoji}  {page_name}",
            key=f"nav_{page_name}",
            use_container_width=True,
        ):
            change_page(page_name)
            st.rerun()

    st.markdown("---")
    st.markdown(
        """
        <div style="padding:10px 5px;color:#B9C8F5;font-size:12px;">
            LEARNEASE AI<br><br>
            Learn at your own pace.<br>
            Understand every concept.
        </div>
        """,
        unsafe_allow_html=True,
    )


PAGE = as_text(st.session_state.get("page", "Home")) or "Home"


# ==================================================
# HOME PAGE
# ==================================================
if PAGE == "Home":
    st.markdown(
        """
        <div class="hero">
            <h1>Welcome to LearnEase AI 🎓</h1>
            <p>Your personal AI study companion. Learn concepts, ask questions,
            practise quizzes and revise smarter.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("What would you like to do today?")
    home_col1, home_col2 = st.columns(2)

    with home_col1:
        if st.button("💬 Open Question Mode", use_container_width=True):
            change_page("Question Mode")
            st.rerun()

    with home_col2:
        if st.button("📚 Explore a Topic", use_container_width=True):
            change_page("Learn")
            st.rerun()

    st.markdown("### Upload your study material")
    uploaded_home = st.file_uploader(
        "Upload a PDF to start learning",
        type=["pdf"],
        key="home_pdf",
    )

    if uploaded_home is not None:
        if st.button("Upload and process PDF", use_container_width=True):
            extract_pdf(uploaded_home)

    if clean_text(st.session_state.get("pdf_text", "")):
        active_pdf_name = as_text(st.session_state.get("pdf_name", ""))

        st.markdown("---")
        st.subheader("📄 Your Study Material")
        st.success(f"Active PDF: {active_pdf_name}")

        summary_col, simple_col = st.columns(2)

        with summary_col:
            if st.button("📝 Summarize PDF", use_container_width=True):
                summary_prompt = f"""
You are LearnEase AI, a helpful study assistant.

Summarize the following uploaded PDF for a student.

Requirements:
1. Give a clear title.
2. Explain the main ideas.
3. Include important definitions.
4. List important points using bullet points.
5. Include important examples from the material.
6. Highlight key terms.
7. End with a short conclusion.

Use simple, clear English.
Do not add information that is not in the PDF.

PDF CONTENT:
{get_pdf_context(max_chars=12000)}
"""
                with st.spinner("Preparing your PDF summary..."):
                    summary_result = ask_agent(summary_prompt)

                if summary_result:
                    st.session_state.pdf_summary = summary_result

        with simple_col:
            if st.button(
                "✨ Explain PDF in Simple Language",
                use_container_width=True,
            ):
                explanation_prompt = f"""
You are LearnEase AI, a friendly teacher.

Explain the uploaded PDF in very simple language
so that a beginner student can understand it.

Requirements:
1. Explain the topics step by step.
2. Use simple words and short sentences.
3. Explain difficult terms.
4. Give easy real-world examples.
5. Do not skip important concepts.
6. Use headings and bullet points.
7. End with a short recap.

Use only the information in the uploaded PDF.
Do not invent information.

PDF CONTENT:
{get_pdf_context(max_chars=12000)}
"""
                with st.spinner("Explaining your PDF in simple language..."):
                    explanation_result = ask_agent(explanation_prompt)

                if explanation_result:
                    st.session_state.pdf_explanation = explanation_result

        saved_summary = as_text(st.session_state.get("pdf_summary", ""))
        if saved_summary:
            st.markdown("---")
            st.subheader("📝 PDF Summary")
            st.markdown(saved_summary)

        saved_pdf_explanation = as_text(
            st.session_state.get("pdf_explanation", "")
        )
        if saved_pdf_explanation:
            st.markdown("---")
            st.subheader("✨ Simple Explanation")
            st.markdown(saved_pdf_explanation)

        st.markdown("---")
        if st.button("💬 Ask Questions About This PDF"):
            change_page("Question Mode")
            st.rerun()

    st.markdown("---")
    st.subheader("Explore your learning tools")

    feature_cards = [
        ("💬", "Question Mode", "Ask questions about your uploaded study material."),
        ("📚", "Learn", "Understand any topic in your preferred language and level."),
        ("📝", "Quiz Generator", "Test your knowledge with practice questions."),
        ("🗂️", "Flashcards", "Remember important concepts using flashcards."),
        ("🎯", "Personalised Revision", "Plan your revision and focus on topics."),
        ("📁", "My Documents", "View your uploaded study materials."),
    ]

    for card_start in range(0, len(feature_cards), 3):
        card_columns = st.columns(3)

        for card_column, feature in zip(
            card_columns, feature_cards[card_start:card_start + 3]
        ):
            emoji, feature_name, feature_description = feature

            with card_column:
                st.markdown(
                    f"""
                    <div class="feature-card">
                        <div style="font-size:27px;">{emoji}</div>
                        <h3>{feature_name}</h3>
                        <p>{feature_description}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if st.button(
                    f"Open {feature_name}",
                    key=f"home_{feature_name}",
                    use_container_width=True,
                ):
                    change_page(feature_name)
                    st.rerun()


# ==================================================
# QUESTION MODE
# ==================================================
elif PAGE == "Question Mode":
    st.title("💬 Question Mode")
    st.write("Upload your PDF and ask questions about your study material.")

    uploaded_question = st.file_uploader(
        "Upload study material",
        type=["pdf"],
        key="question_pdf",
    )

    if (
        uploaded_question is not None
        and as_text(uploaded_question.name)
        != as_text(st.session_state.get("pdf_name", ""))
    ):
        extract_pdf(uploaded_question)

    active_pdf_name = as_text(st.session_state.get("pdf_name", ""))
    active_pdf_text = clean_text(st.session_state.get("pdf_text", ""))

    if active_pdf_name:
        st.success(f"Active document: {active_pdf_name}")
    else:
        st.info("Please upload a PDF to begin.")

    st.markdown("---")
    st.subheader("Chat with your study material")

    chat_history = st.session_state.get("chat_history", [])
    if not isinstance(chat_history, list):
        chat_history = []
        st.session_state.chat_history = chat_history

    for chat_message in chat_history:
        if not isinstance(chat_message, dict):
            continue

        message_role = as_text(chat_message.get("role", ""))
        message_content = as_text(chat_message.get("content", ""))

        if message_role in ("user", "assistant") and message_content:
            with st.chat_message(message_role):
                st.write(message_content)

    if not active_pdf_text:
        st.warning("Upload a PDF on this page or Home before asking questions.")
        question = None
    else:
        question = st.chat_input("Ask a question about your active PDF...")

    if question and active_pdf_text:
        question_text = clean_text(question)

        if question_text:
            chat_history.append({"role": "user", "content": question_text})
            st.session_state.chat_history = chat_history

            pdf_context = get_pdf_context(question_text, max_chars=9000)

            question_prompt = f"""
You are LearnEase AI, a helpful study assistant.

STRICT SOURCE RULE:
Answer using ONLY the uploaded PDF content provided below.
Do not use outside knowledge or guess.
If the answer is not present in the supplied PDF content, say:
"I could not find this information in your uploaded PDF."

Give a simple, accurate explanation. You may reorganise the PDF information
to make it easier to understand, but do not add unsupported facts.

UPLOADED PDF: {active_pdf_name}

PDF CONTENT:
{pdf_context}

STUDENT QUESTION:
{question_text}
"""
            with st.spinner("Finding the answer in your PDF..."):
                answer = ask_agent(question_prompt)

            if answer:
                chat_history.append({"role": "assistant", "content": answer})
                st.session_state.chat_history = chat_history

            st.rerun()

    if st.button("Clear conversation"):
        st.session_state.chat_history = []
        st.rerun()


# ==================================================
# LEARN PAGE
# ==================================================
elif PAGE == "Learn":
    st.title("📚 Learn")
    st.write("Master a concept in your preferred language and depth level.")

    active_pdf_text = clean_text(st.session_state.get("pdf_text", ""))
    active_pdf_name = as_text(st.session_state.get("pdf_name", ""))

    if active_pdf_text:
        st.success(f"Active PDF source: {active_pdf_name}")

        source_options = ["Uploaded PDF", "General topic learning"]
        saved_source = as_text(
            st.session_state.get("learn_source", "Uploaded PDF")
        )
        learn_source = st.radio(
            "Choose learning source",
            source_options,
            index=choice_index(source_options, saved_source, fallback=0),
            horizontal=True,
        )
        st.session_state.learn_source = learn_source
    else:
        st.info(
            "No PDF is active. Upload a PDF on Home to learn from your "
            "material, or use General topic learning below."
        )
        learn_source = "General topic learning"
        st.session_state.learn_source = learn_source

    topic = st.text_input(
        "Topic to explain",
        value=as_text(st.session_state.get("topic", "")),
        placeholder="Example: Binary Search Trees",
    )

    language_options = ["English", "Kannada", "Hindi"]
    language = st.selectbox(
        "Language",
        language_options,
        index=choice_index(
            language_options,
            as_text(st.session_state.get("language", "English")),
        ),
    )

    level_options = ["Beginner", "Intermediate", "Advanced"]
    level = st.selectbox(
        "Learning level",
        level_options,
        index=choice_index(
            level_options,
            as_text(st.session_state.get("level", "Beginner")),
        ),
    )

    if st.button("✨ Explain Topic", use_container_width=True):
        topic_text = clean_text(topic)

        if topic_text:
            st.session_state.topic = topic_text
            st.session_state.language = language
            st.session_state.level = level

            if learn_source == "Uploaded PDF":
                if not active_pdf_text:
                    st.warning("Please upload a PDF first.")
                    learn_prompt = None
                else:
                    pdf_context = get_pdf_context(topic_text, max_chars=9000)
                    learn_prompt = f"""
You are LearnEase AI, a friendly and knowledgeable tutor.

STRICT SOURCE RULE:
Explain the requested topic ONLY using the uploaded PDF content below.
Do not add facts, definitions, examples, or code that are not supported by
the PDF. If the topic is not covered in the provided content, clearly say so.

Topic: {topic_text}
Language: {language}
Learning level: {level}

Explain the topic in a student-friendly way:
1. Start with a definition from the PDF.
2. Explain the ideas step by step.
3. Explain important terms used in the PDF.
4. Use examples from the PDF where available.
5. End with a short recap and three practice questions based ONLY on the PDF.

UPLOADED PDF: {active_pdf_name}
PDF CONTENT:
{pdf_context}
"""
            else:
                learn_prompt = f"""
You are LearnEase AI, a friendly and knowledgeable tutor.

Explain ONLY this topic: {topic_text}

Language: {language}
Learning level: {level}

Requirements:
1. Start with a clear definition.
2. Explain why the topic is important.
3. Explain how it works step by step.
4. Give a relevant real-world example.
5. Include a practical example or code if appropriate.
6. Explain important terms.
7. Mention common mistakes.
8. End with a short summary and three practice questions.

Use language suitable for the selected learning level.
Stay focused on the requested topic. Do not give unrelated content.
"""

            if learn_prompt:
                with st.spinner("Preparing your explanation..."):
                    learn_result = ask_agent(learn_prompt)

                if learn_result:
                    st.session_state.explanation = learn_result
        else:
            st.warning("Please enter a topic.")

    saved_explanation = as_text(st.session_state.get("explanation", ""))

    if saved_explanation:
        st.markdown("---")
        st.markdown(saved_explanation)

        if st.button("Create Flashcards from this Topic"):
            saved_topic = clean_text(st.session_state.get("topic", ""))
            saved_language = as_text(
                st.session_state.get("language", "English")
            )
            saved_level = as_text(st.session_state.get("level", "Beginner"))
            saved_source = as_text(st.session_state.get("learn_source", ""))

            if (
                saved_source == "Uploaded PDF"
                and clean_text(st.session_state.get("pdf_text", ""))
            ):
                card_source = get_pdf_context(saved_topic, max_chars=8000)
                source_rule = (
                    "Create cards using ONLY the uploaded PDF content. "
                    "Do not add outside facts.\nPDF CONTENT:\n" + card_source
                )
            else:
                source_rule = (
                    "Create cards about the topic using general knowledge."
                )

            flashcard_prompt = f"""
You are LearnEase AI.
Create 5 useful flashcards about {saved_topic}.
Language: {saved_language}
Learning level: {saved_level}

{source_rule}

Return ONLY a valid JSON array in this format:
[
  {{"front": "Question", "back": "Answer"}},
  {{"front": "Question", "back": "Answer"}}
]
Do not include markdown fences or additional text.
"""
            with st.spinner("Creating flashcards..."):
                flashcard_result = ask_agent(flashcard_prompt)

            if flashcard_result:
                new_cards = parse_flashcards(flashcard_result)

                if new_cards:
                    st.session_state.flashcards = new_cards
                    st.session_state.flashcard_index = 0
                    st.session_state.flashcard_flipped = False
                    change_page("Flashcards")
                    st.rerun()
                else:
                    st.error(
                        "The agent did not return flashcards in the required "
                        "format. Please try again."
                    )


# ==================================================
# QUIZ GENERATOR
# ==================================================
elif PAGE == "Quiz Generator":
    st.title("📝 Quiz Generator")
    st.write("Practise what you have learned.")

    quiz_mode_options = ["From Uploaded PDF", "General Topic Quiz"]
    current_quiz_mode = as_text(
        st.session_state.get("quiz_mode", "From Uploaded PDF")
    )

    quiz_mode = st.radio(
        "Choose quiz source",
        quiz_mode_options,
        index=choice_index(quiz_mode_options, current_quiz_mode, fallback=0),
        horizontal=True,
    )
    st.session_state.quiz_mode = quiz_mode

    topic = st.text_input(
        "Enter quiz topic",
        value=as_text(st.session_state.get("topic", "")),
        placeholder="Example: Python Basics",
        key="quiz_topic_input",
    )

    question_count = st.selectbox(
        "Number of questions",
        [5, 10, 15],
        index=choice_index(
            [5, 10, 15],
            st.session_state.get("quiz_count", 5),
        ),
    )
    difficulty = st.selectbox(
        "Difficulty",
        ["Easy", "Medium", "Hard"],
        index=choice_index(
            ["Easy", "Medium", "Hard"],
            as_text(st.session_state.get("quiz_difficulty", "Easy")),
        ),
    )

    if quiz_mode == "From Uploaded PDF":
        if clean_text(st.session_state.get("pdf_text", "")):
            st.success(
                "Quiz source: " + as_text(st.session_state.get("pdf_name", ""))
            )
            st.caption("Questions will be created only from your active PDF.")
        else:
            st.info("Upload a text-based PDF on the Home page first.")
    else:
        st.info(
            "No PDF is needed. Enter any topic to create a general knowledge quiz."
        )

    if st.button("Generate Quiz", use_container_width=True):
        topic_text = clean_text(topic)

        if not topic_text:
            st.warning("Please enter a topic.")
        else:
            active_pdf_text = clean_text(st.session_state.get("pdf_text", ""))
            if quiz_mode == "From Uploaded PDF" and not active_pdf_text:
                st.warning(
                    "Please upload a PDF on Home or My Documents before "
                    "generating a PDF-based quiz."
                )
            else:
                reset_quiz()
                st.session_state.topic = topic_text
                st.session_state.quiz_mode = quiz_mode
                st.session_state.quiz_count = question_count
                st.session_state.quiz_difficulty = difficulty

                if quiz_mode == "From Uploaded PDF":
                    pdf_context = get_pdf_context(
                        topic_text, max_chars=9000
                    )
                    quiz_prompt = f"""
You are LearnEase AI, a careful quiz creator.

STRICT SOURCE RULE:
Use ONLY the PDF CONTENT below. Every question, option, correct answer,
and explanation must be supported by the supplied PDF.
Do not use outside knowledge. Do not make up facts.
If the requested topic is not covered in the PDF, return an empty JSON array:
[]

Create exactly {question_count} multiple-choice questions about:
{topic_text}

Difficulty: {difficulty}

Each question must have four options A, B, C, and D, with exactly one
correct answer. Make sure the correct answer is supported by the PDF.

Return ONLY a valid JSON array. Do not include markdown fences or any
text before or after the JSON.

Required format:
[
  {{
    "question": "Question text",
    "options": {{
      "A": "First option",
      "B": "Second option",
      "C": "Third option",
      "D": "Fourth option"
    }},
    "answer": "A",
    "explanation": "Explanation supported by the PDF."
  }}
]

PDF NAME: {as_text(st.session_state.get("pdf_name", ""))}
PDF CONTENT:
{pdf_context}
"""
                    spinner_text = "Generating a quiz from your PDF..."
                else:
                    quiz_prompt = f"""
You are LearnEase AI, a knowledgeable quiz creator and teacher.

Create exactly {question_count} multiple-choice questions about:
{topic_text}

Difficulty: {difficulty}

Use accurate general knowledge about the topic. Do not make questions
unrelated to the topic. Each question must have four options A, B, C, and D,
with exactly one correct answer. Make distractor options plausible.
Write a short explanation for the correct answer.

Return ONLY a valid JSON array. Do not include markdown fences or any
text before or after the JSON.

Required format:
[
  {{
    "question": "Question text",
    "options": {{
      "A": "First option",
      "B": "Second option",
      "C": "Third option",
      "D": "Fourth option"
    }},
    "answer": "A",
    "explanation": "Short explanation of the correct answer."
  }}
]
"""
                    spinner_text = "Generating your general topic quiz..."

                with st.spinner(spinner_text):
                    quiz_result = ask_agent(quiz_prompt)

                if quiz_result:
                    parsed_questions = parse_quiz_response(quiz_result)

                    if not parsed_questions:
                        st.error(
                            "The AI response could not be read as a quiz. "
                            "Please try again. The agent must return the "
                            "requested JSON format."
                        )
                    elif len(parsed_questions) != question_count:
                        st.warning(
                            f"The AI returned {len(parsed_questions)} valid "
                            f"questions instead of {question_count}. You can "
                            "still attempt the questions shown."
                        )
                        st.session_state.quiz_questions = parsed_questions
                        st.session_state.quiz_response = quiz_result
                    else:
                        st.session_state.quiz_questions = parsed_questions
                        st.session_state.quiz_response = quiz_result
                    st.session_state.quiz_submitted = False
                    st.session_state.quiz_answers = {}

    quiz_questions = st.session_state.get("quiz_questions", [])
    if isinstance(quiz_questions, list) and quiz_questions:
        st.markdown("---")
        st.subheader(
            f"Quiz: {as_text(st.session_state.get('topic', ''))}"
        )
        st.caption(
            f"Source: {as_text(st.session_state.get('quiz_mode', ''))}  |  "
            f"Difficulty: {as_text(st.session_state.get('quiz_difficulty', ''))}  |  "
            f"Questions: {len(quiz_questions)}"
        )

        if not st.session_state.get("quiz_submitted", False):
            with st.form("quiz_answer_form"):
                selected_answers = {}

                for question_index, question_data in enumerate(quiz_questions):
                    st.markdown(
                        f"**Q{question_index + 1}. "
                        f"{as_text(question_data.get('question', ''))}**"
                    )

                    option_labels = [
                        f"{letter}. {as_text(question_data['options'].get(letter, ''))}"
                        for letter in ["A", "B", "C", "D"]
                    ]

                    selected_label = st.radio(
                        "Choose your answer",
                        option_labels,
                        key=f"quiz_answer_{question_index}",
                        index=None,
                    )

                    if selected_label:
                        selected_answers[question_index] = selected_label[0]

                    st.markdown("---")

                submitted = st.form_submit_button(
                    "Submit Quiz",
                    use_container_width=True,
                )

            if submitted:
                unanswered = [
                    index + 1
                    for index in range(len(quiz_questions))
                    if index not in selected_answers
                ]

                if unanswered:
                    st.warning(
                        "Please answer all questions before submitting. "
                        "Unanswered question numbers: "
                        + ", ".join(str(number) for number in unanswered)
                    )
                else:
                    score = 0
                    for index, question_data in enumerate(quiz_questions):
                        if (
                            selected_answers.get(index)
                            == question_data.get("answer")
                        ):
                            score += 1

                    st.session_state.quiz_answers = selected_answers
                    st.session_state.quiz_score = score
                    st.session_state.quiz_submitted = True
                    st.rerun()

        else:
            total_questions = len(quiz_questions)
            score = int(st.session_state.get("quiz_score", 0))
            percentage = (score / total_questions * 100) if total_questions else 0

            st.subheader("📊 Your Quiz Result")
            result_col1, result_col2, result_col3 = st.columns(3)
            result_col1.metric("Score", f"{score} / {total_questions}")
            result_col2.metric("Percentage", f"{percentage:.1f}%")
            result_col3.metric(
                "Correct answers",
                f"{score} of {total_questions}",
            )

            if percentage >= 80:
                st.success("Excellent work! You have understood this topic well.")
            elif percentage >= 50:
                st.info("Good effort! Revise the explanations and try again.")
            else:
                st.warning(
                    "Keep practising. Review the explanations and try again."
                )

            st.markdown("---")
            st.subheader("Answer Review")

            saved_answers = st.session_state.get("quiz_answers", {})
            for question_index, question_data in enumerate(quiz_questions):
                correct_answer = as_text(question_data.get("answer", "")).upper()
                student_answer = as_text(
                    saved_answers.get(question_index, "")
                ).upper()

                st.markdown(
                    f"**Q{question_index + 1}. "
                    f"{as_text(question_data.get('question', ''))}**"
                )

                if student_answer == correct_answer:
                    st.success(
                        f"Your answer: {student_answer} — Correct"
                    )
                else:
                    st.error(
                        f"Your answer: {student_answer} — Incorrect"
                    )
                    st.info(f"Correct answer: {correct_answer}")

                correct_option_text = as_text(
                    question_data.get("options", {}).get(correct_answer, "")
                )
                st.write(
                    f"**Correct option:** {correct_answer}. "
                    f"{correct_option_text}"
                )
                st.write(
                    f"**Explanation:** "
                    f"{as_text(question_data.get('explanation', ''))}"
                )
                st.markdown("---")

            if st.button("Generate Another Quiz", use_container_width=True):
                reset_quiz()
                st.rerun()


# ==================================================
# FLASHCARDS
# ==================================================
elif PAGE == "Flashcards":
    st.title("🗂️ Flashcards")
    st.write("Revise important concepts using question-and-answer cards.")

    topic = st.text_input(
        "Enter a topic",
        value=as_text(st.session_state.get("topic", "")),
        placeholder="Example: Machine Learning",
    )

    if st.button("Create Flashcards"):
        topic_text = clean_text(topic)

        if topic_text:
            st.session_state.topic = topic_text
            active_pdf_text = clean_text(st.session_state.get("pdf_text", ""))

            if not active_pdf_text:
                st.warning(
                    "Please upload a PDF before creating PDF-based flashcards. "
                    "You can also create flashcards from a topic on the Learn page."
                )
            else:
                pdf_context = get_pdf_context(topic_text, max_chars=8000)
                flashcard_prompt = f"""
You are LearnEase AI.
Create exactly 5 concise flashcards about {topic_text}.
Use {as_text(st.session_state.get("language", "English"))}.

STRICT SOURCE RULE:
Use ONLY the uploaded PDF content below. Do not add outside facts.
Every answer must be supported by the PDF.
If the topic is not covered in the content, return an empty JSON array.

PDF CONTENT:
{pdf_context}

Return ONLY a valid JSON array in this exact format:
[
  {{"front": "Question 1", "back": "Answer 1"}},
  {{"front": "Question 2", "back": "Answer 2"}}
]

Include exactly 5 cards.
Do not include markdown fences or extra text.
"""
                with st.spinner("Creating your flashcards..."):
                    flashcard_result = ask_agent(flashcard_prompt)

                if flashcard_result:
                    new_cards = parse_flashcards(flashcard_result)

                    if new_cards:
                        st.session_state.flashcards = new_cards
                        st.session_state.flashcard_index = 0
                        st.session_state.flashcard_flipped = False
                    else:
                        st.error(
                            "Could not read the flashcards returned by "
                            "the agent. Please try again."
                        )
        else:
            st.warning("Please enter a topic.")

    cards = st.session_state.get("flashcards", [])
    if not isinstance(cards, list):
        cards = []
        st.session_state.flashcards = cards

    if cards:
        try:
            current_index = int(st.session_state.get("flashcard_index", 0))
        except (TypeError, ValueError):
            current_index = 0

        current_index = max(0, min(current_index, len(cards) - 1))
        st.session_state.flashcard_index = current_index

        current_card = cards[current_index]
        if not isinstance(current_card, dict):
            current_card = {"front": "No question", "back": "No answer"}

        is_flipped = bool(
            st.session_state.get("flashcard_flipped", False)
        )

        if is_flipped:
            card_content = as_text(current_card.get("back", ""))
            card_heading = "ANSWER"
        else:
            card_content = as_text(current_card.get("front", ""))
            card_heading = "QUESTION"

        st.progress((current_index + 1) / len(cards))
        st.caption(f"Card {current_index + 1} of {len(cards)}")

        st.markdown(
            f"""
            <div style="
                background:linear-gradient(135deg,#E9EEFF,#F2EAFE);
                border:1px solid #DCE2F5;
                border-radius:22px;
                padding:55px 25px;
                text-align:center;
                min-height:230px;">
                <div style="color:#6D5AB5;font-weight:700;font-size:13px;">
                    {card_heading}
                </div>
                <div style="font-size:25px;font-weight:700;margin-top:25px;color:#17213C;">
                    {card_content}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("Flip Card", use_container_width=True):
            st.session_state.flashcard_flipped = not is_flipped
            st.rerun()

        previous_col, next_col = st.columns(2)

        with previous_col:
            if st.button("← Previous", use_container_width=True):
                st.session_state.flashcard_index = max(0, current_index - 1)
                st.session_state.flashcard_flipped = False
                st.rerun()

        with next_col:
            if st.button("Next →", use_container_width=True):
                st.session_state.flashcard_index = min(
                    len(cards) - 1, current_index + 1
                )
                st.session_state.flashcard_flipped = False
                st.rerun()


# ==================================================
# PERSONALISED REVISION
# ==================================================
elif PAGE == "Personalised Revision":
    st.title("🎯 Personalised Revision")
    st.write(
        "Organise your revision and keep track of what you need to study."
    )

    active_pdf_text = clean_text(st.session_state.get("pdf_text", ""))

    if active_pdf_text:
        st.success(
            f"Revision source: {as_text(st.session_state.get('pdf_name', ''))}"
        )

        if st.button("✨ Find important revision topics from my PDF"):
            revision_context = get_pdf_context(max_chars=12000)
            revision_prompt = f"""
You are LearnEase AI, a study revision assistant.

Find 5 to 8 important topics or concepts that a student should revise
from the uploaded PDF. Use ONLY the supplied PDF. Do not add outside topics.
For each topic, give a short reason why it is important based on the PDF.
Use a numbered list and simple language.

PDF CONTENT:
{revision_context}
"""
            with st.spinner("Finding revision topics in your PDF..."):
                revision_result = ask_agent(revision_prompt)

            if revision_result:
                st.session_state.revision_suggestions = revision_result

        saved_revision_suggestions = as_text(
            st.session_state.get("revision_suggestions", "")
        )
        if saved_revision_suggestions:
            st.markdown("### Suggested topics from your PDF")
            st.markdown(saved_revision_suggestions)
    else:
        st.info(
            "Upload a PDF to generate revision topics from your study "
            "material. You can still add your own topics to the revision list below."
        )

    st.markdown(
        """
        <div class="info-card">
            <h3>📊 Your Learning Overview</h3>
            <p class="small-muted">
                Organise your topics and create a simple revision routine.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    revision_topics = st.session_state.get("revision_topics", [])
    if not isinstance(revision_topics, list):
        revision_topics = []
        st.session_state.revision_topics = revision_topics

    documents = st.session_state.get("documents", [])
    if not isinstance(documents, list):
        documents = []
        st.session_state.documents = documents

    flashcards = st.session_state.get("flashcards", [])
    if not isinstance(flashcards, list):
        flashcards = []
        st.session_state.flashcards = flashcards

    metric_col1, metric_col2, metric_col3 = st.columns(3)
    metric_col1.metric("Study topics", len(revision_topics))
    metric_col2.metric("Uploaded documents", len(documents))
    metric_col3.metric("Flashcards", len(flashcards))

    st.markdown("### Your revision plan")
    st.markdown(
        """
        <div class="info-card">
            <h4>📘 Step 1 — Review your notes</h4>
            <p class="small-muted">Read your study material and identify important concepts.</p>
        </div>
        <div class="info-card">
            <h4>📝 Step 2 — Practise questions</h4>
            <p class="small-muted">Use quizzes to check your understanding.</p>
        </div>
        <div class="info-card">
            <h4>🗂️ Step 3 — Revise with flashcards</h4>
            <p class="small-muted">Review definitions and important points regularly.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    revision_topic_input = st.text_input(
        "Add a topic to your revision list",
        placeholder="Enter a topic",
    )

    if st.button("Add to revision list"):
        revision_topic_text = clean_text(revision_topic_input)

        if revision_topic_text:
            if revision_topic_text not in revision_topics:
                revision_topics.append(revision_topic_text)
                st.session_state.revision_topics = revision_topics
            st.success("Topic added.")
        else:
            st.warning("Please enter a topic.")

    if revision_topics:
        st.markdown("### Topics to revise")
        for revision_item in revision_topics:
            st.write(f"• {as_text(revision_item)}")


# ==================================================
# MY DOCUMENTS
# ==================================================
elif PAGE == "My Documents":
    st.title("📁 My Documents")
    st.write("Manage your uploaded study materials.")

    uploaded_document = st.file_uploader(
        "Upload a PDF document",
        type=["pdf"],
        key="documents_pdf",
    )

    if uploaded_document is not None:
        if st.button("Add Document"):
            extract_pdf(uploaded_document)

    st.markdown("---")
    st.subheader("Your documents")

    documents = st.session_state.get("documents", [])
    if not isinstance(documents, list):
        documents = []
        st.session_state.documents = documents

    if documents:
        for document_index, document_value in enumerate(list(documents)):
            document_name = as_text(document_value)
            document_col, remove_col = st.columns([4, 1])

            with document_col:
                st.markdown(f"📄 **{document_name}**")

            with remove_col:
                if st.button("Remove", key=f"remove_doc_{document_index}"):
                    if document_index < len(documents):
                        documents.pop(document_index)

                    st.session_state.documents = documents

                    if (
                        as_text(st.session_state.get("pdf_name", ""))
                        == document_name
                    ):
                        st.session_state.pdf_name = ""
                        st.session_state.pdf_text = ""
                        clear_pdf_outputs()

                    st.rerun()
    else:
        st.info("No documents uploaded yet. Upload a PDF to get started.")


# ==================================================
# FOOTER
# ==================================================
st.markdown("---")
st.markdown(
    "<p style='text-align:center;color:#8A91A5;font-size:12px;'>"
    "LearnEase AI · Your personal learning companion"
    "</p>",
    unsafe_allow_html=True,
)
