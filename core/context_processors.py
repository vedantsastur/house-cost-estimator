"""
Template context: theme preference (dark mode) from session.
"""


def theme_context(request):
    """Expose current theme for templates and body class."""
    theme = request.session.get("theme", "light")
    if theme not in ("light", "dark"):
        theme = "light"
    return {"current_theme": theme, "body_theme_class": f"theme-{theme}"}
