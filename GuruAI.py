GEMLY AI — مساعد ألعاب (Streamlit + Gemini)
النسخة 2: صور + ذاكرة للمحادثة + موديل حديث + أخطاء واضحة.

شغّله بالأمر:  streamlit run gemly.py
"""

import io
import os

import streamlit as st
from google import genai
from google.genai import errors, types
from PIL import Image  # بتيجي مع streamlit، بنستخدمها بس لتصغير الصور

# ======================= إعدادات =======================
# لو جوجل نزّلت موديل أحدث، غيّر الاسم من السطر ده وبس
MODEL_NAME = "gemini-3.8-flash"

# أقصى عدد رسايل قديمة بتتبعت مع كل سؤال (علشان المحادثة متكبرش أوي)
MAX_HISTORY = 20

# أقصى طول للصورة بالبكسل (لقطة شاشة 4K مش محتاجة تتبعت بحجمها)
MAX_IMAGE_SIDE = 1400

st.set_page_config(
    page_title="GEMLY HUB",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="expanded",
)

languages = {
    "English": {"dir": "ltr", "align": "left", "news": "Latest Gaming News", "check": "Hardware Check",
                "lore": "Game Lore", "input": "Type your question or drop a screenshot...",
                "reply": "English"},
    "العربية": {"dir": "rtl", "align": "right", "news": "آخر أخبار الألعاب", "check": "فحص الجهاز",
                "lore": "حكاوي الألعاب", "input": "اكتب سؤالك أو ارفع لقطة شاشة من اللعبة...",
                "reply": "Arabic (Egyptian dialect, casual)"},
    "Deutsch": {"dir": "ltr", "align": "left", "news": "Gaming-News", "check": "Hardware-Check",
                "lore": "Spiele-Lore", "input": "Frage eingeben oder Screenshot anhängen...",
                "reply": "German"},
    "Français": {"dir": "ltr", "align": "left", "news": "Actualités Gaming", "check": "Vérification PC",
                 "lore": "Histoire du jeu", "input": "Écris ta question ou ajoute une capture...",
                 "reply": "French"},
    "日本語": {"dir": "ltr", "align": "left", "news": "ゲームニュース", "check": "スペック確認",
               "lore": "ゲームの物語", "input": "質問を入力、またはスクショを添付...",
               "reply": "Japanese"},
    "中文": {"dir": "ltr", "align": "left", "news": "游戏新闻", "check": "硬件检测",
             "lore": "游戏背景", "input": "输入问题，或附上截图...",
             "reply": "Chinese (Simplified)"},
    "Русский": {"dir": "ltr", "align": "left", "news": "Новости игр", "check": "Проверка ПК",
                "lore": "История игры", "input": "Напиши вопрос или прикрепи скриншот...",
                "reply": "Russian"},
    "Português": {"dir": "ltr", "align": "left", "news": "Notícias de Jogos", "check": "Verificar Hardware",
                  "lore": "Lore do Jogo", "input": "Escreve a pergunta ou anexa um print...",
                  "reply": "Portuguese"},
}

# ======================= الستايل (نفس اللوك النيون) =======================
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&family=Cairo:wght@400;700&display=swap');
    .stApp { background: #050510 url('https://www.transparenttextures.com/patterns/stardust.png'); color: white; font-family: 'Orbitron', 'Cairo', sans-serif; }
    [data-testid="stSidebar"] { background-color: #0b0b1e !important; border-right: 1px solid #1f1f3d; min-width: 380px !important; }
    .nav-button { background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(0, 255, 204, 0.4); border-radius: 12px; padding: 12px 18px; margin-bottom: 12px; display: flex; align-items: center; gap: 15px; color: #fff; transition: 0.3s; cursor: pointer; }
    .nav-button:hover { background: rgba(0, 255, 204, 0.15); border-color: #00ffcc; box-shadow: 0 0 15px #00ffcc88; }
    /* أزرار السايدبار بشكل الـ nav القديم */
    [data-testid="stSidebar"] div.stButton > button { background: rgba(255,255,255,0.05); border: 1px solid rgba(0,255,204,0.4); border-radius: 12px; color: #fff; padding: 10px 16px; width: 100%; text-align: left; transition: 0.3s; font-family: 'Orbitron','Cairo',sans-serif; font-size: 13px; }
    [data-testid="stSidebar"] div.stButton > button:hover { background: rgba(0,255,204,0.15); border-color: #00ffcc; box-shadow: 0 0 15px #00ffcc88; color: #fff; }
    .header-box { text-align: center; margin-top: -60px; }
    .title-g { font-size: 50px; font-weight: 700; color: #fff; text-shadow: 0 0 10px #00ffcc; }
    .title-ai { font-size: 50px; font-weight: 700; color: #ff00ff; text-shadow: 0 0 10px #ff00ff; }
    .tagline { color: #888; letter-spacing: 4px; font-size: 14px; margin-top: -10px; }
    .hero-container { border: 2px solid #00ffcc; border-radius: 20px; background-image: linear-gradient(rgba(0,0,0,0.4), rgba(0,0,0,0.4)), url('https://img.freepik.com/free-photo/robotic-arm-working-futuristic-factory_23-2151059345.jpg'); background-size: cover; background-color: #0b0b1e; height: 380px; position: relative; margin: 20px 0; }
    .hero-info { position: absolute; bottom: 20px; left: 20px; right: 20px; background: rgba(10, 25, 40, 0.85); backdrop-filter: blur(10px); border: 1px solid #00ffcc; border-radius: 15px; padding: 18px; }
    [data-testid="stChatMessage"] { background: rgba(255, 255, 255, 0.03) !important; border: 1px solid #1a1a3a !important; border-radius: 15px !important; }
    [data-testid="stChatMessage"] img { border-radius: 12px; border: 1px solid #1f1f3d; max-height: 320px; object-fit: contain; }
    .gemly-small { color: #7a7a9a; font-size: 12px; }
    </style>
    """, unsafe_allow_html=True)

# ======================= الحالة =======================
if "messages" not in st.session_state:
    st.session_state.messages = []      # كل رسالة: role + content + images + mode
if "answer_next" not in st.session_state:
    st.session_state.answer_next = False


# ======================= دوال مساعدة =======================
def shrink_image(data: bytes, mime: str):
    """بتصغّر الصورة قبل ما تتبعت، علشان أسرع وأرخص."""
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
        img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return data, mime  # لو فشلت، بنبعت الأصل زي ما هو


def image_parts(images):
    """بتحوّل الصور اللي في الرسالة لـ parts يفهمها Gemini."""
    parts = []
    for name, data, mime in images:
        small, small_mime = shrink_image(data, mime)
        parts.append(types.Part.from_bytes(data=small, mime_type=small_mime))
    return parts


def build_history(messages):
    """بتحوّل الرسايل القديمة لشكل يفهمه الموديل، علشان يفتكر المحادثة."""
    history = []
    for msg in messages:
        parts = image_parts(msg.get("images", []))
        if msg.get("content"):
            parts.append(types.Part.from_text(text=msg["content"]))
        if parts:
            role = "user" if msg["role"] == "user" else "model"
            history.append(types.Content(role=role, parts=parts))

    # التاريخ لازم يبدأ برسالة منك، مش من المساعد
    while history and history[0].role != "user":
        history.pop(0)

    return history[-MAX_HISTORY:]


def build_system_prompt(lang, spoiler, game, mode):
    """التعليمات اللي الموديل بيمشي عليها (الشخصية + قواعد الحرق + الصور)."""
    spoiler_rules = {
        "من غير حرق خالص": "Never reveal anything the player has not reached yet. No future bosses, no plot twists, no endings, no late-game names. If you don't know where they are, ask first.",
        "تلميحات بس": "Give escalating hints, one step at a time. Do not give the full solution unless the player asks twice. Never spoil story events ahead of where the player is.",
        "حل كامل": "You may give the full solution and a complete walkthrough, but still ask before revealing late-game story twists or endings.",
    }

    mode_rules = {
        "lore": "The player wants the story and lore of the game.",
        "bios": "The player wants character bios and who each character is.",
        "world": "The player wants the world history and timeline of the game.",
        "trivia": "The player wants fun facts and trivia about the game.",
        "news": "The player wants the latest gaming news of 2026.",
        "hardware": "The player wants a hardware/FPS check: estimate performance in 2026 games and suggest the settings that fit.",
        "level": "The player needs help getting through a level or a boss.",
    }

    return f"""You are GEMLY AI: a gaming lore expert and PC hardware specialist. Current year: 2026.

LANGUAGE: reply in {lang['reply']}, always, even if the player writes in another language.

SPOILER RULE: {spoiler_rules[spoiler]}

SCREENSHOTS: if the player sends an image, first say which game and which area/level it looks like and read any on-screen text (objective, map, HUD, item names). Then help step by step from that exact spot. If you are not sure which game it is, say so and ask instead of guessing.

HONESTY: if you don't know something (a game released after your knowledge, a specific level), say you are not sure and ask for details. Never invent item names, levels or numbers.

STYLE: short and direct, like a friend who plays a lot. No long lectures. Use bullet points for steps.

CONTEXT: game the player is playing = {game or 'not specified, ask if it matters'}.
TASK: {mode_rules.get(mode, 'Answer the player question.')}"""


def key_from_config():
    """المفتاح من secrets.toml أو من متغير البيئة (لو موجود)."""
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass  # مفيش ملف secrets خالص، عادي

    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    return key.strip() if key else None


def get_api_key():
    """الأول المفتاح المحفوظ، ولو مفيش نستخدم اللي مكتوب في السايدبار."""
    return key_from_config() or (st.session_state.get("typed_key") or "").strip() or None


def ask(text="", images=None, mode=None):
    """بتضيف رسالتك وبعدين تطلب من الصفحة ترد."""
    st.session_state.messages.append(
        {"role": "user", "content": text, "images": images or [], "mode": mode}
    )
    st.session_state.answer_next = True
    st.rerun()


def answer(lang, spoiler, game):
    """بتبعت المحادثة كلها للموديل وبتعرض الرد."""
    last = st.session_state.messages[-1]
    api_key = get_api_key()

    with st.chat_message("assistant"):
        if not api_key:
            st.warning("مفيش مفتاح Gemini. حطّه في `.streamlit/secrets.toml` (تحت في السايدبار الشرح).")
            if st.button("🔄 حاول تاني"):
                st.session_state.answer_next = True
                st.rerun()
            return

        try:
            with st.spinner("GEMLY بيفكر..."):
                client = genai.Client(api_key=api_key)

                # هنا السر: بنبعت التاريخ كله + رسالتك الجديدة
                chat = client.chats.create(
                    model=MODEL_NAME,
                    history=build_history(st.session_state.messages[:-1]),
                    config=types.GenerateContentConfig(
                        system_instruction=build_system_prompt(lang, spoiler, game, last.get("mode"))
                    ),
                )

                parts = image_parts(last.get("images", []))
                if last.get("content"):
                    parts.append(types.Part.from_text(text=last["content"]))
                response = chat.send_message(parts)

            text = response.text or ""
            if not text:
                reason = "unknown"
                if response.candidates:
                    reason = str(response.candidates[0].finish_reason)
                st.warning(f"الموديل رجّع رد فاضي (السبب: {reason}). جرّب تصيغ السؤال تاني.")
                return

            st.markdown(text)
            st.session_state.messages.append(
                {"role": "assistant", "content": text, "images": []}
            )

        except errors.APIError as e:
            # هنا بنوريك الخطأ الحقيقي، مش "Matrix Error"
            st.error(f"Gemini رجّع خطأ {e.code} — {e.message}")
            hints = {
                400: "غالبًا المفتاح غلط أو الاسم بتاع الموديل مش موجود. راجع المفتاح في secrets.toml.",
                403: "المفتاح مش مسموح له. اعمل مفتاح جديد من aistudio.google.com.",
                404: f"الموديل `{MODEL_NAME}` مش موجود لحسابك. غيّر الاسم فوق في أول الملف.",
                429: "وصلت لحد الاستخدام المجاني. استنى دقيقة وجرّب تاني.",
                500: "سيرفر جوجل مشغول. جرّب تاني بعد شوية.",
                503: "سيرفر جوجل مشغول. جرّب تاني بعد شوية.",
            }
            st.info(hints.get(e.code, "شوف نص الخطأ فوق."))
        except Exception as e:
            # أي خطأ تاني بيظهر بنوعه ونصه
            st.error(f"{type(e).__name__}: {e}")


# ======================= السايدبار =======================
with st.sidebar:
    st.markdown("<h2 style='color:#00ffcc; text-align:center;'>🕹️ GEMLY <span style='color:#ff00ff;'>HUB</span></h2>", unsafe_allow_html=True)
    sel_lang = st.selectbox("🌐 Select Dimension Language", list(languages.keys()))
    l_info = languages[sel_lang]

    st.markdown("---")
    game = st.text_input("🎮 اللعبة اللي بتلعبها", placeholder="مثال: Elden Ring")
    spoiler = st.radio(
        "🛡️ مستوى الحرق",
        ["من غير حرق خالص", "تلميحات بس", "حل كامل"],
        index=1,
        help="ده اللي بيمنع الموديل يحكيلك أحداث لسه موصلتهاش.",
    )

    st.markdown("---")
    # زراير الشغل الحقيقي (قبل كده كانت divs مش بتعمل حاجة)
    if st.button("📖 Game Lore & Stories", use_container_width=True):
        ask(f"احكيلي قصة {game or 'اللعبة اللي بلعبها'} من غير حرق.", mode="lore")
    if st.button("👤 Character Bios", use_container_width=True):
        ask(f"عرّفني على شخصيات {game or 'اللعبة اللي بلعبها'} المهمة من غير حرق.", mode="bios")
    if st.button("🗺️ World History", use_container_width=True):
        ask(f"اشرحلي عالم وتاريخ {game or 'اللعبة اللي بلعبها'} من غير حرق.", mode="world")
    if st.button("❓ Game Trivia", use_container_width=True):
        ask(f"قولي حقائق وطرائف عن {game or 'اللعبة اللي بلعبها'}.", mode="trivia")
    if st.button("📰 Global News", use_container_width=True):
        ask("إيه آخر أخبار الألعاب في 2026؟", mode="news")

    st.markdown("---")
    st.markdown(f"### 💻 {l_info['check']}")
    gpu = st.text_input("GPU Name:", placeholder="e.g. Intel HD 4600")
    if st.button("Analyze FPS", use_container_width=True):
        ask(f"عندي كارت {gpu or 'مش متأكد'} — أقدر أجيب كام فريم في ألعاب 2026؟ وإيه أفضل إعدادات؟", mode="hardware")

    st.markdown("---")
    if st.button("🗑️ Clear Archive", use_container_width=True):
        st.session_state.messages = []
        st.session_state.answer_next = False
        st.rerun()

    # خانة المفتاح: بتظهر بس لو مفيش secrets ولا متغير بيئة
    if not key_from_config():
        st.text_input("🔑 مفتاح Gemini (مؤقت)", type="password", key="typed_key")
        st.markdown(
            "<div class='gemly-small'>الأفضل تحطه في ملف <b>.streamlit/secrets.toml</b> جنب التطبيق:<br>"
            "<code>GEMINI_API_KEY = \"مفتاحك\"</code></div>",
            unsafe_allow_html=True,
        )

    st.markdown("""<div style='display:flex; align-items:center; gap:12px; margin-top:20px;'>
            <img src='https://avatars.githubusercontent.com/u/1?v=4' width='45' style='border-radius:50%; border:2px solid #ff00ff;'>
            <div><b>Ziad Zaza</b><br><small style='color:#00ffcc;'>Dev & Gamer</small></div>
        </div>""", unsafe_allow_html=True)

# ======================= الصفحة =======================
st.markdown("""<div class="header-box"><span class="title-g">GEMLY </span><span class="title-ai">AI</span><p class="tagline">Built by a gamer, for gamers</p></div>""", unsafe_allow_html=True)
st.markdown("""<div class="hero-container"><div class="hero-info"><h3 style="color:#00ffcc; margin:0;">GEMLY STORIES: THE FORGOTTEN ARCANA</h3><p style="color:#00ffcc; font-size:14px; margin:5px 0;">- Chapter 1: The First Resonance.</p><p style="color:#eee; font-size:12px;">ارفع لقطة شاشة من أي مرحلة، و GEMLY هيقراها ويمشيك فيها خطوة خطوة.</p></div></div>""", unsafe_allow_html=True)

# لو اللغة عربي، بنلف المحادثة كلها من اليمين للشمال
if l_info["dir"] == "rtl":
    st.markdown("<style>[data-testid='stChatMessage']{direction:rtl;text-align:right;}</style>", unsafe_allow_html=True)

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        for name, data, mime in msg.get("images", []):
            st.image(data, caption=name)
        if msg.get("content"):
            st.markdown(msg["content"])

# الرد على آخر رسالة
if st.session_state.answer_next and st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    st.session_state.answer_next = False
    answer(l_info, spoiler, game)

# صندوق الكتابة + رفع صورة
submission = st.chat_input(
    l_info["input"],
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp"],
)
if submission:
    text = (submission.text or "").strip()
    images = []
    for f in submission.files or []:
        images.append((f.name, f.getvalue(), f.type or "image/png"))
    if text or images:
        ask(text, images=images, mode="level" if images else None)

st.markdown(f"<div class='nav-button'>📰 {l_info['news']}</div>", unsafe_allow_html=True)
st.markdown(f"<div class='nav-button'>📖 {l_info['lore']}</div>", unsafe_allow_html=True)
