"""Shared constants for the Streamlit UI (main.py)."""

TOOL_EMOJI = {
    "reddit_top": "📊",
    "reddit_search": "📱",
    "multi_reddit": "📊",
    "reddit_urls": "🔗",
    "web_search": "🔍",
    "fetch_article": "📄",
    "fetch_articles": "📄",
    "generate_report": "📋",
    "fact_check": "✅",
}

INTERVAL_OPTIONS = {
    "Every 15 minutes": 15,
    "Every 30 minutes": 30,
    "Every 1 hour": 60,
    "Every 6 hours": 360,
    "Daily": 1440,
    "Weekly": 10080,
}

SEARXNG_CHECK_TIMEOUT = 2
CHAT_CONTAINER_HEIGHT = 580
MAX_PROMPT_PREVIEW = 80
MAX_INPUT_PREVIEW = 60
MAX_TITLE_PREVIEW = 40
MAX_SESSION_TITLE_LEN = 50
MAX_ROUTINE_PROMPT_LEN = 80
MAX_SUMMARY_LEN = 2000
MAX_CHAT_APPEND_LEN = 3000
NOTIFICATION_ICON = (
    "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
)

CANCEL_HINT = " · Esc to cancel"
SEND_HINT = "↵ Enter to send"

CSS_SIDEBAR = """
<style>
    :root { --sidebar-width: 18rem; }
    section[data-testid="stSidebar"] { width: var(--sidebar-width) !important; }
    section[data-testid="stSidebar"] > div:first-child { padding: 0.3rem 0.8rem !important; }
    section[data-testid="stSidebar"] .stSlider label,
    section[data-testid="stSidebar"] .stTextInput label,
    section[data-testid="stSidebar"] .stSelectbox label { font-size: 0.75rem !important; margin-bottom: 0 !important; }
    section[data-testid="stSidebar"] .stSlider > div,
    section[data-testid="stSidebar"] .stTextInput > div,
    section[data-testid="stSidebar"] .stSelectbox > div { margin-bottom: 0 !important; padding-bottom: 0 !important; }
    section[data-testid="stSidebar"] .row-widget { margin: 0.15rem 0 !important; }
    section[data-testid="stSidebar"] .stButton button { padding: 0.2rem 0.5rem !important; font-size: 0.8rem !important; }
    section[data-testid="stSidebar"] hr { margin: 0.3rem 0 !important; }
    section[data-testid="stSidebar"] .stMarkdown { margin: 0.15rem 0 !important; }
    section[data-testid="stSidebar"] .stMarkdown p { font-size: 0.7rem !important; margin: 0 !important; }
    section[data-testid="stSidebar"] h1 { font-size: 1rem !important; margin: 0.2rem 0 !important; }
    .stSlider [data-testid="stThumbValue"] { font-size: 0.7rem !important; }
    .stTextInput input { font-size: 0.8rem !important; padding: 0.2rem 0.4rem !important; }
    .stSelectbox div[data-baseweb="select"] > div { font-size: 0.8rem !important; padding: 0.2rem 0.4rem !important; min-height: 0 !important; }
    .main > div:first-child { padding-bottom: 5.5rem !important; }
    [data-testid="stChatInput"] {
        position: fixed !important;
        left: var(--sidebar-width) !important;
        right: 0 !important;
        bottom: 0 !important;
        z-index: 9999 !important;
        background: var(--default-background-color) !important;
        border-top: 1px solid rgba(128,128,128,0.18) !important;
        padding: 0.6rem 1rem !important;
        box-sizing: border-box !important;
        max-width: none !important;
    }
    [data-testid="stChatInput"] form,
    [data-testid="stChatInput"] > div {
        max-width: none !important;
        width: 100% !important;
    }
</style>"""

JS_CHAT_POSITIONING = """
<script>
function positionChatInput() {
    var doc = window.parent.document;
    var sidebar = doc.querySelector('section[data-testid="stSidebar"]');
    var input = doc.querySelector('[data-testid="stChatInput"]') ||
                doc.querySelector('.stChatInput') ||
                doc.querySelector('[data-testid*="ChatInput"]');
    if (!input) {
        input = doc.querySelector('.stChatFloatingInputContainer') || doc.querySelector('[data-testid="stChatFloatingInputContainer"]');
    }
    if (sidebar && input) {
        var container = input;
        for (var i = 0; i < 3 && container.parentElement; i++) {
            var p = container.parentElement;
            var testId = p.getAttribute && p.getAttribute('data-testid');
            if (testId && (testId.indexOf('App') !== -1 || testId.indexOf('Main') !== -1 || p.tagName === 'SECTION')) {
                break;
            }
            if (p.offsetWidth > 450) {
                container = p;
                break;
            }
            container = p;
        }
        var left = sidebar.offsetWidth + 'px';
        container.style.position = 'fixed';
        container.style.bottom = '0';
        container.style.left = left;
        container.style.right = '0';
        container.style.zIndex = '9999';
        container.style.background = 'var(--default-background-color)';
        container.style.borderTop = '1px solid rgba(128,128,128,0.18)';
        container.style.padding = '0.6rem 1rem';
        container.style.boxSizing = 'border-box';
        if (input && input !== container) {
            input.style.maxWidth = '100%';
        }
    }
}
function installChatInputPositioning() {
    window.addEventListener('resize', positionChatInput);
    try {
        var moTarget = window.parent.document.body || window.parent.document.documentElement;
        var observer = new MutationObserver(function() {
            if (window._chatPosTimer) clearTimeout(window._chatPosTimer);
            window._chatPosTimer = setTimeout(positionChatInput, 50);
        });
        observer.observe(moTarget, { childList: true, subtree: true, attributes: false });
    } catch (e) {}
    setTimeout(positionChatInput, 80);
    setTimeout(positionChatInput, 220);
    setTimeout(positionChatInput, 450);
    setTimeout(positionChatInput, 900);
    setTimeout(positionChatInput, 1600);
}
installChatInputPositioning();
</script>
"""


def notification_js(title: str, body: str) -> str:
    return f"""<script>
if (Notification.permission === "granted") {{
    new Notification("{title}", {{
        body: "{body}",
        icon: "{NOTIFICATION_ICON}"
    }});
}} else if (Notification.permission !== "denied") {{
    Notification.requestPermission().then(function(p) {{
        if (p === "granted") {{
            new Notification("{title}", {{
                body: "{body}",
                icon: "{NOTIFICATION_ICON}"
            }});
        }}
    }});
}}
</script>"""
