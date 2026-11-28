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
- If "Topic or Notes" is missing or unclear, ask 1 brief clarifying question before generating the main output.
"""


def generate_study_material(
    api_key: str,
    topic_or_notes: str,
    goal: str = "Explain",
    model: str = "gemini-3.8-flash",
    max_retries: int = 2,
) -> str:
    if not api_key or not api_key.strip():
        raise ValueError("Please provide a valid Gemini API key.")
    if not topic_or_notes or not topic_or_notes.strip():
        raise ValueError("Please provide a topic or study notes.")

    client = genai.Client(api_key=api_key.strip())
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"Topic or Notes: {topic_or_notes.strip()}\n"
        f"Goal: {goal}"
    )

    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
            )
            return response.text
        except errors.ServerError:
            if attempt < max_retries - 1:
                time.sleep(2)
            else:
                return "The model is busy right now (503). Please try clicking Generate again in a moment."


st.set_page_config(page_title="Study & Learning Helper", page_icon="📚")
st.title("📚 Study & Learning Helper")
st.write("Paste a topic or study notes, pick a goal, and generate study material.")

api_key = st.text_input("Gemini API Key", type="password")
topic_or_notes = st.text_area(
    "Topic or Notes",
    height=150,
    placeholder="Paste a topic (e.g., How batteries work) or study notes here...",
)
goal = st.selectbox("Goal", ["Explain", "Quiz", "Flashcards"])

if st.button("Generate"):
    if not api_key.strip():
        st.warning("Please enter your Gemini API key first.")
    elif not topic_or_notes.strip():
        st.warning("Please enter a topic or some study notes.")
    else:
        with st.spinner("Creating your study material..."):
            output = generate_study_material(
                api_key=api_key,
                topic_or_notes=topic_or_notes,
                goal=goal,
            )
        st.markdown(output)