"""Find and replace that never breaks markup.

In page code (views, HTML fields) only two places are touched: the text between tags, and the values of
href, src, alt and title attributes. Tag names, classes, QWeb directives (t-*), styles and other attributes are
left alone, so searching for "div" or "class" cannot break a page.
"""
import html
import re

TAG_RE = re.compile(r"(<[^>]*>)")
ATTR_RE = re.compile(r'(\s(?:href|src|alt|title)=")([^"]*)(")')


def escape_text(value):
    """How text is stored inside HTML: & < > escaped, quotes kept as typed."""
    return html.escape(value or "", quote=False)


class Matcher:
    def __init__(self, find, replace="", match_case=False, whole_word=False):
        self.find = find or ""
        self.replace = replace or ""
        flags = 0 if match_case else re.IGNORECASE

        def build(needle):
            pattern = re.escape(needle)
            if whole_word:
                pattern = r"(?<!\w)%s(?!\w)" % pattern
            return re.compile(pattern, flags)

        self.text_re = build(self.find)
        self.markup_re = build(escape_text(self.find))
        self.markup_replace = escape_text(self.replace)

    # Plain fields: menu labels, URLs, titles.
    def text(self, value):
        return self.text_re.subn(lambda _m: self.replace, value or "")

    # Page code and HTML fields.
    def markup(self, value):
        parts = TAG_RE.split(value or "")
        total = 0
        for index, part in enumerate(parts):
            if not part:
                continue
            if index % 2:  # a tag
                if part.startswith(("</", "<!", "<?")):
                    continue

                def attribute(match):
                    nonlocal total
                    new, count = self.markup_re.subn(lambda _m: self.markup_replace, match.group(2))
                    total += count
                    return match.group(1) + new + match.group(3)

                parts[index] = ATTR_RE.sub(attribute, part)
            else:
                parts[index], count = self.markup_re.subn(lambda _m: self.markup_replace, part)
                total += count
        return "".join(parts), total

    def apply(self, kind, value):
        return self.markup(value) if kind == "markup" else self.text(value)

    def snippets(self, kind, value, width=45):
        """A short readable before/after around the first match, for the preview."""
        plain = value or ""
        if kind == "markup":
            plain = html.unescape(re.sub(r"\s+", " ", TAG_RE.sub(" ", plain)))
        match = self.text_re.search(plain)
        if not match:
            # The match is only inside a link or image attribute.
            return f"(link or image) {self.find}", f"(link or image) {self.replace}"
        start, end = max(0, match.start() - width), min(len(plain), match.end() + width)
        before = plain[start:match.start()].lstrip()
        after = plain[match.end():end].rstrip()
        prefix = "..." if start else ""
        suffix = "..." if end < len(plain) else ""
        return (f"{prefix}{before}{match.group(0)}{after}{suffix}",
                f"{prefix}{before}{self.replace}{after}{suffix}")
