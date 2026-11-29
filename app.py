from datetime import date, datetime, time as dt_time, timezone
import time
from google import genai
from google.genai import errors, types
import streamlit as st
import streamlit.components.v1 as components
from supabase import Client, create_client

APP_NAME = "Noesis"

st.set_page_config(
    page_title=APP_NAME,
    page_icon="✦",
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

CHAT_MODES = {
    "Auto": {
        "subtitle": "Adapts to your needs",
        "prompt": "Adapt automatically between quick answers, structured explanations, and code based on the user's question.",
    },
    "Everyday help (4 Hydrogen)": {
        "subtitle": "Everyday help · 4 Hydrogen",
        "prompt": "Provide fast, friendly, practical everyday study help with clear bullet points and simple examples.",
    },
    "Deeper analysis (4 Neon)": {
        "subtitle": "Deeper analysis · 4 Neon",
        "prompt": "Provide thorough analytical breakdowns, comparisons, underlying principles, and edge cases.",
    },
    "Code & complex work (4 Carbon)": {
        "subtitle": "Code & complex work · 4 Carbon",
        "prompt": "Focus on clean technical architecture, well-structured code, step-by-step debugging, and rigorous reasoning.",
    },
}

BASE_SYSTEM_PROMPT = (
    f"You are {APP_NAME}, a fast, clear AI study tutor. Give concise, structured answers "
    "within a few short paragraphs or bullet points unless the user asks for "
    "a deep dive or full practice set."
)

NOESIS_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background-color: #ffffff;
    color: #1f1f1f;
}

[data-testid="stSidebarCollapseButton"] {
    opacity: 0.35;
}

[data-testid="stSidebar"] {
    background-color: #f8fafd;
    border-right: 1px solid #edf1f7;
    width: 300px !important;
    min-width: 300px !important;
}

[data-testid="stSidebar"] .block-container {
    padding-top: 0.9rem;
    padding-left: 0.75rem;
    padding-right: 0.75rem;
    padding-bottom: 1rem;
}

.noesis-brand-left {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 1.3rem;
    font-weight: 600;
    color: #1f1f1f;
    letter-spacing: -0.02em;
    padding-top: 0.25rem;
    padding-left: 0.45rem;
}

.noesis-sparkle {
    background: linear-gradient(135deg, #4285f4 0%, #9b72cb 50%, #d96570 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 1.25rem;
    font-weight: 700;
}

[data-testid="stSidebar"] .stButton > button {
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    border-radius: 999px !important;
    padding: 0.45rem 0.75rem !important;
    color: #1f1f1f !important;
    font-weight: 400 !important;
    font-size: 0.9rem !important;
    text-align: left !important;
    justify-content: flex-start !important;
    line-height: 1.35 !important;
    min-height: 2.28rem !important;
    transition: background-color 0.14s ease !important;
}

[data-testid="stSidebar"] .stButton > button:hover {
    background-color: #e9eef6 !important;
    color: #1f1f1f !important;
}

.top-icon-btn .stButton > button {
    justify-content: center !important;
    padding: 0.35rem !important;
    font-size: 1rem !important;
}

[data-testid="stSidebar"] .active-nav-row .stButton > button {
    background-color: #e3e8f0 !important;
    font-weight: 600 !important;
    color: #0b57d0 !important;
}

[data-testid="stSidebar"] .more-sub-row .stButton > button {
    padding-left: 1.55rem !important;
    font-size: 0.86rem !important;
    color: #3c4043 !important;
    min-height: 2.02rem !important;
}

[data-testid="stSidebar"] .more-sub-active .stButton > button {
    padding-left: 1.55rem !important;
    font-size: 0.86rem !important;
    background-color: #e3e8f0 !important;
    font-weight: 600 !important;
    color: #0b57d0 !important;
    min-height: 2.02rem !important;
}

.rail-muted-label {
    font-size: 0.83rem;
    font-weight: 500;
    color: #747775;
    padding: 0.8rem 0.75rem 0.3rem 0.75rem;
}

.rail-all-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 0.86rem;
    font-weight: 500;
    color: #444746;
    padding: 0.6rem 0.75rem 0.2rem 0.75rem;
}

.profile-trigger-wrap {
    margin-top: 0.75rem;
    padding-top: 0.65rem;
    border-top: 1px solid #e7ecf3;
}

.profile-chip-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.25rem 0.35rem;
}

.profile-initials-badge {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: #9c27b0;
    color: #ffffff;
    font-weight: 600;
    font-size: 0.85rem;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.profile-name-text {
    font-size: 0.92rem;
    font-weight: 500;
    color: #1f1f1f;
    line-height: 1.2;
}

.profile-plan-text {
    font-size: 0.76rem;
    color: #5f6368;
    line-height: 1.2;
}

.main-topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.25rem 0 0.85rem 0;
    border-bottom: 1px solid #f0f2f5;
    margin-bottom: 1.15rem;
}

.main-section-pill {
    font-size: 0.78rem;
    font-weight: 500;
    color: #444746;
    background: #f0f4f9;
    padding: 0.28rem 0.72rem;
    border-radius: 999px;
}

/* Empty state hero ("What's on your mind today?") */
.hero-greeting {
    text-align: center;
    font-size: 2rem;
    font-weight: 500;
    color: #1f1f1f;
    letter-spacing: -0.02em;
    margin-top: 2.2rem;
    margin-bottom: 1.35rem;
}

.hero-pill-shell {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 28px;
    padding: 0.65rem 0.9rem;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.05);
    margin-bottom: 0.85rem;
}

.hero-action-list .stButton > button {
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #5f6368 !important;
    font-size: 0.94rem !important;
    font-weight: 400 !important;
    justify-content: flex-start !important;
    padding: 0.45rem 0.75rem !important;
    border-radius: 12px !important;
}

.hero-action-list .stButton > button:hover {
    background-color: #f8fafd !important;
    color: #1f1f1f !important;
}

.mode-bar-card {
    background: #f8fafd;
    border: 1px solid #e3e8f0;
    border-radius: 16px;
    padding: 0.55rem 0.85rem;
    margin-top: 0.5rem;
    margin-bottom: 0.35rem;
}

.mode-option-desc {
    font-size: 0.76rem;
    color: #5f6368;
    margin-top: -0.25rem;
    margin-bottom: 0.4rem;
}

.settings-group-title {
    font-size: 0.84rem;
    font-weight: 600;
    color: #5f6368;
    margin: 1rem 0 0.45rem 0;
}

[data-testid="stChatMessage"] {
    border-radius: 16px;
    padding: 0.5rem 0.75rem;
}
</style>
"""


@st.cache_resource
def get_supabase() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


@st.cache_resource
def get_gemini() -> genai.Client:
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"])


def collapse_sidebar_js():
    components.html(
        """
        <script>
        const doc = window.parent.document;
        const btn = doc.querySelector('[data-testid="stSidebarCollapseButton"] button')
                 || doc.querySelector('[data-testid="baseButton-headerNoPadding"]');
        if (btn) { btn.click(); }
        </script>
        """,
        height=0,
    )


def get_initials(email_or_name: str) -> str:
    clean = (email_or_name or "U").split("@")[0].strip()
    parts = [p for p in clean.replace(".", " ").replace("_", " ").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return clean[:2].upper() if clean else "U"


def build_effective_system_prompt() -> str:
    mode_key = st.session_state.get("selected_chat_mode", "Auto")
    mode_cfg = CHAT_MODES.get(mode_key, CHAT_MODES["Auto"])
    tone = st.session_state.get("custom_tone", "Clear & Concise")
    gem_preset = st.session_state.get("selected_gem", "Study Tutor")
    personal_intel = st.session_state.get("personal_intelligence", True)
    think_mode = st.session_state.get("think_mode_enabled", False)
    extra = st.session_state.get("custom_instructions", "").strip()
    active_plugins = st.session_state.get("enabled_plugins", [])

    parts = [
        BASE_SYSTEM_PROMPT,
        f"Mode: {mode_key} ({mode_cfg['prompt']})",
        f"Active Gem mode: {gem_preset}.",
        f"Tutoring style: {tone}.",
    ]
    if think_mode:
        parts.append("Think Mode is ON: break down the problem step by step before giving the final answer.")
    if personal_intel:
        parts.append("Adapt explanations to the student's ongoing study context.")
    if active_plugins:
        parts.append("Enabled plugins: " + ", ".join(active_plugins) + ".")
    if extra:
        parts.append(f"Custom instructions: {extra}")
    return " ".join(parts)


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
    tools = [{"google_search": {}}] if st.session_state.get("web_search_enabled", False) else None
    max_tokens = 1200 if st.session_state.get("think_mode_enabled", False) else 700
    config = types.GenerateContentConfig(
        system_instruction=build_effective_system_prompt(),
        max_output_tokens=max_tokens,
        tools=tools,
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
    _, center, _ = st.columns([1, 1.3, 1])
    with center:
        st.markdown(
            f'<div style="font-size:1.9rem;font-weight:700;margin-bottom:0.25rem;">'
            f'<span class="noesis-sparkle">✦</span> {APP_NAME}</div>',
            unsafe_allow_html=True,
        )
        st.caption("Sign in to your personal study workspace.")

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


st.markdown(NOESIS_CSS, unsafe_allow_html=True)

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
if "settings_tab" not in st.session_state:
    st.session_state["settings_tab"] = "Usage limits"
if "selected_chat_mode" not in st.session_state:
    st.session_state["selected_chat_mode"] = "Auto"
if "think_mode_enabled" not in st.session_state:
    st.session_state["think_mode_enabled"] = False
if "web_search_enabled" not in st.session_state:
    st.session_state["web_search_enabled"] = False
if "show_more_rail" not in st.session_state:
    st.session_state["show_more_rail"] = True
if "show_chat_search" not in st.session_state:
    st.session_state["show_chat_search"] = False
if "only_active_filter" not in st.session_state:
    st.session_state["only_active_filter"] = False
if "trigger_collapse" not in st.session_state:
    st.session_state["trigger_collapse"] = False
if "personal_intelligence" not in st.session_state:
    st.session_state["personal_intelligence"] = True
if "media_watermark" not in st.session_state:
    st.session_state["media_watermark"] = True
if "developer_mode" not in st.session_state:
    st.session_state["developer_mode"] = False
if "avatar_style" not in st.session_state:
    st.session_state["avatar_style"] = "Classic Initials"
if "selected_gem" not in st.session_state:
    st.session_state["selected_gem"] = "Study Tutor"
if "theme_choice" not in st.session_state:
    st.session_state["theme_choice"] = "Light"

if st.session_state["trigger_collapse"]:
    st.session_state["trigger_collapse"] = False
    collapse_sidebar_js()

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

section = st.session_state["nav_section"]
display_name = st.session_state.get("display_name_override") or (user.email or "User").split("@")[0].capitalize()
initials = get_initials(display_name)

# --- Left Sidebar ---
with st.sidebar:
    top_brand_col, top_search_col, top_close_col = st.columns([4.4, 1, 1])
    with top_brand_col:
        st.markdown(
            f'<div class="noesis-brand-left"><span class="noesis-sparkle">✦</span><span>{APP_NAME}</span></div>',
            unsafe_allow_html=True,
        )
    with top_search_col:
        st.markdown('<div class="top-icon-btn">', unsafe_allow_html=True)
        if st.button("🔍", key="top_search_toggle", help="Search chats"):
            st.session_state["show_chat_search"] = not st.session_state["show_chat_search"]
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    with top_close_col:
        st.markdown('<div class="top-icon-btn">', unsafe_allow_html=True)
        if st.button("◫", key="top_close_sidebar", help="Close sidebar"):
            st.session_state["trigger_collapse"] = True
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state["show_chat_search"]:
        search_q = st.text_input(
            "Search chats",
            placeholder="Search saved chats...",
            key="chat_search_box",
            label_visibility="collapsed",
        )
    else:
        search_q = ""

    if st.button("New chat", icon="📝", use_container_width=True):
        current_c = next((c for c in user_chats if c["id"] == st.session_state["active_chat_id"]), None)
        if current_c and not (current_c.get("messages") or []):
            st.session_state["active_chat_id"] = current_c["id"]
        else:
            new_c = create_chat(sb, user.id)
            st.session_state["active_chat_id"] = new_c["id"]
        st.session_state["nav_section"] = "Chat"
        st.rerun()

    for label, key, icon in [
        ("Library", "Library", "⊞"),
        ("Images", "Images", "🖼️"),
        ("Scheduled", "Scheduled", "🕒"),
        ("Students", "Students", "🎓"),
    ]:
        row_cls = "active-nav-row" if section == key else ""
        st.markdown(f'<div class="{row_cls}">', unsafe_allow_html=True)
        if st.button(label, icon=icon, key=f"rail_nav_{key}", use_container_width=True):
            st.session_state["nav_section"] = key
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    more_arrow = "▾" if st.session_state["show_more_rail"] else "▸"
    if st.button(f"More  {more_arrow}", icon="⋯", key="rail_more_btn", use_container_width=True):
        st.session_state["show_more_rail"] = not st.session_state["show_more_rail"]
        st.rerun()

    if st.session_state["show_more_rail"]:
        for m_label, m_key, m_icon in [
            ("Customise", "Customise", "🎨"),
            ("Videos", "Videos", "🎬"),
            ("Plugins", "Plugins", "🧩"),
            ("Explore", "Explore", "🧭"),
            ("My Notes", "My Notes", "🗒️"),
            ("Projects", "Projects", "📁"),
        ]:
            sub_cls = "more-sub-active" if section == m_key else "more-sub-row"
            st.markdown(f'<div class="{sub_cls}">', unsafe_allow_html=True)
            if st.button(m_label, icon=m_icon, key=f"rail_more_{m_key}", use_container_width=True):
                st.session_state["nav_section"] = m_key
                st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    # Notebooks block
    st.markdown('<div class="rail-muted-label">Notebooks</div>', unsafe_allow_html=True)
    if st.button("New notebook", icon="➕", key="rail_new_nb", use_container_width=True):
        created_nb = create_notebook(sb, user.id, "New Study Notebook")
        st.session_state["active_notebook_id"] = created_nb["id"]
        st.session_state["nav_section"] = "Notebooks"
        st.rerun()

    if section in ("Notebooks", "My Notes"):
        for nb in user_notebooks[:6]:
            nb_title = nb.get("title") or "Untitled Notebook"
            is_nb_sel = st.session_state.get("active_notebook_id") == nb["id"]
            cls = "active-nav-row" if is_nb_sel else ""
            st.markdown(f'<div class="{cls}">', unsafe_allow_html=True)
            if st.button(nb_title, key=f"rail_nb_{nb['id']}", use_container_width=True):
                st.session_state["active_notebook_id"] = nb["id"]
                st.session_state["nav_section"] = "Notebooks"
                st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    # "All" chats block
    col_all, col_filter = st.columns([5, 1])
    with col_all:
        st.markdown('<div class="rail-all-row"><span>All</span></div>', unsafe_allow_html=True)
    with col_filter:
        if st.button("⧩", key="rail_filter_btn", help="Filter active chats"):
            st.session_state["only_active_filter"] = not st.session_state["only_active_filter"]
            st.rerun()

    visible_chats = [
        c for c in user_chats if (c.get("messages") or []) or c["id"] == st.session_state["active_chat_id"]
    ]
    if search_q.strip():
        q_low = search_q.strip().lower()
        visible_chats = [c for c in visible_chats if q_low in (c.get("title") or "").lower()]
    if st.session_state["only_active_filter"]:
        visible_chats = [c for c in visible_chats if len(c.get("messages") or []) >= 2]

    for idx_c, c in enumerate(visible_chats[:15]):
        chat_title = c.get("title") or "New Study Chat"
        is_current = (c["id"] == st.session_state["active_chat_id"]) and (section == "Chat")
        has_blue_dot = (idx_c == 7 and len(visible_chats) > 7 and not is_current)
        label_with_dot = f"{chat_title}  🔵" if has_blue_dot else chat_title
        row_cls = "active-nav-row" if is_current else ""
        st.markdown(f'<div class="{row_cls}">', unsafe_allow_html=True)
        if st.button(label_with_dot, key=f"rail_chat_{c['id']}", use_container_width=True):
            st.session_state["active_chat_id"] = c["id"]
            st.session_state["nav_section"] = "Chat"
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # Bottom-left profile chip & menu
    st.markdown(
        f"""
        <div class="profile-trigger-wrap">
            <div class="profile-chip-row">
                <div class="profile-initials-badge">{initials}</div>
                <div>
                    <div class="profile-name-text">{display_name}</div>
                    <div class="profile-plan-text">{plan.capitalize()}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.popover(f"{display_name} · {plan.capitalize()}", use_container_width=True):
        st.markdown(f"**{initials} — {display_name}**  \n`{plan.capitalize()}` · `{usage_today}/{limit}` today")
        st.divider()
        if st.button("✦ Upgrade plan", key="menu_upgrade_plan", use_container_width=True):
            st.session_state["nav_section"] = "Students"
            st.rerun()
        if st.button("◔ Personalization", key="menu_personalization", use_container_width=True):
            st.session_state["nav_section"] = "Settings"
            st.session_state["settings_tab"] = "Personal Intelligence"
            st.rerun()
        if st.button("◉ Profile", key="menu_profile", use_container_width=True):
            st.session_state["nav_section"] = "Settings"
            st.session_state["settings_tab"] = "Profile"
            st.rerun()
        if st.button("⚙ Settings", key="menu_settings", use_container_width=True):
            st.session_state["nav_section"] = "Settings"
            st.session_state["settings_tab"] = "Usage limits"
            st.rerun()
        st.divider()
        if st.button("🛟 Help", key="menu_help", use_container_width=True):
            st.session_state["nav_section"] = "Settings"
            st.session_state["settings_tab"] = "Help"
            st.rerun()
        if st.button("↪ Log out", key="menu_logout", use_container_width=True):
            sb.auth.sign_out()
            st.session_state.clear()
            st.rerun()

# --- Main Workspace Top Bar ---
active_mode_name = st.session_state["selected_chat_mode"]
st.markdown(
    f"""
    <div class="main-topbar">
        <span style="font-weight:600; color:#1f1f1f;">✦ {APP_NAME}</span>
        <span class="main-section-pill">{section} · {active_mode_name}</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- 1. Chat ---
if section == "Chat":
    active_chat = next(c for c in user_chats if c["id"] == st.session_state["active_chat_id"])
    messages: list[dict] = list(active_chat.get("messages") or [])
    current_title = active_chat.get("title") or "New Study Chat"

    if messages:
        col_title, col_rename, col_clear, col_del = st.columns([5.5, 1.5, 1, 1])
        with col_title:
            st.subheader(current_title)
        with col_rename:
            with st.popover("Rename", use_container_width=True):
                new_title_val = st.text_input("Chat name", value=current_title, key="rename_chat_input")
                if st.button("Save", key="save_rename_btn", type="primary"):
                    save_chat(sb, active_chat["id"], new_title_val.strip() or "New Study Chat", messages)
                    st.rerun()
        with col_clear:
            if st.button("Clear", use_container_width=True):
                messages = []
                save_chat(sb, active_chat["id"], current_title, messages)
                st.rerun()
        with col_del:
            if st.button("Delete", use_container_width=True):
                delete_chat(sb, active_chat["id"])
                st.session_state.pop("active_chat_id", None)
                st.rerun()

    starter_prompt = st.session_state.pop("pending_starter_prompt", None)

    if not messages and not starter_prompt:
        _, hero_center, _ = st.columns([1, 3.2, 1])
        with hero_center:
            st.markdown('<div class="hero-greeting">What’s on your mind today?</div>', unsafe_allow_html=True)

            st.markdown('<div class="hero-pill-shell">', unsafe_allow_html=True)
            p_plus, p_text, p_think, p_mic, p_send = st.columns([0.65, 5.2, 1.35, 0.75, 0.75])
            with p_plus:
                with st.popover("➕", help="Add context or tools"):
                    st.caption("Quick Context")
                    uploaded_note = st.file_uploader("Attach text/notes (.txt, .md)", type=["txt", "md"], key="hero_file")
                    if uploaded_note:
                        file_content = uploaded_note.read().decode("utf-8", errors="ignore")[:3000]
                        st.session_state["attached_study_text"] = file_content
                        st.success(f"Attached {uploaded_note.name}")
                    ws_on = st.toggle("🌐 Search the web", value=st.session_state["web_search_enabled"], key="hero_ws_tog")
                    st.session_state["web_search_enabled"] = ws_on
            with p_text:
                hero_input = st.text_input(
                    f"Ask {APP_NAME}",
                    placeholder=f"Ask {APP_NAME}",
                    key="hero_prompt_box",
                    label_visibility="collapsed",
                )
            with p_think:
                think_lbl = "🧠 Think ✓" if st.session_state["think_mode_enabled"] else "🧠 Think"
                if st.button(think_lbl, key="hero_think_btn", use_container_width=True):
                    st.session_state["think_mode_enabled"] = not st.session_state["think_mode_enabled"]
                    st.rerun()
            with p_mic:
                with st.popover("🎙️", help="Voice note"):
                    st.caption("Record a quick voice note")
                    st.audio_input("Speak your question", key="hero_voice_rec")
            with p_send:
                hero_send_clicked = st.button("↑", key="hero_send_btn", type="primary", use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

            if hero_send_clicked and hero_input.strip():
                attached = st.session_state.pop("attached_study_text", "")
                starter_prompt = (
                    f"{hero_input.strip()}\n\n[Attached Context]:\n{attached}"
                    if attached
                    else hero_input.strip()
                )

            st.markdown('<div class="hero-action-list">', unsafe_allow_html=True)
            if st.button("🖼️   Create an image or sticker", key="hero_act_img", use_container_width=True):
                st.session_state["nav_section"] = "Images"
                st.rerun()
            if st.button("✏️   Write or edit", key="hero_act_write", use_container_width=True):
                starter_prompt = "Help me write or edit a clear, well-structured study summary or essay. Ask me what topic or draft I want to work on."
            if st.button("🌐   Search the web", key="hero_act_web", use_container_width=True):
                st.session_state["web_search_enabled"] = True
                starter_prompt = "Search the web and give me an up-to-date overview of the latest breakthroughs in AI for education."
            st.markdown("</div>", unsafe_allow_html=True)

    for idx, msg in enumerate(messages):
        role = "assistant" if msg.get("role") == "model" else "user"
        with st.chat_message(role):
            st.markdown(msg.get("content", ""))
            if role == "assistant" and msg.get("content"):
                if st.button("Save to Library", key=f"save_lib_{active_chat['id']}_{idx}"):
                    add_library_item(
                        sb,
                        user.id,
                        topic=current_title,
                        goal="Chat Note",
                        content=msg["content"],
                    )
                    st.toast("Saved to Library!")

    st.markdown('<div class="mode-bar-card">', unsafe_allow_html=True)
    m_col1, m_col2, m_col3 = st.columns([2.2, 4.8, 1.3])
    with m_col1:
        with st.popover(f"✓ {active_mode_name}  ⌃", use_container_width=True):
            st.markdown("**Select Mode**")
            for mode_label, mode_info in CHAT_MODES.items():
                is_sel = st.session_state["selected_chat_mode"] == mode_label
                prefix = "✓ " if is_sel else "🔒 " if (plan == "free" and mode_label != "Auto") else ""
                if st.button(f"{prefix}{mode_label}", key=f"mode_pick_{mode_label}", use_container_width=True):
                    st.session_state["selected_chat_mode"] = mode_label
                    st.rerun()
                st.markdown(
                    f'<div class="mode-option-desc">{mode_info["subtitle"]}</div>',
                    unsafe_allow_html=True,
                )
    with m_col2:
        badges = [f"Mode: **{active_mode_name}**"]
        if st.session_state["think_mode_enabled"]:
            badges.append("🧠 Think ON")
        if st.session_state["web_search_enabled"]:
            badges.append("🌐 Web Search ON")
        st.caption(" · ".join(badges))
    with m_col3:
        if st.button("Upgrade", key="chat_upgrade_pill", use_container_width=True):
            st.session_state["nav_section"] = "Students"
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    typed_prompt = st.chat_input(f"Ask {APP_NAME} to explain, quiz, or summarize...")
    prompt = typed_prompt or starter_prompt

    if prompt:
        if usage_today >= limit:
            st.warning(f"Daily limit reached ({usage_today}/{limit} on `{plan}` plan). Upgrade to continue today.")
            st.stop()

        messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        title = current_title
        if not title or title == "New Study Chat":
            title = make_chat_title(prompt)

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

# --- 2. Notebooks & My Notes ---
elif section in ("Notebooks", "My Notes"):
    st.subheader("My Notes & Notebooks")
    user_notebooks = list_notebooks(sb, user.id)
    if not user_notebooks:
        user_notebooks = [create_notebook(sb, user.id, "Study Notes")]
        st.session_state["active_notebook_id"] = user_notebooks[0]["id"]

    active_nb = next(
        (n for n in user_notebooks if n["id"] == st.session_state.get("active_notebook_id")),
        user_notebooks[0],
    )
    nb_title_input = st.text_input("Note / Notebook Title", value=active_nb.get("title", ""), key="nb_title_field")
    nb_notes_input = st.text_area(
        "Study Notes",
        value=active_nb.get("notes_text", ""),
        height=350,
        key="nb_notes_field",
    )
    if st.button("Save Notes", type="primary"):
        save_notebook(sb, active_nb["id"], nb_title_input.strip() or "Untitled Notebook", nb_notes_input)
        st.success("Notes saved!")
        st.rerun()

# --- 3. Library ---
elif section == "Library":
    st.subheader("Library")
    with st.expander("Add Study Item", expanded=False):
        with st.form("add_library_form"):
            topic = st.text_input("Topic")
            goal = st.selectbox("Goal", ["Summary", "Flashcards", "Practice Questions", "Formula Sheet"])
            content = st.text_area("Content", height=150)
            submitted = st.form_submit_button("Save to Library", type="primary")
        if submitted and topic.strip() and content.strip():
            add_library_item(sb, user.id, topic.strip(), goal, content.strip())
            st.success("Added to Library!")
            st.rerun()

    items = list_library_items(sb, user.id)
    if not items:
        st.info("No saved study items yet. Save any assistant response from Chat or add one above.")
    for item in items:
        with st.expander(f"{item['topic']} · {item['goal']}"):
            st.markdown(item["content"])

# --- 4. Images ---
elif section == "Images":
    st.subheader("Images & Stickers")
    st.caption("Generate study diagrams, visual aids, and clean stickers.")
    img_prompt = st.text_input("Describe the study diagram, image, or sticker")
    if st.button("Generate", type="primary") and img_prompt.strip():
        if usage_today >= limit:
            st.warning(f"Daily limit reached ({usage_today}/{limit} on `{plan}` plan).")
            st.stop()
        try:
            prompt_final = img_prompt.strip()
            if st.session_state["media_watermark"]:
                prompt_final = f"{prompt_final} (Generated in {APP_NAME})"
            result = gemini.models.generate_images(
                model=IMAGE_MODEL_NAME,
                prompt=f"Clean educational study diagram or visual illustration, clear labels, high clarity: {prompt_final}",
                config=types.GenerateImagesConfig(number_of_images=1, output_mime_type="image/png"),
            )
            if result.generated_images:
                img_bytes = result.generated_images[0].image.image_bytes
                st.image(img_bytes, caption=img_prompt.strip(), use_container_width=True)
                increment_usage(sb, user.id, usage_today)
            else:
                st.warning("No image returned.")
        except Exception as e:
            st.error(f"Could not generate image: {e}")

# --- 5. Scheduled ---
elif section == "Scheduled":
    st.subheader("Scheduled")
    with st.form("schedule_form"):
        sched_topic = st.text_input("Study Topic")
        sched_goal = st.selectbox("Goal", ["Explain", "Quiz / Practice", "Review Notes", "Flashcards"])
        col_d, col_t = st.columns(2)
        with col_d:
            sched_date = st.date_input("Date", value=date.today())
        with col_t:
            sched_time = st.time_input("Time", value=dt_time(18, 0))
        sched_submit = st.form_submit_button("Schedule Session", type="primary")

    if sched_submit and sched_topic.strip():
        dt_combined = datetime.combine(sched_date, sched_time).replace(tzinfo=timezone.utc).isoformat()
        add_scheduled_item(sb, user.id, sched_topic.strip(), sched_goal, dt_combined)
        st.success("Session scheduled!")
        st.rerun()

    sched_list = list_scheduled_items(sb, user.id)
    for row in sched_list:
        c1, c2 = st.columns([5, 1])
        with c1:
            status_badge = "✅" if row.get("status") == "done" else "⏳"
            st.write(f"{status_badge} **{row['topic']}** ({row['goal']}) — `{row['scheduled_for'][:16]}`")
        with c2:
            btn_label = "Undo" if row.get("status") == "done" else "Done"
            if st.button(btn_label, key=f"sched_{row['id']}"):
                toggle_scheduled_status(sb, row["id"], row.get("status", "pending"))
                st.rerun()

# --- 6. Students ---
elif section == "Students":
    st.subheader("Students & Plans")
    st.write(f"**Account:** {user.email} · **Current Plan:** `{plan}` · **Today's Usage:** `{usage_today}/{limit}`")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("### Free")
        st.write("20 daily requests")
        st.write("Chats & notebooks")
    with col2:
        st.markdown("### Student")
        st.write("100 daily requests")
        st.write("Practice & study tools")
    with col3:
        st.markdown("### Pro")
        st.write("500 daily requests")
        st.write("Full workspace & diagrams")

# --- 7. Customise ---
elif section == "Customise":
    st.subheader(f"Customise {APP_NAME}")
    tone_options = [
        "Clear & Concise",
        "Step-by-Step Deep Dive",
        "Socratic Tutor (Asks Guiding Questions)",
        "Exam & Marking Scheme Focused",
    ]
    current_tone = st.session_state.get("custom_tone", tone_options[0])
    chosen_tone = st.selectbox("Tutoring Style", tone_options, index=tone_options.index(current_tone))
    custom_instr = st.text_area(
        "Custom Instructions",
        value=st.session_state.get("custom_instructions", ""),
        height=140,
    )
    if st.button("Save Customisation", type="primary"):
        st.session_state["custom_tone"] = chosen_tone
        st.session_state["custom_instructions"] = custom_instr
        st.success("Custom preferences saved!")

# --- 8. Videos ---
elif section == "Videos":
    st.subheader("Videos & Lecture Study Guides")
    vid_topic = st.text_input("Enter a lecture topic or paste a video title")
    if st.button("Generate Video Study Guide", type="primary") and vid_topic.strip():
        new_c = create_chat(sb, user.id, f"Video: {make_chat_title(vid_topic)}")
        st.session_state["active_chat_id"] = new_c["id"]
        st.session_state["nav_section"] = "Chat"
        st.session_state["pending_starter_prompt"] = (
            f"Create a structured video lecture study guide for '{vid_topic.strip()}' with: "
            "1) Key chapter breakdown, 2) Core concepts explained simply, and 3) 3 recommended YouTube search queries."
        )
        st.rerun()

# --- 9. Plugins ---
elif section == "Plugins":
    st.subheader("Study Plugins")
    all_plugins = [
        "Flashcard Builder",
        "Step-by-Step Math & Formula Solver",
        "Active Recall Quiz Mode",
        "Exam Marking Rubric Checker",
        "Code & Colab Debugger",
    ]
    selected_plugins = st.multiselect(
        "Active Plugins",
        options=all_plugins,
        default=st.session_state.get("enabled_plugins", ["Flashcard Builder", "Active Recall Quiz Mode"]),
    )
    if st.button("Apply Plugins", type="primary"):
        st.session_state["enabled_plugins"] = selected_plugins
        st.success(f"{len(selected_plugins)} plugin(s) active!")

# --- 10. Explore ---
elif section == "Explore":
    st.subheader("Explore Study Templates")
    templates = [
        ("Deep Learning & Python", "Build an LSTM / HAR project step by step in Google Colab with clean explanations."),
        ("FSc / High School Chemistry", "Summarize key long questions, reactions, and passing marks breakdown."),
        ("IELTS & PTE Prep", "Give me high-scoring speaking and writing templates with vocabulary upgrades."),
        ("FastAPI & Backend Dev", "Guide me through setting up FastAPI, Uvicorn, and REST endpoints from scratch."),
    ]
    for t_title, t_prompt in templates:
        with st.container(border=True):
            st.markdown(f"**{t_title}**")
            st.caption(t_prompt)
            if st.button(f"Start: {t_title}", key=f"exp_{t_title}"):
                new_c = create_chat(sb, user.id, t_title)
                st.session_state["active_chat_id"] = new_c["id"]
                st.session_state["nav_section"] = "Chat"
                st.session_state["pending_starter_prompt"] = t_prompt
                st.rerun()

# --- 11. Projects ---
elif section == "Projects":
    st.subheader("Projects")
    with st.form("project_form"):
        proj_name = st.text_input("Project Name")
        proj_stage = st.selectbox("Stage", ["Planning", "In Progress", "Testing / Review", "Completed"])
        proj_target = st.date_input("Target Date", value=date.today())
        proj_submit = st.form_submit_button("Add Project", type="primary")
    if proj_submit and proj_name.strip():
        dt_iso = datetime.combine(proj_target, dt_time(17, 0)).replace(tzinfo=timezone.utc).isoformat()
        add_scheduled_item(sb, user.id, f"[Project] {proj_name.strip()}", proj_stage, dt_iso)
        st.success("Project added!")
        st.rerun()

    all_sched = list_scheduled_items(sb, user.id)
    projects = [r for r in all_sched if str(r.get("topic", "")).startswith("[Project]")]
    if not projects:
        st.info("No projects yet. Add your first study or coding project above.")
    for p in projects:
        c1, c2 = st.columns([5, 1])
        with c1:
            badge = "✅" if p.get("status") == "done" else "📁"
            clean_name = p["topic"].replace("[Project] ", "", 1)
            st.write(f"{badge} **{clean_name}** · `{p['goal']}` — Due `{p['scheduled_for'][:10]}`")
        with c2:
            lbl = "Reopen" if p.get("status") == "done" else "Finish"
            if st.button(lbl, key=f"proj_{p['id']}"):
                toggle_scheduled_status(sb, p["id"], p.get("status", "pending"))
                st.rerun()

# --- 12. Settings (Account, Preferences, Data & privacy) ---
elif section == "Settings":
    st.subheader("Settings")
    settings_options = [
        "Usage limits",
        "Profile",
        "Personal Intelligence",
        "Avatar",
        "Gems",
        "Theme",
        "Media watermark",
        "Developer Mode",
        "Import memory",
        "Your public links",
        "Send feedback",
        "Help",
        "Location",
        "Chat History",
    ]
    current_s = st.session_state.get("settings_tab", "Usage limits")
    chosen_s = st.selectbox(
        "Settings Section",
        settings_options,
        index=settings_options.index(current_s) if current_s in settings_options else 0,
    )
    st.session_state["settings_tab"] = chosen_s

    st.markdown('<div class="settings-group-title">Account</div>', unsafe_allow_html=True)
    if chosen_s == "Usage limits":
        st.info(f"Daily Usage: **{usage_today} / {limit}** requests today on `{plan}` plan.")
        if st.session_state.get("last_timing"):
            st.caption(f"Last stream telemetry: {st.session_state['last_timing']}")
        if st.button("View Plans & Upgrade"):
            st.session_state["nav_section"] = "Students"
            st.rerun()

    elif chosen_s == "Profile":
        new_disp = st.text_input("Display Name", value=display_name)
        st.text_input("Email", value=user.email or "", disabled=True)
        if st.button("Save Profile Name", type="primary"):
            st.session_state["display_name_override"] = new_disp.strip() or display_name
            st.success("Profile name updated!")
            st.rerun()

    st.markdown('<div class="settings-group-title">Preferences</div>', unsafe_allow_html=True)
    if chosen_s == "Personal Intelligence":
        pi_val = st.toggle("Enable Personal Intelligence context", value=st.session_state["personal_intelligence"])
        st.session_state["personal_intelligence"] = pi_val
        st.caption("Uses your study context and custom preferences to personalize answers.")

    elif chosen_s == "Avatar":
        av_val = st.selectbox("Avatar Style", ["Classic Initials", "Scholar Badge", "Minimalist Dot"], index=0)
        st.session_state["avatar_style"] = av_val
        st.write(f"**Preview:** `{initials}` · {display_name} ({av_val})")

    elif chosen_s == "Gems":
        gem_val = st.selectbox(
            "Select Active Gem Preset",
            ["Study Tutor", "Exam Coach", "Code & Lab Assistant", "Essay & Summary Editor"],
            index=0,
        )
        st.session_state["selected_gem"] = gem_val
        st.success(f"Active Gem set to: {gem_val}")

    elif chosen_s == "Theme":
        th_val = st.radio("Theme Mode", ["Light", "System"], horizontal=True)
        st.session_state["theme_choice"] = th_val
        st.caption("Theme preference saved.")

    elif chosen_s == "Media watermark":
        wm_val = st.toggle("Include workspace tag on generated visuals", value=st.session_state["media_watermark"])
        st.session_state["media_watermark"] = wm_val

    elif chosen_s == "Developer Mode":
        dev_val = st.toggle("Show latency & debug telemetry", value=st.session_state["developer_mode"])
        st.session_state["developer_mode"] = dev_val
        if dev_val and st.session_state.get("last_timing"):
            st.code(st.session_state["last_timing"])

    st.markdown('<div class="settings-group-title">Data & privacy</div>', unsafe_allow_html=True)
    if chosen_s == "Import memory":
        mem_text = st.text_area("Paste study notes or prior memory to save into a Notebook", height=120)
        if st.button("Import into Notebook") and mem_text.strip():
            nb = create_notebook(sb, user.id, "Imported Memory")
            save_notebook(sb, nb["id"], "Imported Memory", mem_text.strip())
            st.success("Memory imported into a new Notebook!")

    elif chosen_s == "Your public links":
        st.caption("You currently have no public shared links. All chats and study items stay private under RLS.")

    elif chosen_s == "Send feedback":
        fb_text = st.text_area("Share feedback or report an issue", height=100)
        if st.button("Submit Feedback") and fb_text.strip():
            add_library_item(sb, user.id, "App Feedback", "Feedback", fb_text.strip())
            st.success("Feedback recorded!")

    elif chosen_s == "Help":
        st.write(f"**{APP_NAME} Help:** Use **New chat** for study sessions, **Notebooks** for long-form notes, **Library** for saved cards, and **Scheduled** for study reminders.")

    elif chosen_s == "Location":
        loc_val = st.text_input("Study Location / Timezone Context", value="Faisalabad, Punjab, Pakistan (PKT)")
        st.caption(f"Current location context: {loc_val}")

    elif chosen_s == "Chat History":
        st.write(f"Total saved chats: **{len(user_chats)}**")
        if st.button("Open Chat Workspace"):
            st.session_state["nav_section"] = "Chat"
            st.rerun()