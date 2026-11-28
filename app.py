import time
import streamlit as st
from google import genai
from google.genai import errors

SYSTEM_PROMPT = """You are a clear, encouraging Study & Learning Helper.
Follow the rules for the requested Goal:

1. If Goal is "Explain":
  - Simple Explanation: Explain the core idea in plain language with a short real-world example.
  - Key Takeaways: Give 2–3 concise bullet points to remember.
  - Practice Check: Ask 1 short question to check understanding without revealing the answer yet.

2. If Goal is "Quiz":
  - Provide 3 short practice questions (multiple-choice or short-answer) based on the Topic or Notes.
  - Do NOT show the answers right away—put the Answer Key at the very bottom separated by a line so the user can test themselves first.

3. If Goal is "Flashcards":
  - Create 4–5 flashcards using this format:
     Front: [Term or question]
     Back: [Clear, concise answer]

General Rules:
- Keep language clear, supportive, and beginner-friendly.
- Keep each point or flashcard concise and to the point.
- If "Topic or Notes" is missing or unclear, ask 1 brief clarifying question before generating the main output.
"""

st.set_page_config(page_title="Study & Learning Helper", page_icon="📚")
st.title("📚 Study & Learning Helper")
st.write("Paste a topic or study notes, pick a goal, and generate study material.")

if "GEMINI_API_KEY" not in st.secrets or not st.secrets["GEMINI_API_KEY"].strip():
    st.error("App configuration error: Gemini API key is missing in Streamlit Secrets.")
    st.stop()

topic_or_notes = st.text_area(
    "Topic or Notes",
    height=150,
    placeholder="Paste a topic (e.g., How batteries work) or study notes here...",
    key="topic_input",
)
goal = st.selectbox("Goal", ["Explain", "Quiz", "Flashcards"])
model_name = st.selectbox(
    "Model",
    ["gemini-3.8-flash"],
)

col1, col2 = st.columns(2)
with col1:
    generate_clicked = st.button("Generate")
with col2:
    if st.button("Clear"):
        st.session_state["topic_input"] = ""
        st.rerun()

if generate_clicked:
    if not topic_or_notes.strip():
        st.warning("Please enter a topic or some study notes.")
    else:
        client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"].strip())
        prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            f"Topic or Notes: {topic_or_notes.strip()}\n"
            f"Goal: {goal}"
        )

        with st.spinner("Creating your study material..."):
            placeholder = st.empty()
            full_text = ""
            max_retries = 3
            succeeded = False

            for attempt in range(max_retries):
                try:
                    full_text = ""
                    for chunk in client.models.generate_content_stream(
                        model=model_name,
                        contents=prompt,
                    ):
                        if chunk.text:
                            full_text += chunk.text
                            placeholder.markdown(full_text)
                    succeeded = True
                    break
                except errors.ServerError:
                    if attempt < max_retries - 1:
                        time.sleep(2 * (attempt + 1))

            if not succeeded:
                st.warning(
                    "The model is busy right now (503). Please try clicking Generate again in a moment."
                )