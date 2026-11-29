from datetime import date, datetime, time as dt_time, timezone
import time
from google import genai
from google.genai import errors, types
import streamlit as st
from supabase import Client, create_client

st.set_page_config(
    page_title="Gemini Study Workspace",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

MODEL_NAME = "gemini-3.8-flash"
IMAGE_MODEL_NAME = "imagen-3.0-generate-002"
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

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* Main background & subtle spacing */
.stApp {
    background: linear-gradient(180deg, #f8faff 0%, #ffffff 42%);
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background-color: #f0f4f9;
    border-right: 1px solid #e2e8f0;
}

[data-testid="stSidebar"] .block-container {
    padding-top: 1.25rem;
    padding-bottom: 1.5rem;
}

/* Sidebar buttons: sleek flat list items */
[data-testid="stSidebar"] .stButton > button {
    background-color: transparent;
    border: none;
    border-radius: 999px;
    padding: 0.45rem 0.85rem;
    color: #1f2937;
    font-weight: 500;
    font-size: 0.9rem;
    text-align: left;
    justify-content: flex-start;
    transition: background-color 0.15s ease, color 0.15s ease;
}

[data-testid="stSidebar"] .stButton > button:hover {
    background-color: #e3eaf5;
    color: #0b57d0;
}

/* Primary New Chat button */
.new-chat-wrap .stButton > button {
    background-color: #d3e3fd !important;
    color: #041e49 !important;
    font-weight: 600 !important;
    border-radius: 16px !important;
    padding: 0.55rem 1rem !important;
}

.new-chat-wrap .stButton > button:hover {
    background-color: #c2d7fc !important;
}

/* User & account pill card */
.account-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 0.7rem 0.85rem;
    margin-bottom: 0.85rem;
}

.account-email {
    font-size: 0.82rem;
    font-weight: 600;
    color: #0f172a;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.account-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-top: 0.35rem;
    font-size: 0.76rem;
    color: #475569;
}

.plan-badge {
    background: #e8f0fe;
    color: #1967d2;
    font-weight: 600;
    padding: 0.12rem 0.5rem;
    border-radius: 999px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    font-size: 0.68rem;
}

/* Top workspace header */
.workspace-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.35rem 0 0.85rem 0;
    border-bottom: 1px solid #eef2f6;
    margin-bottom: 1.1rem;
}

.brand-title {
    font-size: 1.35rem;
    font-weight: 700;
    background: linear-gradient(90deg, #1a73e8 0%, #7c3aed 65%, #db2777 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0;
}

.section-label {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #64748b;
    margin: 0.75rem 0 0.35rem 0.45rem;
}

/* Chat message bubble polish */
[data-testid="stChatMessage"] {
    border-radius: 18px;
    padding: 0.65rem 0.9rem;
    margin-bottom: 0.5rem;
}

.starter-card {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 0.8rem 0.95rem;
    margin-bottom: 0.5rem;
}
</style>
"""


@st.cache_resource
def get_supabase() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


@st.cache_resource
def get_gemini() -> genai.Client:
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"])


def make_chat_title(prompt: str) -> str:
    cleaned = " ".join(prompt.strip().split())
    if not cleaned:
        return "New Study Chat"
    words = cleaned.split(" ")
    title = " ".join(words[:6])
    if len(title) > 42:
        title = title[:39].rstrip() + "..."
    elif len(words) > 6:
        title += "..."
    return title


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


# --- Chats CRUD ---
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


def delete_chat(sb: Client, chat_id: str):
    sb.table("chats").delete().eq("id", chat_id).execute()


# --- Notebooks CRUD ---
def list_notebooks(sb: Client, user_id: str) -> list[dict]:
    res = (
        sb.table("notebooks")
        .select("id, title, notes_text, updated_at")
        .eq("user_id", user_id)
        .order("updated_at", desc=True)
        .execute()
    )
    return res.data or []


def create_notebook(sb: Client, user_id: str, title: str = "Untitled Notebook") -> dict:
    res = (
        sb.table("notebooks")
        .insert(
            {
                "user_id": user_id,
                "title": title,
                "notes_text": "",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        .execute()
    )
    return res.data[0]


def save_notebook(sb: Client, nb_id: str, title: str, notes_text: str):
    sb.table("notebooks").update(
        {
            "title": title[:100],
            "notes_text": notes_text,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    ).eq("id", nb_id).execute()


# --- Library CRUD ---
def list_library_items(sb: Client, user_id: str) -> list[dict]:
    res = (
        sb.table("library_items")
        .select("id, topic, goal, content, created_at")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return res.data or []


def add_library_item(sb: Client, user_id: str, topic: str, goal: str, content: str):
    sb.table("library_items").insert(
        {
            "user_id": user_id,
            "topic": topic[:120],
            "goal": goal[:60],
            "content": content,
        }
    ).execute()


# --- Scheduled Items CRUD ---
def list_scheduled_items(sb: Client, user_id: str) -> list[dict]:
    res = (
        sb.table("scheduled_items")
        .select("id, topic, goal, scheduled_for, status, created_at")
        .eq("user_id", user_id)
        .order("scheduled_for", desc=False)
        .execute()
    )
    return res.data or []


def add_scheduled_item(sb: Client, user_id: str, topic: str, goal: str, scheduled_for_iso: str):
    sb.table("scheduled_items").insert(
        {
            "user_id": user_id,
            "topic": topic[:120],
            "goal": goal[:60],
            "scheduled_for": scheduled_for_iso,
            "status": "pending",
        }
    ).execute()


def toggle_scheduled_status(sb: Client, item_id: str, current_status: str):
    next_status = "done" if current_status != "done" else "pending"
    sb.table("scheduled_items").update({"status": next_status}).eq("id", item_id).execute()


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
                f"First chunk: {first_chunk_time:.2f}s · Total: {total_time:.2f}s"
                if first_chunk_time is not None
                else f"No text chunks · Total: {total_time:.2f}s"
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
    _, center, _ = st.columns([1, 1.35, 1])
    with center:
        st.markdown('<p class="brand-title" style="font-size:2rem;">✨ Gemini Study Workspace</p>', unsafe_allow_html=True)
        st.caption("Sign in to access your persistent chats, study notebooks, saved library, and schedule.")

        tab_login, tab_signup = st.tabs(["Sign In", "Sign Up"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", key="login_email")
                password = st.text_input("Password", type="password", key="login_password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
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
                submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)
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


st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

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

if "nav_section" not in st.session_state:
    st.session_state["nav_section"] = "Chat"

user_chats = list_chats(sb, user.id)
if not user_chats:
    user_chats = [create_chat(sb, user.id)]

if "active_chat_id" not in st.session_state or st.session_state["active_chat_id"] not in {
    c["id"] for c in user_chats
}:
    st.session_state["active_chat_id"] = user_chats[0]["id"]

user_notebooks = list_notebooks(sb, user.id)
if "active_notebook_id" not in st.session_state and user_notebooks:
    st.session_state["active_notebook_id"] = user_notebooks[0]["id"]

# --- Left Sidebar (Gemini-Inspired Structure) ---
with st.sidebar:
    st.markdown(
        f"""
        <div class="account-card">
            <div class="account-email">{user.email}</div>
            <div class="account-meta">
                <span class="plan-badge">{plan}</span>
                <span>{usage_today}/{limit} today</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="new-chat-wrap">', unsafe_allow_html=True)
    if st.button("New chat", icon="✏️", use_container_width=True):
        # Reuse an empty active chat instead of stacking blank chats
        current_c = next((c for c in user_chats if c["id"] == st.session_state["active_chat_id"]), None)
        if current_c and not (current_c.get("messages") or []):
            st.session_state["active_chat_id"] = current_c["id"]
        else:
            new_c = create_chat(sb, user.id)
            st.session_state["active_chat_id"] = new_c["id"]
        st.session_state["nav_section"] = "Chat"
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    for sec_label, sec_key, sec_icon in [
        ("Library", "Library", "📚"),
        ("Images", "Images", "🖼️"),
        ("Scheduled", "Scheduled", "⏰"),
        ("Students", "Students", "🎓"),
    ]:
        active_marker = "• " if st.session_state["nav_section"] == sec_key else ""
        if st.button(f"{active_marker}{sec_label}", icon=sec_icon, use_container_width=True):
            st.session_state["nav_section"] = sec_key
            st.rerun()

    st.markdown('<div class="section-label">Notebooks</div>', unsafe_allow_html=True)
    if st.button("New notebook", icon="➕", use_container_width=True):
        created_nb = create_notebook(sb, user.id, "New Study Notebook")
        st.session_state["active_notebook_id"] = created_nb["id"]
        st.session_state["nav_section"] = "Notebooks"
        st.rerun()

    for nb in user_notebooks[:5]:
        nb_title = nb.get("title") or "Untitled Notebook"
        is_nb_active = st.session_state["nav_section"] == "Notebooks" and (
            st.session_state.get("active_notebook_id") == nb["id"]
        )
        prefix = "▸ " if is_nb_active else "📓 "
        if st.button(f"{prefix}{nb_title}", key=f"nb_side_{nb['id']}", use_container_width=True):
            st.session_state["active_notebook_id"] = nb["id"]
            st.session_state["nav_section"] = "Notebooks"
            st.rerun()

    st.markdown('<div class="section-label">Recent Chats</div>', unsafe_allow_html=True)
    named_chats = [c for c in user_chats if (c.get("messages") or []) or c["id"] == st.session_state["active_chat_id"]]