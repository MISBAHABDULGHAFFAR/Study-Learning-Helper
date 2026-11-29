from datetime import date, datetime, time as dt_time, timezone
import time
from google import genai
from google.genai import errors, types
import streamlit as st
from supabase import Client, create_client

st.set_page_config(page_title="AI Study Workspace", layout="wide")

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
    st.caption("Sign in or create an account to save your chats, notebooks, library, and study schedule.")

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

# --- Gemini-Inspired Sidebar ---
with st.sidebar:
    st.markdown("### Study Workspace")
    st.caption(f"{user.email} · `{plan}` ({usage_today}/{limit} today)")

    if st.button("New chat", icon="✏️", use_container_width=True):
        new_c = create_chat(sb, user.id)
        st.session_state["active_chat_id"] = new_c["id"]
        st.session_state["nav_section"] = "Chat"
        st.rerun()

    for sec_label, sec_key, sec_icon in [
        ("Library", "Library", "📚"),
        ("Images", "Images", "🖼️"),
        ("Scheduled", "Scheduled", "⏰"),
        ("Students", "Students", "🎓"),
    ]:
        if st.button(sec_label, icon=sec_icon, use_container_width=True):
            st.session_state["nav_section"] = sec_key
            st.rerun()

    st.divider()

    # Notebooks section
    nb_choice = st.selectbox(
        "Workspace",
        ["Notebooks", "Chats"],
        index=0 if st.session_state.get("nav_section") == "Notebooks" else 1,
        label_visibility="collapsed",
    )
    if nb_choice == "Notebooks" and st.session_state["nav_section"] != "Notebooks":
        st.session_state["nav_section"] = "Notebooks"
        st.rerun()

    if st.button("New notebook", icon="➕", use_container_width=True):
        created_nb = create_notebook(sb, user.id, "New Study Notebook")
        st.session_state["active_notebook_id"] = created_nb["id"]
        st.session_state["nav_section"] = "Notebooks"
        st.rerun()

    if user_notebooks:
        for nb in user_notebooks:
            nb_title = nb.get("title") or "Untitled Notebook"
            if st.button(nb_title, key=f"nb_btn_{nb['id']}", use_container_width=True):
                st.session_state["active_notebook_id"] = nb["id"]
                st.session_state["nav_section"] = "Notebooks"
                st.rerun()

    st.divider()
    st.subheader("Recent Chats")
    for c in user_chats:
        chat_title = c.get("title") or "New Study Chat"
        is_current = (c["id"] == st.session_state["active_chat_id"]) and (
            st.session_state["nav_section"] == "Chat"
        )
        prefix = "▸ " if is_current else ""
        if st.button(f"{prefix}{chat_title}", key=f"chat_btn_{c['id']}", use_container_width=True):
            st.session_state["active_chat_id"] = c["id"]
            st.session_state["nav_section"] = "Chat"
            st.rerun()

    st.divider()
    if st.session_state.get("last_timing"):
        st.caption(st.session_state["last_timing"])
    if st.button("Sign Out", use_container_width=True):
        sb.auth.sign_out()
        st.session_state.clear()
        st.rerun()

section = st.session_state["nav_section"]

# --- Section 1: Chat ---
if section == "Chat":
    active_chat = next(c for c in user_chats if c["id"] == st.session_state["active_chat_id"])
    messages: list[dict] = list(active_chat.get("messages") or [])
    current_title = active_chat.get("title") or "New Study Chat"

    st.title(current_title)

    col_rename, col_clear, col_del = st.columns([4, 1, 1])
    with col_rename:
        with st.popover("Rename Chat"):
            new_title_val = st.text_input("Chat name", value=current_title, key="rename_chat_input")
            if st.button("Save Name", key="save_rename_btn"):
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

    prompt = st.chat_input("Ask a study question, request flashcards, or break down a topic...")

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

# --- Section 2: Notebooks ---
elif section == "Notebooks":
    st.title("Notebooks")
    user_notebooks = list_notebooks(sb, user.id)
    if not user_notebooks:
        user_notebooks = [create_notebook(sb, user.id, "Study Notes")]
        st.session_state["active_notebook_id"] = user_notebooks[0]["id"]

    active_nb = next(
        (n for n in user_notebooks if n["id"] == st.session_state.get("active_notebook_id")),
        user_notebooks[0],
    )
    nb_title_input = st.text_input("Notebook Title", value=active_nb.get("title", ""), key="nb_title_field")
    nb_notes_input = st.text_area(
        "Study Notes",
        value=active_nb.get("notes_text", ""),
        height=360,
        key="nb_notes_field",
    )
    if st.button("Save Notebook", type="primary"):
        save_notebook(sb, active_nb["id"], nb_title_input.strip() or "Untitled Notebook", nb_notes_input)
        st.success("Notebook saved!")
        st.rerun()

# --- Section 3: Library ---
elif section == "Library":
    st.title("Study Library")
    with st.form("add_library_form"):
        topic = st.text_input("Topic")
        goal = st.selectbox("Goal", ["Summary", "Flashcards", "Practice Questions", "Formula Sheet"])
        content = st.text_area("Study Content", height=160)
        submitted = st.form_submit_button("Add to Library")
    if submitted and topic.strip() and content.strip():
        add_library_item(sb, user.id, topic.strip(), goal, content.strip())
        st.success("Added to Library!")
        st.rerun()

    items = list_library_items(sb, user.id)
    if not items:
        st.info("No saved study items yet. Save any assistant reply from Chat or add one above.")
    for item in items:
        with st.expander(f"{item['topic']} · {item['goal']}"):
            st.markdown(item["content"])

# --- Section 4: Images ---
elif section == "Images":
    st.title("Study Diagrams & Images")
    st.caption("Generate visual diagrams or concept illustrations for your study topics.")
    img_prompt = st.text_input("Describe the diagram or study visual you want")
    if st.button("Generate Image", type="primary") and img_prompt.strip():
        if usage_today >= limit:
            st.warning(f"Daily limit reached ({usage_today}/{limit} on `{plan}` plan).")
            st.stop()
        try:
            result = gemini.models.generate_images(
                model=IMAGE_MODEL_NAME,
                prompt=f"Clean educational study diagram, clear labels, high clarity: {img_prompt.strip()}",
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

# --- Section 5: Scheduled ---
elif section == "Scheduled":
    st.title("Scheduled Study Sessions")
    with st.form("schedule_form"):
        sched_topic = st.text_input("Study Topic")
        sched_goal = st.selectbox("Session Goal", ["Explain", "Quiz / Practice", "Review Notes", "Flashcards"])
        col_d, col_t = st.columns(2)
        with col_d:
            sched_date = st.date_input("Date", value=date.today())
        with col_t:
            sched_time = st.time_input("Time", value=dt_time(18, 0))
        sched_submit = st.form_submit_button("Schedule Session")

    if sched_submit and sched_topic.strip():
        dt_combined = datetime.combine(sched_date, sched_time).replace(tzinfo=timezone.utc).isoformat()
        add_scheduled_item(sb, user.id, sched_topic.strip(), sched_goal, dt_combined)
        st.success("Study session scheduled!")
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

# --- Section 6: Students ---
elif section == "Students":
    st.title("Student Study Mode & Plans")
    st.write(f"**Account:** {user.email}")
    st.write(f"**Current Plan:** `{plan}` · **Daily Usage:** `{usage_today}/{limit}`")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.subheader("Free")
        st.write("20 daily study requests")
        st.write("Saved chats & notebooks")
    with col2:
        st.subheader("Student")
        st.write("100 daily study requests")
        st.write("Priority study & quiz tools")
    with col3:
        st.subheader("Pro")
        st.write("500 daily study requests")
        st.write("Full workspace & diagrams")