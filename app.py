from datetime import date, datetime, timezone
import time
from google import genai
from google.genai import errors, types
import streamlit as st
from supabase import Client, create_client

st.set_page_config(page_title="AI Study Workspace", layout="wide")

MODEL_NAME = "gemini-3.8-flash"
DAILY_LIMITS = {
    "free": 20,
    "student": 100,
    "pro": 500,
}

SYSTEM_PROMPT = (
    "You are a fast, clear AI study tutor. Give concise, structured answers "
    "within a few short paragraphs or bullet points unless the user asks for "
    "a deep dive or full practice set."
)


@st.cache_resource
def get_supabase() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


@st.cache_resource
def get_gemini() -> genai.Client:
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"])


def get_or_create_profile(sb: Client, user) -> dict:
    res = sb.table("profiles").select("*").eq("id", user.id).execute()
    if res.data:
        profile = res.data[0]
        if str(profile.get("last_reset_date")) != str(date.today()):
            updated = (
                sb.table("profiles")
                .update({"usage_today": 0, "last_reset_date": str(date.today())})
                .eq("id", user.id)
                .execute()
            )
            if updated.data:
                profile = updated.data[0]
        return profile

    new_profile = {
        "id": user.id,
        "email": user.email,
        "plan": "free",
        "usage_today": 0,
        "last_reset_date": str(date.today()),
    }
    created = sb.table("profiles").insert(new_profile).execute()
    return created.data[0] if created.data else new_profile


def increment_usage(sb: Client, user_id: str, current_usage: int) -> int:
    next_val = current_usage + 1
    sb.table("profiles").update({"usage_today": next_val}).eq("id", user_id).execute()
    return next_val


def list_chats(sb: Client, user_id: str) -> list[dict]:
    res = (
        sb.table("chats")
        .select("id, title, messages, updated_at")
        .eq("user_id", user_id)
        .order("updated_at", desc=True)
        .execute()
    )
    return res.data or []


def create_chat(sb: Client, user_id: str, title: str = "New Study Chat") -> dict:
    res = (
        sb.table("chats")
        .insert(
            {
                "user_id": user_id,
                "title": title,
                "messages": [],
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        .execute()
    )
    return res.data[0]


def save_chat(sb: Client, chat_id: str, title: str, messages: list[dict]):
    sb.table("chats").update(
        {
            "title": title[:80],
            "messages": messages,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    ).eq("id", chat_id).execute()


def stream_gemini_reply(client: genai.Client, messages: list[dict]):
    recent_messages = messages[-10:]
    contents = [
        {"role": m["role"], "parts": [{"text": m["content"]}]}
        for m in recent_messages
        if m.get("content")
    ]
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        max_output_tokens=700,
    )
    last_err = None
    for attempt in range(2):
        try:
            start = time.perf_counter()
            first_chunk_time = None
            stream = client.models.generate_content_stream(
                model=MODEL_NAME,
                contents=contents,
                config=config,
            )
            for chunk in stream:
                if chunk.text:
                    if first_chunk_time is None:
                        first_chunk_time = time.perf_counter() - start
                    yield chunk.text
            total_time = time.perf_counter() - start
            st.session_state["last_timing"] = (
                f"First chunk: {first_chunk_time:.2f}s | Total: {total_time:.2f}s"
                if first_chunk_time is not None
                else f"No text chunks | Total: {total_time:.2f}s"
            )
            return
        except errors.APIError as e:
            last_err = e
            if getattr(e, "code", None) == 503 and attempt < 1:
                time.sleep(0.5)
                continue
            raise
    if last_err:
        raise last_err


def render_auth_screen(sb: Client):
    st.title("AI Study Workspace")
    st.caption("Sign in or create an account to save your chats, notes, library, and study schedule.")

    tab_login, tab_signup = st.tabs(["Sign In", "Sign Up"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")
            submitted = st.form_submit_button("Sign In")
        if submitted:
            try:
                auth_res = sb.auth.sign_in_with_password({"email": email, "password": password})
                if auth_res.user and auth_res.session:
                    st.session_state["user"] = auth_res.user
                    st.session_state["access_token"] = auth_res.session.access_token
                    st.rerun()
                else:
                    st.error("Sign in failed. Please check your credentials.")
            except Exception as e:
                st.error(f"Sign in error: {e}")

    with tab_signup:
        with st.form("signup_form"):
            email = st.text_input("Email", key="signup_email")
            password = st.text_input("Password (min 6 chars)", type="password", key="signup_password")
            submitted = st.form_submit_button("Create Account")
        if submitted:
            try:
                auth_res = sb.auth.sign_up({"email": email, "password": password})
                if auth_res.user and auth_res.session:
                    st.session_state["user"] = auth_res.user
                    st.session_state["access_token"] = auth_res.session.access_token
                    st.success("Account created! Signing you in...")
                    st.rerun()
                elif auth_res.user:
                    st.info("Check your email to confirm your account, then sign in.")
                else:
                    st.error("Could not create account.")
            except Exception as e:
                st.error(f"Sign up error: {e}")


sb = get_supabase()
gemini = get_gemini()

if "access_token" in st.session_state and st.session_state["access_token"]:
    try:
        sb.postgrest.auth(st.session_state["access_token"])
    except Exception:
        pass

if "user" not in st.session_state or st.session_state["user"] is None:
    render_auth_screen(sb)
    st.stop()

user = st.session_state["user"]

try:
    profile = get_or_create_profile(sb, user)
except Exception as e:
    st.error("Failed to load or create profile")
    st.exception(e)
    st.stop()

plan = profile.get("plan", "free")
limit = DAILY_LIMITS.get(plan, 20)
usage_today = int(profile.get("usage_today", 0))

user_chats = list_chats(sb, user.id)
if not user_chats:
    user_chats = [create_chat(sb, user.id)]

if "active_chat_id" not in st.session_state or st.session_state["active_chat_id"] not in {
    c["id"] for c in user_chats
}:
    st.session_state["active_chat_id"] = user_chats[0]["id"]

active_chat = next(c for c in user_chats if c["id"] == st.session_state["active_chat_id"])
messages: list[dict] = list(active_chat.get("messages") or [])

with st.sidebar:
    st.write(f"**Signed in:** {user.email}")
    st.write(f"**Plan:** `{plan}` | **Used today:** {usage_today}/{limit}")
    if st.session_state.get("last_timing"):
        st.caption(st.session_state["last_timing"])
    if st.button("Sign Out", use_container_width=True):
        sb.auth.sign_out()
        st.session_state.clear()
        st.rerun()

    st.divider()
    if st.button("+ New Chat", use_container_width=True):
        new_c = create_chat(sb, user.id)
        st.session_state["active_chat_id"] = new_c["id"]
        st.rerun()

    st.subheader("Saved Chats")
    for c in user_chats:
        label = c.get("title") or "New Study Chat"
        if st.button(label, key=f"chat_{c['id']}", use_container_width=True):
            st.session_state["active_chat_id"] = c["id"]
            st.rerun()

st.title(active_chat.get("title") or "Study Chat")

col_clear, _ = st.columns([1, 6])
with col_clear:
    if st.button("Clear"):
        messages = []
        save_chat(sb, active_chat["id"], active_chat.get("title") or "New Study Chat", messages)
        st.rerun()

for msg in messages:
    role = "assistant" if msg.get("role") == "model" else "user"
    with st.chat_message(role):
        st.markdown(msg.get("content", ""))

if st.session_state.get("last_timing"):
    st.caption(st.session_state["last_timing"])

prompt = st.chat_input("Ask a study question, request flashcards, or break down a topic...")

if prompt:
    if usage_today >= limit:
        st.warning(f"Daily limit reached ({usage_today}/{limit} on `{plan}` plan). Upgrade to continue today.")
        st.stop()

    messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    title = active_chat.get("title")
    if not title or title == "New Study Chat":
        title = prompt.strip()[:50]

    with st.chat_message("assistant"):
        try:
            reply_text = st.write_stream(stream_gemini_reply(gemini, messages))
        except errors.APIError as e:
            reply_text = f"Gemini API error ({getattr(e, 'code', 'error')}): {e}"
            st.error(reply_text)
        except Exception as e:
            reply_text = f"Unexpected error: {e}"
            st.error(reply_text)

    if reply_text and not str(reply_text).startswith(("Gemini API error", "Unexpected error")):
        messages.append({"role": "model", "content": str(reply_text)})
        save_chat(sb, active_chat["id"], title, messages)
        increment_usage(sb, user.id, usage_today)
        st.rerun()