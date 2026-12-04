"""Markdown -> sanitized HTML (D7, B26). Raw Markdown is stored; it is rendered safely on output."""
import markdown as _md
import nh3

_ALLOWED_TAGS = {
    "p", "br", "hr", "strong", "em", "code", "pre", "blockquote", "ul", "ol", "li",
    "h1", "h2", "h3", "h4", "h5", "h6", "a", "table", "thead", "tbody", "tr", "th", "td", "del",
}
_ALLOWED_ATTRS = {"a": {"href", "title"}}


def render_markdown(text: str | None) -> str:
    if not text:
        return ""
    html = _md.markdown(text, extensions=["fenced_code", "tables", "sane_lists"])
    return nh3.clean(
        html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRS,
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer nofollow",
    )
