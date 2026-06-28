import sys
sys.path.insert(0, ".")

from ui_constants import (
    TOOL_EMOJI, INTERVAL_OPTIONS, CSS_SIDEBAR, JS_CHAT_POSITIONING,
    notification_js, SEARXNG_CHECK_TIMEOUT, CHAT_CONTAINER_HEIGHT,
    MAX_PROMPT_PREVIEW, MAX_INPUT_PREVIEW, MAX_TITLE_PREVIEW,
    MAX_SESSION_TITLE_LEN, MAX_ROUTINE_PROMPT_LEN, MAX_SUMMARY_LEN,
    MAX_CHAT_APPEND_LEN, NOTIFICATION_ICON,
)


class TestToolEmoji:
    def test_contains_expected_tools(self):
        assert "reddit_top" in TOOL_EMOJI
        assert "reddit_search" in TOOL_EMOJI
        assert "multi_reddit" in TOOL_EMOJI
        assert "web_search" in TOOL_EMOJI
        assert "fetch_article" in TOOL_EMOJI
        assert "generate_report" in TOOL_EMOJI
        assert "fact_check" in TOOL_EMOJI

    def test_all_values_are_emoji(self):
        for tool, emoji in TOOL_EMOJI.items():
            assert isinstance(emoji, str)
            assert len(emoji) >= 1


class TestIntervalOptions:
    def test_contains_expected_intervals(self):
        assert "Every 15 minutes" in INTERVAL_OPTIONS
        assert "Every 30 minutes" in INTERVAL_OPTIONS
        assert "Every 1 hour" in INTERVAL_OPTIONS
        assert "Daily" in INTERVAL_OPTIONS

    def test_values_are_positive_ints(self):
        for label, minutes in INTERVAL_OPTIONS.items():
            assert isinstance(minutes, int)
            assert minutes > 0

    def test_daily_is_1440(self):
        assert INTERVAL_OPTIONS["Daily"] == 1440

    def test_weekly_is_10080(self):
        assert INTERVAL_OPTIONS["Weekly"] == 10080


class TestNumericConstants:
    def test_searxng_timeout(self):
        assert SEARXNG_CHECK_TIMEOUT == 2

    def test_chat_container_height(self):
        assert CHAT_CONTAINER_HEIGHT == 580

    def test_preview_lengths(self):
        assert MAX_PROMPT_PREVIEW == 80
        assert MAX_INPUT_PREVIEW == 60
        assert MAX_TITLE_PREVIEW == 40

    def test_session_title_len(self):
        assert MAX_SESSION_TITLE_LEN == 50

    def test_routine_prompt_len(self):
        assert MAX_ROUTINE_PROMPT_LEN == 80

    def test_summary_len(self):
        assert MAX_SUMMARY_LEN == 2000

    def test_chat_append_len(self):
        assert MAX_CHAT_APPEND_LEN == 3000

    def test_notification_icon(self):
        assert NOTIFICATION_ICON.startswith("https://")
        assert "redditstatic" in NOTIFICATION_ICON


class TestCSSConsistency:
    def test_css_contains_sidebar_selectors(self):
        assert "stSidebar" in CSS_SIDEBAR
        assert "stChatInput" in CSS_SIDEBAR
        assert "sidebar-width" in CSS_SIDEBAR

    def test_css_starts_and_ends_with_style_tags(self):
        stripped = CSS_SIDEBAR.strip()
        assert stripped.startswith("<style>")
        assert stripped.endswith("</style>")


class TestJSConsistency:
    def test_js_contains_functions(self):
        assert "positionChatInput" in JS_CHAT_POSITIONING
        assert "installChatInputPositioning" in JS_CHAT_POSITIONING

    def test_js_starts_and_ends_with_script_tags(self):
        stripped = JS_CHAT_POSITIONING.strip()
        assert stripped.startswith("<script>")
        assert stripped.endswith("</script>")


class TestNotificationJS:
    def test_contains_title_and_body(self):
        result = notification_js("Test Title", "Test Body")
        assert "Test Title" in result
        assert "Test Body" in result

    def test_contains_notification_icon(self):
        result = notification_js("T", "B")
        assert NOTIFICATION_ICON in result

    def test_generates_valid_script_tag(self):
        result = notification_js("T", "B")
        stripped = result.strip()
        assert stripped.startswith("<script>")
        assert stripped.endswith("</script>")
        assert "new Notification" in result
