"""
GEMLY AI — مساعد ألعاب (Streamlit + Gemini)
النسخة 3: كل الزراير بترد، كل الكلام من القاموس، واللوك بقى عمل فني.

شغّله بالأمر:  streamlit run GuruAI.py
"""

import html
import io
import os
import random
import time

import streamlit as st
from google import genai
from google.genai import errors, types
from PIL import Image

# ======================= إعدادات =======================
# لو جوجل نزّلت موديل أحدث، غيّر الاسم من السطرين دول وبس
MODEL_NAME = "gemini-3.8-flash"        # الموديل الأساسي
FALLBACK_MODEL = "gemini-3.6-flash"    # لو الأساسي زحم أو وقع، بنروح على ده

# جوجل بترجّع 503 UNAVAILABLE وقت الزحمة، فبنستنى شوية ونحاول تاني بدل ما نسيب الشاشة واقفة
RETRY_ATTEMPTS = 3        # عدد المحاولات على كل موديل
RETRY_BASE_SECONDS = 1.0  # أول انتظار، وبعده بيتضاعف (1s, 2s, 4s) + عشوائية صغيرة

MAX_HISTORY = 20        # أقصى عدد رسايل قديمة بتتبعت مع كل سؤال (نص بس)
MAX_IMAGE_SIDE = 1400   # أقصى طول للصورة بالبكسل (بتتصغّر مرة واحدة وقت الإضافة)

# ===== السرعة =====
# 3.8 Flash افتراضيًا بيفكر على MEDIUM، وده اللي كان بيخلي كل رد ياخد دقيقتين.
# الأزرار الخفيفة والدردشة: تفكير LOW + سقف للرد. الحكاوي ولقطات الشاشة: MEDIUM زي ما هو.
THINK_FAST = "low"
THINK_DEEP = "medium"
DEEP_MODES = {"lore", "bios", "world", "level"}
MAX_TOKENS_FAST = 2000
MAX_TOKENS_DEEP = 8192

st.set_page_config(
    page_title="GEMLY HUB",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ======================= قاموس اللغات =======================
# كل كلمة بتظهر على الشاشة موجودة هنا. لو عايز تغيّر أي نص، غيّره من هنا وبس.
L = {
    "English": dict(
        dir="ltr", reply="English",
        nav_lang="Language", nav_game="Game you're playing", nav_spoiler="Spoiler level",
        spoiler_help="Keeps the model from telling you events you haven't reached yet.",
        sp=["No spoilers", "Hints only", "Full solution"],
        sec_story="Story & Lore",
        m_lore="Game Lore & Stories", m_bios="Character Bios", m_world="World History",
        m_trivia="Game Trivia", m_news="Global News",
        sec_hw="Hardware Check", gpu_label="GPU name",
        gpu_help="Write the model of your graphics card.", btn_fps="Analyze FPS",
        sec_tools="Archive", btn_clear="Clear chat",
        sec_key="Gemini key", key_label="Key (temporary)",
        key_help="Only needed if it isn't set in Secrets.",
        btn_test="Test connection", key_ok="Key found", key_missing="No key yet",
        role="Dev & Gamer", tagline="Built by a gamer, for gamers",
        hero_kicker="CHAPTER 01 · THE FIRST RESONANCE",
        hero_sub="Drop a screenshot from any level. GEMLY reads it and walks you through, step by step.",
        pill1="Screenshot read", pill2="No spoilers", pill3="8 languages",
        feat1_t="Screenshot → solution", feat1_d="Send a frame from the game and get the exact next move.",
        feat2_t="Spoiler shield", feat2_d="Three levels, from quiet hints to the full solution.",
        feat3_t="Memory", feat3_d="GEMLY remembers the whole conversation, not just your last line.",
        sec_chat="Transmission log", input_ph="Type your question or drop a screenshot...",
        empty_state="Nothing here yet. Pick a button in the sidebar, or just ask.",
        footer="GEMLY v3 · built by Ziad refay · Gemini 3.8 Flash",
        setup_title="The Gemini key isn't set yet",
        setup_step1="Open your app on share.streamlit.io → Settings → Secrets.",
        setup_step2='Paste this line in the Secrets box: GEMINI_API_KEY = "your key"',
        setup_step3="Save. The app restarts on its own and every button starts working.",
        setup_getkey="Get a free key from Google AI Studio → API keys.",
        setup_note="Or type the key in the sidebar field for a quick test.",
        gpu_need="Write the name of your graphics card first, then press Analyze FPS.",
        notice_nokey="I can't answer yet: the Gemini key isn't set. The steps are right above.",
        retry="Try again", tech="Technical details", source_live="Grounded with Google Search.",
        err_key="The key is wrong or has been stopped.",
        err_403="This key isn't allowed to use the API.",
        err_404="The model name isn't available on this key.",
        err_429="Free-tier limit reached. Wait a minute and try again.",
        err_5xx="Google's server is busy. Try again in a moment.",
        err_net="Couldn't reach Google. Check the connection and try again.",
        err_empty="The model returned an empty answer.", err_other="Something went wrong.",
    ),
    "العربية": dict(
        dir="rtl", reply="Arabic (Egyptian dialect, casual)",
        nav_lang="اللغة", nav_game="اللعبة اللي بتلعبها", nav_spoiler="مستوى الحرق",
        spoiler_help="بيمنع الموديل يحكيلك أحداث لسه موصلتهاش.",
        sp=["من غير حرق خالص", "تلميحات بس", "حل كامل"],
        sec_story="القصص والحكاوي",
        m_lore="حكاوي الألعاب", m_bios="شخصيات اللعبة", m_world="تاريخ عالم اللعبة",
        m_trivia="طرائف وخفايف", m_news="آخر أخبار الألعاب",
        sec_hw="فحص الجهاز", gpu_label="اسم الكارت",
        gpu_help="اكتب موديل كارت الشاشة اللي عندك.", btn_fps="احسب الفريمات",
        sec_tools="الأرشيف", btn_clear="امسح المحادثة",
        sec_key="مفتاح Gemini", key_label="المفتاح (مؤقت)",
        key_help="محتاجه بس لو مش متسجل في Secrets.",
        btn_test="اختبر الاتصال", key_ok="المفتاح متسجل", key_missing="مفيش مفتاح لسه",
        role="مطوّر ولاعب", tagline="من لاعب، لِلاعبين",
        hero_kicker="الفصل الأول · الرنين الأول",
        hero_sub="ارفع لقطة شاشة من أي مرحلة، و GEMLY هيقراها ويمشيك فيها خطوة خطوة.",
        pill1="قراءة اللقطات", pill2="من غير حرق", pill3="٨ لغات",
        feat1_t="لقطة ← حل", feat1_d="ابعت صورة من اللعبة، وخد الخطوة اللي بعدها بالظبط.",
        feat2_t="درع الحرق", feat2_d="تلات مستويات، من تلميحات خفيفة لحل كامل.",
        feat3_t="ذاكرة", feat3_d="GEMLY فاكر المحادثة كلها، مش آخر سطر بس.",
        sec_chat="سجل المحادثة", input_ph="اكتب سؤالك أو ارفع لقطة شاشة...",
        empty_state="لسه مفيش حاجة هنا. دوس زرار من اللي على الجنب، أو اسألني على طول.",
        footer="GEMLY v3 · عملها Ziad refay · Gemini 3.8 Flash",
        setup_title="مفتاح Gemini لسه مش متسجل",
        setup_step1="افتح التطبيق على share.streamlit.io ← Settings ← Secrets.",
        setup_step2='الصق السطر ده في خانة Secrets: GEMINI_API_KEY = "مفتاحك"',
        setup_step3="احفظ. التطبيق هيعيد التشغيل لوحده وكل الزراير هتشتغل.",
        setup_getkey="هات مفتاح مجاني من Google AI Studio ← API keys.",
        setup_note="أو اكتب المفتاح في خانة السايدبار تحت، للتجربة السريعة.",
        gpu_need="اكتب اسم الكارت الأول، وبعدين دوس «احسب الفريمات».",
        notice_nokey="لسه مقدرش أرد: مفتاح Gemini مش متسجل. الخطوات فوق بالظبط.",
        retry="جرّب تاني", tech="التفاصيل التقنية", source_live="الرد ده مبني على بحث جوجل.",
        err_key="المفتاح غلط أو متوقف.",
        err_403="المفتاح ده مش مسموح له يستخدم الـ API.",
        err_404="اسم الموديل مش متاح على المفتاح ده.",
        err_429="وصلت لحد الاستخدام المجاني. استنى دقيقة وجرّب تاني.",
        err_5xx="سيرفر جوجل مشغول. جرّب بعد لحظة.",
        err_net="مش عارف أوصل لجوجل. اتأكد من النت وجرّب تاني.",
        err_empty="الموديل رجّع رد فاضي.", err_other="حصلت مشكلة.",
    ),
    "Deutsch": dict(
        dir="ltr", reply="German",
        nav_lang="Sprache", nav_game="Dein Spiel", nav_spoiler="Spoiler-Level",
        spoiler_help="Hält das Modell davon ab, dir Ereignisse zu verraten, die du noch nicht erreicht hast.",
        sp=["Keine Spoiler", "Nur Hinweise", "Komplettlösung"],
        sec_story="Story & Lore",
        m_lore="Lore & Geschichten", m_bios="Charaktere", m_world="Weltgeschichte",
        m_trivia="Spiele-Trivia", m_news="Gaming-News",
        sec_hw="Hardware-Check", gpu_label="Name der Grafikkarte",
        gpu_help="Trag das Modell deiner Grafikkarte ein.", btn_fps="FPS schätzen",
        sec_tools="Archiv", btn_clear="Chat löschen",
        sec_key="Gemini-Schlüssel", key_label="Schlüssel (temporär)",
        key_help="Nur nötig, wenn er nicht in den Secrets steht.",
        btn_test="Verbindung testen", key_ok="Schlüssel gefunden", key_missing="Noch kein Schlüssel",
        role="Dev & Gamer", tagline="Von einem Gamer, für Gamer",
        hero_kicker="KAPITEL 01 · DIE ERSTE RESONANZ",
        hero_sub="Lade einen Screenshot aus jedem Level hoch. GEMLY liest ihn und führt dich Schritt für Schritt.",
        pill1="Screenshot-Lesen", pill2="Keine Spoiler", pill3="8 Sprachen",
        feat1_t="Screenshot → Lösung", feat1_d="Schick ein Bild aus dem Spiel und bekomm den nächsten Schritt.",
        feat2_t="Spoiler-Schild", feat2_d="Drei Stufen, von leisen Hinweisen bis zur Komplettlösung.",
        feat3_t="Gedächtnis", feat3_d="GEMLY erinnert sich an das ganze Gespräch, nicht nur an die letzte Zeile.",
        sec_chat="Übertragungsprotokoll", input_ph="Frage eingeben oder Screenshot anhängen...",
        empty_state="Noch nichts hier. Nimm einen Button in der Seitenleiste oder frag einfach.",
        footer="GEMLY v3 · von Ziad refay · Gemini 3.8 Flash",
        setup_title="Der Gemini-Schlüssel fehlt noch",
        setup_step1="Öffne deine App auf share.streamlit.io → Settings → Secrets.",
        setup_step2='Füge diese Zeile ins Secrets-Feld ein: GEMINI_API_KEY = "dein Schlüssel"',
        setup_step3="Speichern. Die App startet neu und alle Buttons funktionieren.",
        setup_getkey="Kostenlosen Schlüssel holen: Google AI Studio → API keys.",
        setup_note="Oder tippe den Schlüssel unten in der Seitenleiste ein, zum Testen.",
        gpu_need="Schreib zuerst den Namen deiner Grafikkarte, dann FPS schätzen.",
        notice_nokey="Ich kann noch nicht antworten: der Gemini-Schlüssel fehlt. Die Schritte stehen direkt darüber.",
        retry="Nochmal versuchen", tech="Technische Details", source_live="Mit Google Search belegt.",
        err_key="Der Schlüssel ist falsch oder wurde gestoppt.",
        err_403="Dieser Schlüssel darf die API nicht nutzen.",
        err_404="Der Modellname ist für diesen Schlüssel nicht verfügbar.",
        err_429="Free-Tier-Limit erreicht. Warte eine Minute.",
        err_5xx="Googles Server ist beschäftigt. Gleich nochmal.",
        err_net="Google ist nicht erreichbar. Verbindung prüfen.",
        err_empty="Das Modell hat eine leere Antwort geliefert.", err_other="Etwas ist schiefgelaufen.",
    ),
    "Français": dict(
        dir="ltr", reply="French",
        nav_lang="Langue", nav_game="Le jeu auquel tu joues", nav_spoiler="Niveau de spoiler",
        spoiler_help="Empêche le modèle de te raconter des événements que tu n'as pas encore atteints.",
        sp=["Aucun spoiler", "Indices seulement", "Solution complète"],
        sec_story="Histoire & lore",
        m_lore="Lore & histoires", m_bios="Personnages", m_world="Histoire du monde",
        m_trivia="Anecdotes", m_news="Actualités gaming",
        sec_hw="Vérification PC", gpu_label="Nom de la carte graphique",
        gpu_help="Indique le modèle de ta carte graphique.", btn_fps="Estimer les FPS",
        sec_tools="Archives", btn_clear="Effacer la discussion",
        sec_key="Clé Gemini", key_label="Clé (temporaire)",
        key_help="Utile seulement si elle n'est pas dans les Secrets.",
        btn_test="Tester la connexion", key_ok="Clé trouvée", key_missing="Pas encore de clé",
        role="Dev & Gamer", tagline="Par un gamer, pour les gamers",
        hero_kicker="CHAPITRE 01 · LA PREMIÈRE RÉSONANCE",
        hero_sub="Envoie une capture de n'importe quel niveau. GEMLY la lit et t'avance pas à pas.",
        pill1="Lecture des captures", pill2="Sans spoiler", pill3="8 langues",
        feat1_t="Capture → solution", feat1_d="Envoie une image du jeu, récupère le prochain pas exact.",
        feat2_t="Bouclier anti-spoiler", feat2_d="Trois niveaux, des indices discrets à la solution complète.",
        feat3_t="Mémoire", feat3_d="GEMLY se souvient de toute la discussion, pas juste de ta dernière ligne.",
        sec_chat="Journal de transmission", input_ph="Écris ta question ou ajoute une capture...",
        empty_state="Rien ici pour l'instant. Prends un bouton dans la barre latérale, ou demande.",
        footer="GEMLY v3 · par Ziad refay · Gemini 3.8 Flash",
        setup_title="La clé Gemini n'est pas encore réglée",
        setup_step1="Ouvre ton app sur share.streamlit.io → Settings → Secrets.",
        setup_step2='Colle cette ligne dans le champ Secrets : GEMINI_API_KEY = "ta clé"',
        setup_step3="Enregistre. L'app redémarre et tous les boutons marchent.",
        setup_getkey="Clé gratuite dans Google AI Studio → API keys.",
        setup_note="Ou tape la clé dans la barre latérale pour tester.",
        gpu_need="Écris d'abord le nom de ta carte graphique, puis Estimer les FPS.",
        notice_nokey="Je ne peux pas encore répondre : la clé Gemini manque. Les étapes sont juste au-dessus.",
        retry="Réessayer", tech="Détails techniques", source_live="Appuyé par Google Search.",
        err_key="La clé est fausse ou a été arrêtée.",
        err_403="Cette clé n'a pas accès à l'API.",
        err_404="Le nom du modèle n'est pas disponible pour cette clé.",
        err_429="Limite gratuite atteinte. Attends une minute.",
        err_5xx="Le serveur de Google est occupé. Réessaie dans un instant.",
        err_net="Impossible de joindre Google. Vérifie la connexion.",
        err_empty="Le modèle a renvoyé une réponse vide.", err_other="Quelque chose a cassé.",
    ),
    "日本語": dict(
        dir="ltr", reply="Japanese",
        nav_lang="言語", nav_game="プレイ中のゲーム", nav_spoiler="ネタバレ度",
        spoiler_help="まだ到達していない出来事を明かさないようにします。",
        sp=["ネタバレなし", "ヒントのみ", "完全攻略"],
        sec_story="物語と伝承",
        m_lore="ゲームの物語", m_bios="キャラクター紹介", m_world="世界の歴史",
        m_trivia="ゲーム雑学", m_news="最新ニュース",
        sec_hw="スペック確認", gpu_label="GPU名",
        gpu_help="グラフィックボードの型番を入力してください。", btn_fps="FPSを推定",
        sec_tools="アーカイブ", btn_clear="会話を消去",
        sec_key="Geminiキー", key_label="キー（一時）",
        key_help="Secrets に入っていない場合だけ必要です。",
        btn_test="接続をテスト", key_ok="キーあり", key_missing="キーがまだ無い",
        role="開発者 & ゲーマー", tagline="ゲーマーが、ゲーマーのために",
        hero_kicker="第01章 · 最初の共鳴",
        hero_sub="どのステージのスクショでも送ってください。GEMLYが読み取って一歩ずつ案内します。",
        pill1="スクショ解析", pill2="ネタバレなし", pill3="8言語",
        feat1_t="スクショ → 攻略", feat1_d="ゲームの画面を送ると、次の一手が返ってきます。",
        feat2_t="ネタバレ防止", feat2_d="さりげないヒントから完全攻略まで三段階。",
        feat3_t="記憶", feat3_d="最後の一行だけでなく、会話全体を覚えています。",
        sec_chat="通信ログ", input_ph="質問を入力、またはスクショを添付...",
        empty_state="まだ何もありません。サイドバーのボタンを押すか、そのまま質問してください。",
        footer="GEMLY v3 · 制作 Ziad refay · Gemini 3.8 Flash",
        setup_title="Geminiキーがまだ設定されていません",
        setup_step1="share.streamlit.io でアプリを開き → Settings → Secrets。",
        setup_step2='Secrets欄にこの行を貼り付け：GEMINI_API_KEY = "あなたのキー"',
        setup_step3="保存すると自動で再起動し、すべてのボタンが動きます。",
        setup_getkey="Google AI Studio → API keys で無料のキーを取得。",
        setup_note="サイドバーの欄にキーを直接入れても試せます。",
        gpu_need="先にGPUの型番を入力してから「FPSを推定」を押してください。",
        notice_nokey="まだ答えられません：Geminiキーが未設定です。手順はすぐ上にあります。",
        retry="もう一度", tech="技術的な詳細", source_live="Google検索で裏付け済み。",
        err_key="キーが間違っているか停止されています。",
        err_403="このキーはAPIを使えません。",
        err_404="このキーではモデル名が使えません。",
        err_429="無料枠の上限です。1分待ってください。",
        err_5xx="Googleのサーバーが混雑しています。少し後で。",
        err_net="Googleに接続できません。通信を確認してください。",
        err_empty="モデルの返答が空でした。", err_other="問題が発生しました。",
    ),
    "中文": dict(
        dir="ltr", reply="Chinese (Simplified)",
        nav_lang="语言", nav_game="正在玩的游戏", nav_spoiler="剧透程度",
        spoiler_help="防止模型说出你还没到达的剧情。",
        sp=["无剧透", "仅提示", "完整攻略"],
        sec_story="剧情与传说",
        m_lore="游戏剧情", m_bios="角色介绍", m_world="世界历史",
        m_trivia="游戏趣闻", m_news="最新资讯",
        sec_hw="硬件检测", gpu_label="显卡型号",
        gpu_help="填写你的显卡型号。", btn_fps="估算帧数",
        sec_tools="存档", btn_clear="清空对话",
        sec_key="Gemini 密钥", key_label="密钥（临时）",
        key_help="只有在 Secrets 里没设置时才需要。",
        btn_test="测试连接", key_ok="已找到密钥", key_missing="还没有密钥",
        role="开发者 & 玩家", tagline="玩家做，给玩家用",
        hero_kicker="第一章 · 第一次共鸣",
        hero_sub="上传任意关卡的截图，GEMLY 会读懂它并一步步带你走。",
        pill1="读截图", pill2="不剧透", pill3="8 种语言",
        feat1_t="截图 → 攻略", feat1_d="发一张游戏画面，拿回下一步该怎么走。",
        feat2_t="防剧透护盾", feat2_d="三档，从轻提示到完整攻略。",
        feat3_t="记忆", feat3_d="GEMLY 记得整段对话，不只是你最后一句。",
        sec_chat="传输记录", input_ph="输入问题，或附上截图...",
        empty_state="这里还是空的。点侧边栏的按钮，或者直接问我。",
        footer="GEMLY v3 · 作者 Ziad refay · Gemini 3.8 Flash",
        setup_title="还没设置 Gemini 密钥",
        setup_step1="在 share.streamlit.io 打开应用 → Settings → Secrets。",
        setup_step2='把这一行粘贴到 Secrets 里：GEMINI_API_KEY = "你的密钥"',
        setup_step3="保存后应用会自动重启，所有按钮都能用。",
        setup_getkey="在 Google AI Studio → API keys 免费领取密钥。",
        setup_note="也可以先把密钥填在侧边栏里试试。",
        gpu_need="先写下你的显卡型号，再点「估算帧数」。",
        notice_nokey="暂时还答不了：Gemini 密钥没设置。步骤就在上面。",
        retry="重试", tech="技术细节", source_live="已用 Google 搜索核实。",
        err_key="密钥不对或已停用。",
        err_403="这个密钥无权使用 API。",
        err_404="这个密钥用不了该模型名。",
        err_429="免费额度用完了，等一分钟再试。",
        err_5xx="Google 服务器繁忙，稍后再试。",
        err_net="连不上 Google，检查网络。",
        err_empty="模型返回了空回答。", err_other="出了点问题。",
    ),
    "Русский": dict(
        dir="ltr", reply="Russian",
        nav_lang="Язык", nav_game="Твоя игра", nav_spoiler="Уровень спойлеров",
        spoiler_help="Не даёт модели рассказывать о событиях, до которых ты не дошёл.",
        sp=["Без спойлеров", "Только подсказки", "Полное решение"],
        sec_story="История и лор",
        m_lore="Лор и истории", m_bios="Персонажи", m_world="История мира",
        m_trivia="Факты об играх", m_news="Новости игр",
        sec_hw="Проверка ПК", gpu_label="Название видеокарты",
        gpu_help="Напиши модель своей видеокарты.", btn_fps="Оценить FPS",
        sec_tools="Архив", btn_clear="Очистить чат",
        sec_key="Ключ Gemini", key_label="Ключ (временно)",
        key_help="Нужен, только если его нет в Secrets.",
        btn_test="Проверить связь", key_ok="Ключ найден", key_missing="Ключа пока нет",
        role="Разработчик и геймер", tagline="От геймера для геймеров",
        hero_kicker="ГЛАВА 01 · ПЕРВЫЙ РЕЗОНАНС",
        hero_sub="Пришли скриншот с любого уровня. GEMLY прочитает его и проведёт по шагам.",
        pill1="Чтение скриншотов", pill2="Без спойлеров", pill3="8 языков",
        feat1_t="Скриншот → решение", feat1_d="Отправь кадр из игры и получи точный следующий шаг.",
        feat2_t="Щит от спойлеров", feat2_d="Три уровня: от мягких подсказок до полного решения.",
        feat3_t="Память", feat3_d="GEMLY помнит весь разговор, а не только последнюю строку.",
        sec_chat="Журнал связи", input_ph="Напиши вопрос или прикрепи скриншот...",
        empty_state="Здесь пока пусто. Нажми кнопку слева или просто спроси.",
        footer="GEMLY v3 · сделал Ziad refay · Gemini 3.8 Flash",
        setup_title="Ключ Gemini ещё не задан",
        setup_step1="Открой приложение на share.streamlit.io → Settings → Secrets.",
        setup_step2='Вставь эту строку в поле Secrets: GEMINI_API_KEY = "твой ключ"',
        setup_step3="Сохрани. Приложение перезапустится, и все кнопки заработают.",
        setup_getkey="Бесплатный ключ: Google AI Studio → API keys.",
        setup_note="Или впиши ключ в поле в боковой панели для быстрой проверки.",
        gpu_need="Сначала напиши название видеокарты, потом нажми «Оценить FPS».",
        notice_nokey="Пока не могу ответить: ключ Gemini не задан. Шаги прямо выше.",
        retry="Ещё раз", tech="Технические детали", source_live="Подтверждено поиском Google.",
        err_key="Ключ неверный или отключён.",
        err_403="Этому ключу нельзя пользоваться API.",
        err_404="Имя модели недоступно для этого ключа.",
        err_429="Лимит бесплатного тарифа. Подожди минуту.",
        err_5xx="Сервер Google занят. Попробуй через момент.",
        err_net="Не удаётся связаться с Google. Проверь сеть.",
        err_empty="Модель вернула пустой ответ.", err_other="Что-то пошло не так.",
    ),
    "Português": dict(
        dir="ltr", reply="Portuguese",
        nav_lang="Idioma", nav_game="Jogo que estás a jogar", nav_spoiler="Nível de spoiler",
        spoiler_help="Impede o modelo de contar acontecimentos a que ainda não chegaste.",
        sp=["Sem spoilers", "Só dicas", "Solução completa"],
        sec_story="História e lore",
        m_lore="Lore e histórias", m_bios="Personagens", m_world="História do mundo",
        m_trivia="Curiosidades", m_news="Notícias gaming",
        sec_hw="Verificar hardware", gpu_label="Nome da gráfica",
        gpu_help="Escreve o modelo da tua placa gráfica.", btn_fps="Estimar FPS",
        sec_tools="Arquivo", btn_clear="Limpar conversa",
        sec_key="Chave Gemini", key_label="Chave (temporária)",
        key_help="Só é preciso se não estiver nos Secrets.",
        btn_test="Testar ligação", key_ok="Chave encontrada", key_missing="Ainda sem chave",
        role="Dev & Gamer", tagline="De um gamer, para gamers",
        hero_kicker="CAPÍTULO 01 · A PRIMEIRA RESSONÂNCIA",
        hero_sub="Manda um print de qualquer nível. O GEMLY lê e guia-te passo a passo.",
        pill1="Ler prints", pill2="Sem spoilers", pill3="8 idiomas",
        feat1_t="Print → solução", feat1_d="Manda uma imagem do jogo e recebe o próximo passo exato.",
        feat2_t="Escudo de spoilers", feat2_d="Três níveis, de dicas leves à solução completa.",
        feat3_t="Memória", feat3_d="O GEMLY lembra-se da conversa toda, não só da última linha.",
        sec_chat="Registo de transmissão", input_ph="Escreve a pergunta ou anexa um print...",
        empty_state="Ainda não há nada aqui. Clica num botão na barra lateral ou pergunta.",
        footer="GEMLY v3 · feito por Ziad refay · Gemini 3.8 Flash",
        setup_title="A chave Gemini ainda não está definida",
        setup_step1="Abre a app em share.streamlit.io → Settings → Secrets.",
        setup_step2='Cola esta linha no campo Secrets: GEMINI_API_KEY = "a tua chave"',
        setup_step3="Guarda. A app reinicia e todos os botões passam a funcionar.",
        setup_getkey="Chave gratuita em Google AI Studio → API keys.",
        setup_note="Ou escreve a chave na barra lateral para testar.",
        gpu_need="Escreve primeiro o nome da tua gráfica, depois Estimar FPS.",
        notice_nokey="Ainda não posso responder: falta a chave Gemini. Os passos estão logo acima.",
        retry="Tentar de novo", tech="Detalhes técnicos", source_live="Confirmado com Google Search.",
        err_key="A chave está errada ou foi parada.",
        err_403="Esta chave não pode usar a API.",
        err_404="O nome do modelo não está disponível para esta chave.",
        err_429="Limite gratuito atingido. Espera um minuto.",
        err_5xx="O servidor da Google está ocupado. Tenta já.",
        err_net="Não consegui chegar à Google. Verifica a ligação.",
        err_empty="O modelo devolveu uma resposta vazia.", err_other="Algo correu mal.",
    ),
}

# ======================= الستايل =======================
# مفيش ولا صورة من بره. كل اللوك ده CSS: تدرجات وأشكال، فمستحيل تنكسر.
BASE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700;900&family=Cairo:wght@400;600;800&display=swap');
:root{--cy:#00ffcc;--mg:#ff00ff;--vi:#7b5cff;--ink:#05050f;--line:rgba(0,255,204,.22);}
html,body,.stApp{background-color:#05050f;background-image:radial-gradient(900px 620px at 10% -12%,rgba(0,255,204,.13),transparent 62%),radial-gradient(820px 620px at 92% -6%,rgba(255,0,255,.12),transparent 62%),radial-gradient(1100px 760px at 50% 112%,rgba(90,70,255,.14),transparent 66%);background-attachment:fixed;color:#e9ecff;font-family:'Orbitron','Cairo',system-ui,-apple-system,sans-serif;}
.stApp h1,.stApp h2,.stApp h3,.stApp h4{font-family:'Orbitron','Cairo',sans-serif;letter-spacing:.02em;}
[data-testid="stHeader"]{background:transparent;}
[data-testid="stToolbar"]{right:1rem;}
.block-container{padding-top:2.2rem;padding-bottom:5rem;max-width:1240px;}
[data-testid="stSidebar"]{background-image:linear-gradient(180deg,#08081a 0%,#0a0a20 52%,#050510 100%);border-right:1px solid rgba(0,255,204,.16);box-shadow:inset -1px 0 0 rgba(255,0,255,.06);}
[data-testid="stSidebar"]>div:first-child{padding-top:1.1rem;}
[data-testid="stSidebar"] *{font-family:'Orbitron','Cairo',system-ui,sans-serif;}
.side-brand{display:flex;align-items:center;justify-content:center;gap:10px;padding:6px 0 2px;}
.side-brand .gem{width:26px;height:26px;transform:rotate(45deg);border-radius:7px;background:linear-gradient(135deg,var(--cy),var(--vi) 55%,var(--mg));box-shadow:0 0 18px rgba(0,255,204,.65);}
.side-brand .txt{font-size:19px;font-weight:900;letter-spacing:.14em;color:#fff;text-shadow:0 0 14px rgba(0,255,204,.7);}
.side-brand .txt i{font-style:normal;color:var(--mg);text-shadow:0 0 14px rgba(255,0,255,.8);}
.side-sub{text-align:center;font-size:9px;letter-spacing:.34em;color:#5d6588;margin:2px 0 14px;text-transform:uppercase;}
.side-sec{display:flex;align-items:center;gap:10px;margin:16px 0 8px;}
.side-sec b{width:6px;height:6px;transform:rotate(45deg);background:var(--cy);box-shadow:0 0 10px var(--cy);flex:0 0 6px;display:block;}
.side-sec span{font-size:9.5px;letter-spacing:.28em;text-transform:uppercase;color:var(--cy);white-space:nowrap;opacity:.9;}
.side-sec i{flex:1;height:1px;background:linear-gradient(90deg,rgba(0,255,204,.5),rgba(255,0,255,.28),transparent);display:block;}
div.stButton>button{background-image:linear-gradient(180deg,rgba(0,255,204,.09),rgba(0,255,204,.02));border:1px solid rgba(0,255,204,.32);border-radius:13px;color:#d8fbf5;width:100%;text-align:start;padding:.55rem .85rem;font-size:12px;letter-spacing:.04em;transition:transform .18s ease,box-shadow .25s ease,border-color .2s ease,background-image .25s ease;box-shadow:0 0 0 rgba(0,255,204,0);}
div.stButton>button:hover{border-color:var(--cy);color:#fff;background-image:linear-gradient(180deg,rgba(0,255,204,.2),rgba(0,255,204,.05));box-shadow:0 0 20px rgba(0,255,204,.35),inset 0 0 22px rgba(0,255,204,.12);transform:translateY(-1px);}
div.stButton>button:focus:not(:active){border-color:var(--cy);color:#fff;}
div.stButton>button:active{transform:translateY(0);}
div[data-baseweb="input"],div[data-baseweb="select"]>div,div[data-baseweb="base-input"]{background-color:rgba(255,255,255,.045)!important;border-radius:12px!important;border:1px solid rgba(123,92,255,.34)!important;color:#e9ecff!important;}
div[data-baseweb="input"]:focus-within,div[data-baseweb="select"]>div:focus-within{border-color:rgba(0,255,204,.6)!important;box-shadow:0 0 16px rgba(0,255,204,.18);}
[data-testid="stWidgetLabel"] p{font-size:11.5px;letter-spacing:.06em;color:#a9b2d6;font-weight:500;}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{color:#c3cbe8;}
.stApp input,.stApp textarea{color:#eef2ff!important;caret-color:var(--cy);}
[data-testid="stSidebar"] div[role="radiogroup"] label{padding:3px 0;}
[data-testid="stSidebar"] div[role="radiogroup"] p{font-size:12px;color:#dfe6ff;}
[data-testid="stChatMessage"]{background:rgba(255,255,255,.028)!important;border:1px solid rgba(123,92,255,.22)!important;border-radius:16px!important;padding:.4rem .7rem!important;}
[data-testid="stChatMessage"] p,[data-testid="stChatMessage"] li{font-family:'Cairo','Orbitron',system-ui,sans-serif;font-size:14.5px;line-height:1.75;color:#e6eaff;}
[data-testid="stChatMessage"] img{border-radius:12px;border:1px solid var(--line);max-height:320px;object-fit:contain;}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){border-color:rgba(0,255,204,.3)!important;background:rgba(0,255,204,.045)!important;}
[data-testid="stChatInput"]{border-radius:16px;border:1px solid rgba(0,255,204,.28);background:rgba(9,9,24,.92);box-shadow:0 0 26px rgba(0,255,204,.10);}
[data-testid="stChatInput"] textarea{color:#eef2ff!important;font-family:'Cairo','Orbitron',sans-serif!important;}
[data-testid="stBottom"]>div{background:linear-gradient(180deg,rgba(5,5,15,0),#05050f 42%);}
.hd{text-align:center;padding:6px 0 2px;}
.hd-title{font-size:clamp(38px,6vw,64px);line-height:1;font-weight:900;letter-spacing:.06em;color:#fff;text-shadow:0 0 26px rgba(0,255,204,.55),0 0 70px rgba(0,255,204,.22);}
.hd-title span{color:var(--mg);text-shadow:0 0 26px rgba(255,0,255,.65),0 0 70px rgba(255,0,255,.25);}
.hd-tag{margin-top:8px;font-size:10.5px;letter-spacing:.42em;text-transform:uppercase;color:#6f7899;}
.hd-rule{display:flex;align-items:center;justify-content:center;gap:12px;margin:16px auto 0;max-width:520px;}
.hd-rule i{height:1px;flex:1;background:linear-gradient(90deg,transparent,rgba(0,255,204,.55),rgba(255,0,255,.45),transparent);display:block;}
.hd-rule b{width:7px;height:7px;transform:rotate(45deg);background:var(--cy);box-shadow:0 0 14px var(--cy);display:block;}
.hero{position:relative;height:410px;margin:20px 0 26px;border-radius:28px;overflow:hidden;border:1px solid rgba(0,255,204,.3);box-shadow:0 34px 90px -34px rgba(0,255,204,.4),inset 0 0 100px rgba(0,255,204,.045);background-image:linear-gradient(158deg,#07071a 0%,#0b0b26 42%,#04040d 100%);isolation:isolate;}
.hero-stars{position:absolute;inset:0;opacity:.7;background-repeat:repeat;background-size:300px 300px;background-image:radial-gradient(1.6px 1.6px at 18px 24px,#fff,transparent),radial-gradient(1.2px 1.2px at 92px 61px,rgba(255,255,255,.9),transparent),radial-gradient(1.8px 1.8px at 156px 18px,rgba(0,255,204,.95),transparent),radial-gradient(1.1px 1.1px at 214px 96px,#fff,transparent),radial-gradient(1.5px 1.5px at 268px 42px,rgba(255,0,255,.9),transparent),radial-gradient(1.3px 1.3px at 44px 132px,#fff,transparent),radial-gradient(1.7px 1.7px at 122px 176px,rgba(0,255,204,.85),transparent),radial-gradient(1.2px 1.2px at 196px 148px,#fff,transparent),radial-gradient(1.4px 1.4px at 262px 196px,rgba(255,255,255,.8),transparent),radial-gradient(1.1px 1.1px at 24px 232px,#fff,transparent),radial-gradient(1.6px 1.6px at 108px 268px,rgba(255,0,255,.8),transparent),radial-gradient(1.3px 1.3px at 186px 244px,#fff,transparent),radial-gradient(1.5px 1.5px at 252px 288px,rgba(0,255,204,.8),transparent),radial-gradient(1.2px 1.2px at 288px 128px,#fff,transparent),radial-gradient(1.4px 1.4px at 62px 88px,rgba(255,255,255,.85),transparent);}
.hero-grid{position:absolute;left:-14%;right:-14%;bottom:-8%;height:54%;background-image:linear-gradient(rgba(0,255,204,.3) 1px,transparent 1px),linear-gradient(90deg,rgba(0,255,204,.3) 1px,transparent 1px);background-size:56px 56px;transform:perspective(330px) rotateX(73deg);transform-origin:bottom center;-webkit-mask-image:linear-gradient(to top,#000 0%,rgba(0,0,0,.5) 55%,transparent 94%);mask-image:linear-gradient(to top,#000 0%,rgba(0,0,0,.5) 55%,transparent 94%);opacity:.42;}
.hero-ring{position:absolute;right:26%;top:50%;border-radius:50%;border:1px solid rgba(0,255,204,.26);transform:translate(50%,-50%) rotateX(74deg);pointer-events:none;}
.hero-ring.r1{width:430px;height:430px;box-shadow:0 0 50px rgba(0,255,204,.16),inset 0 0 44px rgba(0,255,204,.1);}
.hero-ring.r2{width:640px;height:640px;border-color:rgba(255,0,255,.2);box-shadow:0 0 70px rgba(255,0,255,.1);}
.hero-orb{position:absolute;right:26%;top:50%;width:290px;height:290px;transform:translate(50%,-50%);border-radius:50%;background-image:radial-gradient(circle at 38% 32%,#f2fffd 0%,#a6fff2 5%,#00ffcc 17%,rgba(0,255,204,.42) 40%,rgba(123,92,255,.26) 62%,rgba(255,0,255,.14) 77%,rgba(0,0,0,0) 84%);box-shadow:0 0 90px rgba(0,255,204,.42),0 0 170px rgba(255,0,255,.16);animation:gemPulse 7s ease-in-out infinite;}
@keyframes gemPulse{0%,100%{transform:translate(50%,-50%) scale(1);opacity:.95}50%{transform:translate(50%,-50%) scale(1.045);opacity:1}}
.hero-scan{position:absolute;inset:0;background-image:repeating-linear-gradient(180deg,rgba(255,255,255,.045) 0 1px,rgba(0,0,0,0) 1px 4px);opacity:.35;pointer-events:none;}
.hero-body{position:absolute;left:38px;top:50%;transform:translateY(-50%);max-width:min(560px,54%);z-index:3;}
.hero-body::before{content:"";position:absolute;inset:-46px -70px;background-image:radial-gradient(closest-side,rgba(4,4,14,.9),rgba(4,4,14,0));z-index:-1;}
.hero-kicker{font-size:10.5px;letter-spacing:.3em;text-transform:uppercase;color:var(--cy);margin-bottom:12px;opacity:.95;}
.hero-title{font-size:clamp(26px,3.4vw,40px);line-height:1.06;margin:0 0 4px;font-weight:900;color:#fff;text-shadow:0 0 20px rgba(0,255,204,.5);}
.hero-title span{color:#ff5cf6;text-shadow:0 0 20px rgba(255,0,255,.6);}
.hero-sub{color:#b9c2e0;font-size:14px;line-height:1.75;margin:10px 0 16px;}
.hero-pills{display:flex;gap:8px;flex-wrap:wrap;}
.pill{font-size:9.5px;letter-spacing:.16em;text-transform:uppercase;padding:6px 12px;border-radius:999px;border:1px solid rgba(0,255,204,.42);color:#9dfff0;background:rgba(0,255,204,.07);white-space:nowrap;}
.pill.mg{border-color:rgba(255,0,255,.42);color:#ffb9fb;background:rgba(255,0,255,.07);}
.pill.vi{border-color:rgba(123,92,255,.5);color:#c6b8ff;background:rgba(123,92,255,.09);}
.hero[dir="rtl"] .hero-body{left:auto;right:38px;text-align:right;}
.hero[dir="rtl"] .hero-ring,.hero[dir="rtl"] .hero-orb{right:auto;left:26%;transform:translate(-50%,-50%);}
.hero[dir="rtl"] .hero-ring{transform:translate(-50%,-50%) rotateX(74deg);}
.hero[dir="rtl"] .hero-orb{animation:gemPulseR 7s ease-in-out infinite;}
@keyframes gemPulseR{0%,100%{transform:translate(-50%,-50%) scale(1);opacity:.95}50%{transform:translate(-50%,-50%) scale(1.045);opacity:1}}
.feat{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:0 0 30px;}
.feat-card{position:relative;overflow:hidden;border:1px solid rgba(123,92,255,.24);border-radius:16px;padding:15px 17px;background-image:linear-gradient(160deg,rgba(123,92,255,.11),rgba(0,255,204,.028));}
.feat-card::after{content:"";position:absolute;right:-34px;top:-34px;width:92px;height:92px;border-radius:50%;background-image:radial-gradient(circle,rgba(0,255,204,.3),rgba(0,255,204,0) 70%);}
.feat-t{font-size:10px;letter-spacing:.2em;text-transform:uppercase;color:var(--cy);}
.feat-d{font-size:12.5px;color:#98a1c6;margin-top:7px;line-height:1.6;font-family:'Cairo','Orbitron',sans-serif;}
.sec{display:flex;align-items:center;gap:14px;margin:6px 0 16px;}
.sec i{flex:1;height:1px;background-image:linear-gradient(90deg,rgba(0,255,204,.5),rgba(255,0,255,.3),rgba(0,0,0,0));display:block;}
.sec span{font-size:10.5px;letter-spacing:.3em;text-transform:uppercase;color:#8f9ac0;white-space:nowrap;}
.sec b{width:6px;height:6px;transform:rotate(45deg);background:var(--mg);box-shadow:0 0 12px var(--mg);display:block;}
.setup{position:relative;border:1px solid rgba(255,196,0,.45);border-radius:18px;padding:18px 20px;margin:4px 0 22px;background-image:linear-gradient(160deg,rgba(255,196,0,.09),rgba(255,0,255,.03));box-shadow:0 0 34px -12px rgba(255,196,0,.4);}
.setup h4{margin:0 0 4px;font-size:15px;color:#ffe08a;letter-spacing:.02em;}
.setup ol{margin:10px 0 8px;padding-inline-start:22px;color:#e3e8ff;font-size:13.5px;line-height:1.9;}
.setup code{background:rgba(0,255,204,.12);border:1px solid rgba(0,255,204,.3);border-radius:6px;padding:1px 6px;color:#9dfff0;font-size:12.5px;direction:ltr;display:inline-block;}
.setup .note{color:#a6afd0;font-size:12.5px;}
.err{border:1px solid rgba(255,80,120,.45);border-radius:16px;padding:14px 18px;margin:6px 0 14px;background-image:linear-gradient(160deg,rgba(255,80,120,.1),rgba(255,0,255,.02));}
.err h4{margin:0 0 6px;font-size:14px;color:#ff9db2;}
.err p{margin:0;color:#e3e8ff;font-size:13.5px;line-height:1.7;}
.empty{text-align:center;color:#6d7699;font-size:13px;padding:26px 10px 10px;letter-spacing:.02em;}
.tech{margin:2px 0 12px;border:1px solid rgba(255,255,255,.1);border-radius:12px;padding:10px 14px;background-color:rgba(255,255,255,.03);}
.tech summary{cursor:pointer;font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#8f9ac0;}
.tech summary::marker{color:#00ffcc;}
.tech pre{margin:8px 0 0;white-space:pre-wrap;word-break:break-word;font-size:11.5px;color:#9fb0d8;font-family:ui-monospace,Menlo,monospace;}
.ftr{margin-top:26px;padding-top:14px;border-top:1px solid rgba(255,255,255,.06);text-align:center;font-size:10.5px;letter-spacing:.2em;text-transform:uppercase;color:#565f80;}
.prof{display:flex;align-items:center;gap:12px;margin-top:18px;padding:12px 14px;border:1px solid rgba(255,0,255,.26);border-radius:14px;background-image:linear-gradient(150deg,rgba(255,0,255,.09),rgba(0,255,204,.03));}
.prof .bar{width:3px;height:34px;border-radius:3px;background-image:linear-gradient(180deg,var(--cy),var(--mg));box-shadow:0 0 12px rgba(0,255,204,.6);flex:0 0 3px;}
.prof .nm{font-size:14px;font-weight:700;color:#fff;letter-spacing:.03em;}
.prof .rl{font-size:10px;letter-spacing:.2em;text-transform:uppercase;color:var(--cy);margin-top:2px;}
.prof[dir="rtl"]{text-align:right;}
.status{display:flex;align-items:center;gap:8px;font-size:11px;letter-spacing:.06em;color:#a6afd0;padding:8px 2px 0;}
.status .dot{width:8px;height:8px;border-radius:50%;box-shadow:0 0 10px currentColor;flex:0 0 8px;}
.dot.ok{background:#00ffcc;color:#00ffcc;}
.dot.no{background:#ff4d6d;color:#ff4d6d;}
.stApp ::-webkit-scrollbar{width:9px;height:9px;}
.stApp ::-webkit-scrollbar-thumb{background:rgba(0,255,204,.25);border-radius:9px;}
.stApp ::-webkit-scrollbar-track{background:rgba(255,255,255,.03);}
@media (max-width:900px){.hero{height:auto;padding:28px 20px 32px;}.hero-body{position:static;transform:none;max-width:none;}.hero[dir="rtl"] .hero-body{right:auto;left:auto;}.hero-orb,.hero-ring{opacity:.28;}.feat{grid-template-columns:1fr;}.block-container{padding-top:1.2rem;}}
/* ===== فرض اللوك الغامق مهما كان ثيم التطبيق فاتح أو غامق ===== */
[data-testid="stAppViewContainer"],[data-testid="stMain"],section.main,.stMain{background-color:#05050f!important;color:#e9ecff!important;}
[data-testid="stSidebar"],[data-testid="stSidebar"]>div{background-color:transparent!important;}
[data-testid="stSidebar"]{background-color:#08081a!important;}
[data-testid="stHeader"],[data-testid="stBottom"]>div,[data-testid="stBottomBlockContainer"],footer{background-color:transparent!important;}
div.stButton>button{background-color:rgba(9,12,28,.94)!important;color:#d8fbf5!important;}
div.stButton>button p{color:inherit!important;font-size:12px!important;font-family:'Orbitron','Cairo',sans-serif!important;}
div.stButton>button:hover{background-color:rgba(0,255,204,.14)!important;color:#fff!important;}
input,textarea,select{background-color:transparent!important;color:#eef2ff!important;-webkit-text-fill-color:#eef2ff!important;}
input::placeholder,textarea::placeholder{color:#6d7699!important;-webkit-text-fill-color:#6d7699!important;}
div[data-baseweb="input"],div[data-baseweb="base-input"],div[data-baseweb="select"]>div,div[data-baseweb="textarea"]{background-color:rgba(255,255,255,.05)!important;border:1px solid rgba(123,92,255,.34)!important;color:#eef2ff!important;}
div[data-baseweb="select"] div[role="button"],div[data-baseweb="select"] span{color:#eef2ff!important;}
div[data-baseweb="select"] svg{fill:#9dfff0!important;}
ul[role="listbox"],div[data-baseweb="popover"]>div,div[data-baseweb="menu"]{background-color:#0b0b1e!important;border:1px solid rgba(0,255,204,.25)!important;}
li[role="option"],div[data-baseweb="menu"] li{color:#e9ecff!important;background-color:#0b0b1e!important;}
li[role="option"]:hover,li[aria-selected="true"]{background-color:rgba(0,255,204,.16)!important;color:#fff!important;}
[data-testid="stChatInput"],[data-testid="stChatInput"]>div,[data-testid="stChatInput"] div[data-baseweb="textarea"]{background-color:rgba(9,9,24,.96)!important;border-color:rgba(0,255,204,.28)!important;}
[data-testid="stExpander"]{background-color:rgba(255,255,255,.03)!important;}
[data-testid="stExpander"] details,[data-testid="stExpander"]>details>div{background-color:transparent!important;}
[data-testid="stExpander"] summary,[data-testid="stExpander"] p,[data-testid="stExpander"] span{color:#c3cbe8!important;}
[data-testid="stChatMessage"]{background-color:rgba(255,255,255,.03)!important;}
[data-testid="stAlert"]{background-color:rgba(0,255,204,.09)!important;border:1px solid rgba(0,255,204,.35)!important;}
[data-testid="stAlert"] p{color:#d9fff8!important;}
[data-testid="stSpinner"] p,[data-testid="stSpinner"] span{color:#8f9ac0!important;}
label,[data-testid="stWidgetLabel"] p{color:#a9b2d6!important;}
[data-testid="stSidebar"] label,[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{color:#c3cbe8!important;}
[data-testid="stSidebar"] div[role="radiogroup"] p{color:#dfe6ff!important;}
div[data-baseweb="radio"]>div:first-child{border-color:rgba(0,255,204,.55)!important;}
div[data-baseweb="radio"]>div:first-child>div{background-color:#00ffcc!important;}
[data-testid="stSidebar"] svg{fill:#c3cbe8;}
/* ===== عناصر Streamlit الحديثة (1.5x) ===== */
[data-testid="stTextInputRootElement"]{background-color:rgba(255,255,255,.05)!important;border:1px solid rgba(123,92,255,.34)!important;border-radius:12px!important;}
[data-testid="stTextInputRootElement"]:focus-within{border-color:rgba(0,255,204,.6)!important;box-shadow:0 0 16px rgba(0,255,204,.18);}
[data-testid="stTextInputField"]{background-color:transparent!important;color:#eef2ff!important;}
[data-testid="stSelectbox"] [role="group"]{background-color:rgba(255,255,255,.05)!important;border:1px solid rgba(123,92,255,.34)!important;border-radius:12px!important;}
[data-testid="stSelectbox"] [role="group"]:focus-within{border-color:rgba(0,255,204,.6)!important;box-shadow:0 0 16px rgba(0,255,204,.18);}
[data-testid="stSelectbox"] input[role="combobox"]{background-color:transparent!important;color:#eef2ff!important;-webkit-text-fill-color:#eef2ff!important;}
[data-testid="stSelectbox"] button{background-color:transparent!important;color:#9dfff0!important;}
[data-testid="stSelectbox"] svg{fill:#9dfff0!important;color:#9dfff0!important;}
[data-testid="stRadioOption"]>div>div:first-child{border-color:rgba(0,255,204,.55)!important;background-color:rgba(0,255,204,.05)!important;}
[data-testid="stRadioOption"]>div>div:first-child>div{background-color:#00ffcc!important;box-shadow:0 0 10px rgba(0,255,204,.9)!important;}
[data-testid="stChatInputSubmitButton"]{background-color:rgba(0,255,204,.16)!important;border-color:rgba(0,255,204,.4)!important;color:#9dfff0!important;}
[data-testid="stChatInputSubmitButton"]:hover{background-color:rgba(0,255,204,.3)!important;}
.hd-tag{margin-top:9px;font-size:11px;letter-spacing:.42em;text-transform:uppercase;color:#8a93b8;}
[data-testid="stExpander"] summary{background-color:transparent!important;}
[data-testid="stExpander"] summary [data-testid="stIconMaterial"]{display:none!important;}
[data-testid="stExpander"] summary::before{content:"\25B8";color:#9dfff0;font-size:11px;margin-inline-end:9px;display:inline-block;}
[data-testid="stExpander"] details[open] summary::before{content:"\25BE";}
:root{--primary-color:#00ffcc;}
[data-testid="stTooltipContent"],div[role="tooltip"],div[data-baseweb="tooltip"]{background-color:#0b0b1e!important;color:#e9ecff!important;border:1px solid rgba(0,255,204,.3)!important;border-radius:10px!important;}
.stApp code{background-color:rgba(0,255,204,.12)!important;color:#9dfff0!important;}
</style>
"""

RTL_CSS = """<style>
.stApp{direction:rtl;}
[data-testid="stSidebar"]{direction:rtl;}
[data-testid="stWidgetLabel"] p{text-align:right;}
[data-testid="stSidebar"] div.stButton>button{text-align:right;}
[data-testid="stMarkdownContainer"]{text-align:right;}
[data-testid="stChatMessage"]{direction:rtl;}
[data-testid="stChatMessage"] p,[data-testid="stChatMessage"] li{unicode-bidi:plaintext;}
.setup ol{padding-inline-start:22px;}
[data-testid="stChatInput"] textarea{text-align:right;}
</style>"""

LTR_CSS = """<style>
[data-testid="stChatMessage"] p,[data-testid="stChatMessage"] li{unicode-bidi:plaintext;}
</style>"""

# نصوص صغيرة زيادة (حالة المفتاح، التنبيهات السريعة)
EXTRA = {
    "English": dict(cleared="Chat cleared. Fresh start.", thinking="GEMLY is thinking...",
                    testing="Testing the connection...", test_ok="Connection works · {model} · {ms} ms",
                    test_fail="Connection failed.", retrying="Google is busy right now. Retrying in {s}s (attempt {n}/{total})...", switching="Switching to the backup model...", on_backup="Answered with the backup model, because the main one was busy.", err_busy="Google's model is very busy right now and did not answer even after a few tries. Wait a minute and press try again. Nothing is wrong with your key."),
    "العربية": dict(cleared="المحادثة اتمسحت. نبدأ من جديد.", thinking="GEMLY بيفكر...",
                    testing="بجرّب الاتصال...", test_ok="الاتصال تمام · {model} · {ms} م.ث",
                    test_fail="الاتصال فشل.", retrying="جوجل مزحومة دلوقتي. بحاول تاني بعد {s} ثانية (محاولة {n} من {total})...", switching="بحوّل على موديل احتياطي...", on_backup="الرد جه من الموديل الاحتياطي، لأن الأساسي كان مزحوم.", err_busy="موديل جوجل مزحوم جدًا دلوقتي ومردّش حتى بعد كام محاولة. استنى دقيقة ودوس «جرب تاني». مفيش أي مشكلة في المفتاح بتاعك."),
    "Deutsch": dict(cleared="Chat gelöscht. Neuer Anfang.", thinking="GEMLY denkt nach...",
                    testing="Verbindung wird getestet...", test_ok="Verbindung ok · {model} · {ms} ms",
                    test_fail="Verbindung fehlgeschlagen.", retrying="Google ist gerade ausgelastet. Neuer Versuch in {s} s (Versuch {n}/{total})...", switching="Wechsle auf das Ausweichmodell...", on_backup="Antwort vom Ausweichmodell, weil das Hauptmodell ausgelastet war.", err_busy="Googles Modell ist gerade stark ausgelastet und hat auch nach mehreren Versuchen nicht geantwortet. Warte eine Minute und drück erneut auf Wiederholen. Mit deinem Schlüssel ist alles in Ordnung."),
    "Français": dict(cleared="Discussion effacée. On repart.", thinking="GEMLY réfléchit...",
                     testing="Test de la connexion...", test_ok="Connexion OK · {model} · {ms} ms",
                     test_fail="Connexion échouée.", retrying="Google est saturé en ce moment. Nouvel essai dans {s} s (tentative {n}/{total})...", switching="Je passe au modèle de secours...", on_backup="Réponse du modèle de secours, le principal était saturé.", err_busy="Le modèle de Google est très sollicité et il ne répond pas, même après plusieurs essais. Attends une minute et appuie sur Réessayer. Ta clé fonctionne très bien."),
    "日本語": dict(cleared="会話を消去しました。", thinking="GEMLYが考えています...",
                   testing="接続を確認中...", test_ok="接続OK · {model} · {ms} ms",
                   test_fail="接続に失敗しました。", retrying="Google が混み合っています。{s} 秒後に再試行します（{n}/{total}）...", switching="予備のモデルに切り替えます...", on_backup="メインのモデルが混んでいたため、予備のモデルで回答しました。", err_busy="Google のモデルが非常に混み合っていて、数回試しても応答がありませんでした。1分ほど待ってから再試行してください。キーは問題ありません。"),
    "中文": dict(cleared="对话已清空，重新开始。", thinking="GEMLY 正在思考...",
                 testing="正在测试连接...", test_ok="连接正常 · {model} · {ms} ms",
                 test_fail="连接失败。", retrying="Google 现在很忙，{s} 秒后重试（第 {n}/{total} 次）...", switching="正在切换到备用模型...", on_backup="主模型繁忙，这次回答来自备用模型。", err_busy="Google 的模型现在非常繁忙，试了几次都没有回应。等一分钟再点重试。你的密钥没有问题。"),
    "Русский": dict(cleared="Чат очищен. Начинаем заново.", thinking="GEMLY думает...",
                    testing="Проверяю связь...", test_ok="Связь есть · {model} · {ms} мс",
                    test_fail="Связь не удалась.", retrying="У Google сейчас высокая нагрузка. Повтор через {s} с (попытка {n}/{total})...", switching="Переключаюсь на запасную модель...", on_backup="Ответ от запасной модели: основная была перегружена.", err_busy="Модель Google сильно перегружена и не ответила даже после нескольких попыток. Подожди минуту и нажми «Ещё раз». С ключом всё в порядке."),
    "Português": dict(cleared="Conversa limpa. Começamos de novo.", thinking="O GEMLY está a pensar...",
                      testing="A testar a ligação...", test_ok="Ligação OK · {model} · {ms} ms",
                      test_fail="A ligação falhou.", retrying="A Google está sobrecarregada agora. Nova tentativa em {s} s ({n}/{total})...", switching="A mudar para o modelo de reserva...", on_backup="Resposta do modelo de reserva, o principal estava sobrecarregado.", err_busy="O modelo da Google está muito sobrecarregado e não respondeu mesmo após várias tentativas. Espera um minuto e clica em Tentar de novo. A tua chave está boa."),
}
for _lang, _extra in EXTRA.items():
    L[_lang].update(_extra)

# قواعد الشخصية (بتتبعت للموديل بالإنجليزي، والرد بيرجع بلغة الواجهة)
SPOILER_RULES = [
    "Never reveal anything the player has not reached yet. No future bosses, no plot twists, no endings, no late-game names. If you don't know where they are, ask first.",
    "Give escalating hints, one step at a time. Do not give the full solution unless the player asks twice. Never spoil story events ahead of where the player is.",
    "You may give the full solution and a complete walkthrough, but still ask before revealing late-game story twists or endings.",
]

MODE_RULES = {
    "lore": "The player wants the story and lore of the game.",
    "bios": "The player wants character bios and who each character is.",
    "world": "The player wants the world history and timeline of the game.",
    "trivia": "The player wants fun facts and trivia about the game.",
    "news": "The player wants the latest gaming news. Be current: prefer recent releases, patches, delays and announcements, and say clearly when a piece of news is older than a few weeks.",
    "hardware": "The player wants a hardware/FPS check: estimate performance in 2026 games and suggest the settings that fit.",
    "level": "The player needs help getting through a level or a boss.",
}

MODE_PROMPTS = {
    "lore": "Tell me the story and lore of {game} without spoiling anything I haven't reached.",
    "bios": "Introduce the important characters of {game} without spoilers.",
    "world": "Explain the world and the history of {game} without spoilers.",
    "trivia": "Give me fun facts and trivia about {game}.",
    "news": "What is the latest gaming news right now?",
    "hardware": "I have a {gpu}. How many FPS can I get in 2026 games, and what settings should I use?",
}


# ======================= الحالة =======================
st.markdown(BASE_CSS, unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending" not in st.session_state:
    st.session_state.pending = False
if "failure" not in st.session_state:
    st.session_state.failure = None
if "test_result" not in st.session_state:
    st.session_state.test_result = None
if "flash" not in st.session_state:
    st.session_state.flash = None
if "search_off" not in st.session_state:
    st.session_state.search_off = False   # لو البحث مش شغال على المفتاح، منحاولش تاني


# ======================= دوال مساعدة =======================
def shrink_image(data, mime):
    """بتصغّر الصورة قبل ما تتبعت، علشان أسرع وأرخص."""
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
        img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return data, mime


def image_parts(images):
    """بتحوّل الصور اللي في الرسالة لـ parts يفهمها Gemini.
    الصورة بتتصغّر مرة واحدة وقت ما تتضاف، فمفيش تصغير تاني هنا."""
    return [types.Part.from_bytes(data=data, mime_type=mime)
            for _name, data, mime in images or []]


def build_history(messages):
    """بتحوّل الرسايل القديمة لشكل يفهمه الموديل، علشان يفتكر المحادثة.

    الصور القديمة مش بتتبعت تاني: الموديل قراها مرة وكتب ردّه عنها بالنص،
    فإعادة رفعها مع كل سؤال كانت بتخلي كل رد أبطأ من غير أي فايدة.
    """
    history = []
    for msg in messages:
        if msg.get("notice") or not msg.get("content"):
            continue
        parts = [types.Part.from_text(text=msg["content"])]
        role = "user" if msg["role"] == "user" else "model"
        if history and history[-1].role == role:
            history[-1].parts.extend(parts)      # دمج الأدوار المتكررة
        else:
            history.append(types.Content(role=role, parts=parts))
    history = history[-MAX_HISTORY:]
    while history and history[0].role != "user":
        history.pop(0)
    return history


def build_system_prompt(t, spoiler_idx, game, mode, auto=False):
    """التعليمات اللي الموديل بيمشي عليها (الشخصية + قواعد الحرق + اللغات)."""
    # الأزرار بتكتب الطلب بالإنجليزي بدل اللاعب، فبنقول للموديل يرد بلغة الواجهة
    auto_note = ""
    if auto:
        auto_note = f" This request came from a button in the app, not typed by the player, so answer in {t['reply']}."
    return f"""You are GEMLY AI: a gaming lore expert and PC hardware specialist. Current year: 2026. Today is {time.strftime('%Y-%m-%d')}.

LANGUAGE: reply in the language the player actually wrote in. Arabic in, Arabic out, even when the interface is set to another language. When the message has no words of its own (a bare screenshot) or came from a button, reply in the interface language: {t['reply']}.{auto_note}

SPOILER RULE: {SPOILER_RULES[spoiler_idx]}

SCREENSHOTS: if the player sends an image, first say which game and which area/level it looks like and read any on-screen text (objective, map, HUD, item names). Then help step by step from that exact spot. If you are not sure which game it is, say so and ask instead of guessing.

HONESTY: if you don't know something (a game released after your knowledge, a specific level), say you are not sure and ask for details. Never invent item names, levels or numbers. For news, if you searched the web, name the sources briefly; if you could not search, say the news may be a few days old.

STYLE: short and direct, like a friend who plays a lot. No long lectures. Use bullet points for steps.

CONTEXT: game the player is playing = {game or 'not specified, ask if it matters'}.
TASK: {MODE_RULES.get(mode, 'Answer the player question.')}"""


def key_from_config():
    """المفتاح من secrets (Streamlit Cloud) أو من متغير البيئة."""
    try:
        for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_API_KEY"):
            if name in st.secrets:
                value = str(st.secrets[name]).strip()
                if value:
                    return value
    except Exception:
        pass  # مفيش secrets خالص، عادي
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_API_KEY"):
        value = (os.environ.get(name) or "").strip()
        if value:
            return value
    return None


def get_api_key():
    """الأول المفتاح المحفوظ، ولو مفيش نستخدم اللي مكتوب في السايدبار."""
    return key_from_config() or (st.session_state.get("typed_key") or "").strip() or None


@st.cache_resource(show_spinner=False)
def get_client(api_key):
    """عميل واحد بيتعاد استخدامه، بدل ما نفتح اتصال جديد مع جوجل كل رد."""
    return genai.Client(api_key=api_key)


def thinking_config(level):
    """إعداد التفكير، ولو نسخة الـ SDK مش بتعرفه بنكمل من غيره."""
    try:
        return types.ThinkingConfig(thinking_level=level)
    except Exception:
        return None


def make_config(t, spoiler_idx, game, mode, auto=False):
    """إعدادات الطلب: الشخصية + مستوى التفكير + سقف طول الرد."""
    deep = mode in DEEP_MODES
    cfg = types.GenerateContentConfig(
        system_instruction=build_system_prompt(t, spoiler_idx, game, mode, auto),
        max_output_tokens=MAX_TOKENS_DEEP if deep else MAX_TOKENS_FAST,
    )
    tc = thinking_config(THINK_DEEP if deep else THINK_FAST)
    if tc is not None:
        cfg.thinking_config = tc
    return cfg


def _retryable(exc):
    """أخطاء جوجل المؤقتة: زحمة أو الموديل مش متاح دلوقتي."""
    code = getattr(exc, "code", None)
    if isinstance(code, int) and code in (429, 500, 502, 503, 504):
        return True
    blob = f"{getattr(exc, 'status', '')} {getattr(exc, 'message', '')}".lower()
    return any(word in blob for word in
               ("unavailable", "high demand", "overloaded", "resource_exhausted",
                "try again", "deadline"))


def run_generation(client, cfg, history, parts, t, on_status, on_text):
    """بتبعت الطلب، وبتعيد المحاولة لو جوجل زحمت، وبتنقل على الموديل الاحتياطي لو لزم.

    بترجّع (النص, الموديل اللي رد, اتستخدم بحث؟). بترفع APIError لو كل المحاولات فشلت.
    """
    models = [MODEL_NAME]
    if FALLBACK_MODEL and FALLBACK_MODEL != MODEL_NAME:
        models.append(FALLBACK_MODEL)

    busy = None
    for mi, model in enumerate(models):
        if mi:
            on_status(t["switching"])
        for attempt in range(RETRY_ATTEMPTS):
            text = ""
            grounded = False
            try:
                chat = client.chats.create(model=model, history=history, config=cfg)
                for chunk in chat.send_message_stream(parts):
                    try:
                        if chunk.candidates and chunk.candidates[0].grounding_metadata:
                            grounded = True
                    except Exception:
                        pass
                    try:
                        piece = chunk.text or ""
                    except Exception:
                        piece = ""
                    if piece:
                        text += piece
                        on_text(text)
                return text, model, grounded
            except errors.APIError as e:
                if not _retryable(e):
                    if cfg.tools is not None and not text:
                        # البحث مش متاح على المفتاح ده: بنكمل من غيره وبنفتكرها
                        cfg.tools = None
                        st.session_state.search_off = True
                        continue
                    raise
                busy = e
                if mi == len(models) - 1 and attempt == RETRY_ATTEMPTS - 1:
                    break
                wait = RETRY_BASE_SECONDS * (2 ** attempt) + random.uniform(0, 0.9)
                on_status(t["retrying"].format(s=int(wait + 0.5), n=attempt + 1,
                                               total=RETRY_ATTEMPTS))
                time.sleep(wait)
    raise busy if busy is not None else errors.APIError(
        500, {"error": {"code": 500, "status": "UNKNOWN", "message": "no answer"}})


def error_title(t, exc):
    """بيترجم خطأ جوجل لسبب واضح باللغة اللي اختارها."""
    code = getattr(exc, "code", None)
    message = str(getattr(exc, "message", "") or exc)
    low = message.lower()
    if code == 400 and ("api key" in low or "api_key" in low or "key not valid" in low):
        return t["err_key"]
    if code in (401, 403):
        return t["err_403"]
    if code == 404:
        return t["err_404"]
    if code == 429:
        return t["err_429"]
    if isinstance(code, int) and code in (502, 503, 504):
        return t["err_busy"]      # جوجل زحمت، مش المفتاح
    if isinstance(code, int) and code >= 500:
        return t["err_5xx"]
    if code is None and ("timeout" in low or "connect" in low or "network" in low or "dns" in low):
        return t["err_net"]
    return t["err_other"]


def queue(mode=None, text=None, chip=None, images=None, auto=False):
    """بتضيف طلبك للمحادثة وتخلي الصفحة تولّد الرد."""
    prepared = []                      # الصورة بتتصغّر هنا مرة واحدة وخلاص
    for _name, _data, _mime in images or []:
        _small, _small_mime = shrink_image(_data, _mime)
        prepared.append((_name, _small, _small_mime))
    st.session_state.messages.append({
        "role": "user",
        "content": text,
        "display": chip or text,
        "images": prepared,
        "mode": mode,
        "auto": auto,        # true = الطلب من زرار في التطبيق، مش مكتوب بإيد اللاعب
    })
    st.session_state.pending = True
    st.session_state.failure = None
    st.rerun()


def produce_answer(t, spoiler_idx, game):
    """بتبعت المحادثة للموديل وبتعرض الرد — أو سبب واضح لو حصلت مشكلة."""
    st.session_state.failure = None
    last = st.session_state.messages[-1]
    mode = last.get("mode")

    api_key = get_api_key()
    if not api_key:
        st.session_state.messages.append({
            "role": "assistant", "content": t["notice_nokey"], "notice": True, "images": [],
        })
        return

    text = ""
    grounded = False
    model_used = MODEL_NAME
    status = None
    placeholder = None
    try:
        client = get_client(api_key)
        cfg = make_config(t, spoiler_idx, game, mode, bool(last.get("auto")))
        if mode == "news" and not st.session_state.get("search_off"):
            cfg.tools = [types.Tool(google_search=types.GoogleSearch())]

        parts = image_parts(last.get("images", []))
        if last.get("content"):
            parts.append(types.Part.from_text(text=last["content"]))
        if not parts:
            parts = [types.Part.from_text(text="Hi")]

        history = build_history(st.session_state.messages[:-1])

        # الرد بيتكتب على الشاشة حرف بحرف، وسطر الحالة بيقول لو بنحاول تاني
        with st.chat_message("assistant", avatar="💎"):
            status = st.empty()
            placeholder = st.empty()
            status.markdown(f"*{t['thinking']}*")
            drawn = [0.0]

            def on_status(line):
                status.markdown(f"*{line}*")

            def on_text(acc):
                now = time.monotonic()
                if now - drawn[0] > 0.12:
                    drawn[0] = now
                    status.empty()
                    placeholder.markdown(acc + " ▍")

            text, model_used, grounded = run_generation(
                client, cfg, history, parts, t, on_status, on_text,
            )
            status.empty()
            placeholder.markdown(text or f"*{t['thinking']}*")
            if model_used != MODEL_NAME:
                st.caption("⚡ " + t["on_backup"])
            if grounded:
                st.caption("🌐 " + t["source_live"])

        if not text:
            if placeholder is not None:
                placeholder.empty()
            st.session_state.failure = {
                "title": t["err_empty"], "detail": "empty answer", "raw": "empty answer",
            }
            return

        st.session_state.messages.append({"role": "assistant", "content": text, "images": []})

    except errors.APIError as e:
        if status is not None:
            status.empty()
        if placeholder is not None and not text:
            placeholder.empty()
        st.session_state.failure = {
            "title": error_title(t, e),
            "detail": f"{getattr(e, 'code', '')} · {getattr(e, 'status', '')}",
            "raw": f"{getattr(e, 'code', '')} {getattr(e, 'status', '')}\n{getattr(e, 'message', e)}",
        }
    except Exception as e:
        if status is not None:
            status.empty()
        if placeholder is not None and not text:
            placeholder.empty()
        st.session_state.failure = {
            "title": error_title(t, e),
            "detail": type(e).__name__,
            "raw": f"{type(e).__name__}: {e}",
        }


def queue_notice(text):
    """رد فوري من غير ما نكلم الموديل (زي: اكتب اسم الكارت الأول)."""
    st.session_state.messages.append({
        "role": "assistant", "content": text, "notice": True, "images": [],
    })
    st.session_state.pending = False
    st.rerun()


def test_connection(t):
    """بيجرّب المفتاح فعليًا ويرجّع (نجح؟, رسالة)."""
    key = get_api_key()
    if not key:
        return False, t["key_missing"]
    started = time.time()
    try:
        client = get_client(key)
        client.models.generate_content(
            model=MODEL_NAME,
            contents="Say ok",
            config=types.GenerateContentConfig(
                max_output_tokens=64,
                thinking_config=thinking_config(THINK_FAST),
            ),
        )
        ms = int((time.time() - started) * 1000)
        return True, t["test_ok"].format(model=MODEL_NAME, ms=ms)
    except Exception as e:
        code = getattr(e, "code", "")
        return False, f"{error_title(t, e)} ({code})".strip()


# ======================= السايدبار =======================
with st.sidebar:
    st.markdown(
        "<div class='side-brand'><div class='gem'></div>"
        "<div class='txt'>GEMLY <i>HUB</i></div></div>"
        "<div class='side-sub'>2026 · NEON EDITION</div>",
        unsafe_allow_html=True,
    )

    _prev = st.session_state.get("lang_pick", "English")
    if _prev not in L:
        _prev = "English"
    st.markdown(
        f"<div class='side-sec'><b></b><span>{L[_prev]['nav_lang']}</span><i></i></div>",
        unsafe_allow_html=True,
    )
    st.selectbox("lang", list(L.keys()), label_visibility="collapsed", key="lang_pick")
    sel_lang = st.session_state.get("lang_pick", "English")
    t = L[sel_lang]

    st.markdown(f"<div class='side-sec'><b></b><span>{t['nav_game']}</span><i></i></div>", unsafe_allow_html=True)
    game = st.text_input(t["nav_game"], label_visibility="collapsed", key="game_input")

    st.markdown(f"<div class='side-sec'><b></b><span>{t['nav_spoiler']}</span><i></i></div>", unsafe_allow_html=True)
    spoiler_idx = st.radio(
        t["nav_spoiler"], t["sp"], index=1,
        label_visibility="collapsed", key="spoiler_pick", help=t["spoiler_help"],
    )
    spoiler_idx = t["sp"].index(spoiler_idx) if spoiler_idx in t["sp"] else 1

    st.markdown(f"<div class='side-sec'><b></b><span>{t['sec_story']}</span><i></i></div>", unsafe_allow_html=True)
    MODE_BUTTONS = [
        ("lore", "m_lore"), ("bios", "m_bios"), ("world", "m_world"),
        ("trivia", "m_trivia"), ("news", "m_news"),
    ]
    for _mode, _label in MODE_BUTTONS:
        if st.button(t[_label], key=f"btn_{_mode}", use_container_width=True):
            _prompt = MODE_PROMPTS[_mode].format(game=(game or "").strip() or "the game I'm playing")
            queue(_mode, _prompt, chip=t[_label], auto=True)

    st.markdown(f"<div class='side-sec'><b></b><span>{t['sec_hw']}</span><i></i></div>", unsafe_allow_html=True)
    gpu = st.text_input(t["gpu_label"], label_visibility="collapsed", key="gpu_input", help=t["gpu_help"])
    if st.button(t["btn_fps"], key="btn_fps", use_container_width=True):
        if not (gpu or "").strip():
            queue_notice(t["gpu_need"])
        else:
            queue("hardware", MODE_PROMPTS["hardware"].format(gpu=gpu.strip()),
                  chip=t["btn_fps"], auto=True)

    st.markdown(f"<div class='side-sec'><b></b><span>{t['sec_tools']}</span><i></i></div>", unsafe_allow_html=True)
    if st.button(t["btn_clear"], key="btn_clear", use_container_width=True):
        st.session_state.messages = []
        st.session_state.failure = None
        st.session_state.flash = t["cleared"]
        st.rerun()

    _has_key = bool(get_api_key())
    st.markdown(f"<div class='side-sec'><b></b><span>{t['sec_key']}</span><i></i></div>", unsafe_allow_html=True)
    st.text_input(t["key_label"], type="password", key="typed_key", help=t["key_help"])
    if st.button(t["btn_test"], key="btn_test", use_container_width=True):
        with st.spinner(t["testing"]):
            _ok, _msg = test_connection(t)
        st.session_state.test_result = (_ok, _msg)
    _dot, _line = ("ok", t["key_ok"]) if _has_key else ("no", t["key_missing"])
    st.markdown(
        f"<div class='status' dir='{t['dir']}'><span class='dot {_dot}'></span><span>{_line}</span></div>",
        unsafe_allow_html=True,
    )
    if st.session_state.test_result:
        _ok, _msg = st.session_state.test_result
        st.markdown(
            f"<div class='status' dir='{t['dir']}'><span class='dot {'ok' if _ok else 'no'}'></span>"
            f"<span>{html.escape(_msg)}</span></div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        f"<div class='prof' dir='{t['dir']}'><div class='bar'></div><div>"
        f"<div class='nm'>Ziad refay</div><div class='rl'>{t['role']}</div></div></div>",
        unsafe_allow_html=True,
    )

# ======================= الصفحة =======================
st.markdown(RTL_CSS if t["dir"] == "rtl" else LTR_CSS, unsafe_allow_html=True)
st.markdown(
    "<style>[data-testid='stAlert']{border-radius:14px;}[data-testid='stExpander']{border:1px solid rgba(0,255,204,.18);border-radius:14px;background:rgba(255,255,255,.02);}"
    "[data-testid='stExpander'] summary{font-size:11.5px;letter-spacing:.08em;color:#c3cbe8;}"
    "div[data-testid='stSpinner'] p{font-size:12.5px;color:#8f9ac0;}</style>",
    unsafe_allow_html=True,
)

# الترويسة
st.markdown(
    "<div class='hd'>"
    "<div class='hd-title'>GEMLY <span>AI</span></div>"
    f"<div class='hd-tag'>{t['tagline']}</div>"
    "<div class='hd-rule'><i></i><b></b><i></i></div>"
    "</div>",
    unsafe_allow_html=True,
)

# الهيرو: كله CSS، مفيش صورة تتكسر
st.markdown(
    f"<div class='hero' dir='{t['dir']}'>"
    "<div class='hero-stars'></div>"
    "<div class='hero-grid'></div>"
    "<div class='hero-ring r2'></div>"
    "<div class='hero-ring r1'></div>"
    "<div class='hero-orb'></div>"
    "<div class='hero-scan'></div>"
    "<div class='hero-body'>"
    f"<div class='hero-kicker'>{t['hero_kicker']}</div>"
    "<h2 class='hero-title'>GEMLY <span>STORIES</span></h2>"
    f"<p class='hero-sub'>{t['hero_sub']}</p>"
    "<div class='hero-pills'>"
    f"<span class='pill'>{t['pill1']}</span>"
    f"<span class='pill mg'>{t['pill2']}</span>"
    f"<span class='pill vi'>{t['pill3']}</span>"
    "</div></div></div>",
    unsafe_allow_html=True,
)

# كروت المميزات
st.markdown(
    f"<div class='feat' dir='{t['dir']}'>"
    f"<div class='feat-card'><div class='feat-t'>{t['feat1_t']}</div><div class='feat-d'>{t['feat1_d']}</div></div>"
    f"<div class='feat-card'><div class='feat-t'>{t['feat2_t']}</div><div class='feat-d'>{t['feat2_d']}</div></div>"
    f"<div class='feat-card'><div class='feat-t'>{t['feat3_t']}</div><div class='feat-d'>{t['feat3_d']}</div></div>"
    "</div>",
    unsafe_allow_html=True,
)

# عنوان المحادثة
st.markdown(
    f"<div class='sec' dir='{t['dir']}'><b></b><span>{t['sec_chat']}</span><i></i></div>",
    unsafe_allow_html=True,
)

# لو المفتاح ناقص، بنقولها بالتفصيل فوق المحادثة
if not get_api_key():
    st.markdown(
        f"<div class='setup' dir='{t['dir']}'>"
        f"<h4>⚠ {t['setup_title']}</h4>"
        "<ol>"
        f"<li>{t['setup_step1']}</li>"
        f"<li>{t['setup_step2']}</li>"
        f"<li>{t['setup_step3']}</li>"
        "</ol>"
        "<div style='direction:ltr;text-align:left;margin:4px 0 10px;'>"
        "<code>GEMINI_API_KEY = \"&lt;your key&gt;\"</code></div>"
        f"<div class='note'>→ {t['setup_getkey']}</div>"
        f"<div class='note'>› {t['setup_note']}</div>"
        "</div>",
        unsafe_allow_html=True,
    )

if st.session_state.flash:
    st.success(st.session_state.flash)
    st.session_state.flash = None

# المحادثة
for _msg in st.session_state.messages:
    _avatar = "💎" if _msg["role"] == "assistant" else "🎮"
    with st.chat_message(_msg["role"], avatar=_avatar):
        for _name, _data, _mime in _msg.get("images", []):
            st.image(_data, caption=_name)
        _body = _msg.get("display") if _msg["role"] == "user" else _msg.get("content")
        if _body:
            st.markdown(_body)

# الرد على آخر رسالة
if st.session_state.pending and st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    st.session_state.pending = False
    produce_answer(t, spoiler_idx, (game or "").strip())

# لو حصل خطأ، بنوريه ونديله زرار يعيد
if st.session_state.failure:
    _f = st.session_state.failure
    st.markdown(
        f"<div class='err' dir='{t['dir']}'><h4>⚠ {html.escape(_f['title'])}</h4>"
        f"<p>{html.escape(_f['detail'])}</p></div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<details class='tech' dir='ltr'><summary>{t['tech']}</summary>"
        f"<pre>{html.escape(_f['raw'])}</pre></details>",
        unsafe_allow_html=True,
    )
    if st.button("↻ " + t["retry"], key="retry_btn", use_container_width=True):
        st.session_state.failure = None
        st.session_state.pending = True
        st.rerun()

if not st.session_state.messages and not st.session_state.failure:
    st.markdown(f"<div class='empty'>{t['empty_state']}</div>", unsafe_allow_html=True)

# صندوق الكتابة + رفع صورة
submission = st.chat_input(
    t["input_ph"],
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp"],
    key="chat_box",
)
if submission:
    _text = (submission.text or "").strip()
    _images = []
    for _file in submission.files or []:
        _images.append((_file.name, _file.getvalue(), _file.type or "image/png"))
    if _text or _images:
        queue("level" if _images else None, _text, chip=_text, images=_images)

st.markdown(f"<div class='ftr' dir='{t['dir']}'>{t['footer']}</div>", unsafe_allow_html=True)
