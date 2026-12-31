"""Turn a wiki page into Markdown that Qt can show, with clickable citations."""
import re
from urllib.parse import quote

import lint
import vault

from markup import journal, styles, symbols

LETTERS = {r"\lambda": "λ", r"\mu": "μ", r"\rho": "ρ", r"\sigma": "σ", r"\times": "×", r"\approx": "≈"}
CALLOUTS = {"warning": "warning", "caution": "warning", "danger": "warning", "note": "quill", "tip": "idea",
            "question": "question", "success": "check"}
INLINE_MATH = re.compile(r"\$(?![\s$])([^$\n]+?)(?<!\s)\$(?!\d)")


def plain_math(text):
    """Qt cannot typeset LaTeX; show common symbols and leave the rest as written."""
    for code, symbol in LETTERS.items():
        text = text.replace(code, symbol)
    return text


def render(text):
    """Return (markdown, {footnote id: (file, anchor)})."""
    _, body, offset = vault.frontmatter(text)
    sources, numbers = {}, {}
    for line in body.splitlines():
        if (match := lint.FOOTNOTE_DEF.match(line)) and (links := lint.WIKILINK.findall(match[2])):
            sources[match[1]] = links[0]

    def cite(match):
        number = numbers.setdefault(match[1], len(numbers) + 1)
        return f" [\\[{number}\\]](src:{match[1]})"

    def callout(match):
        picture = CALLOUTS.get(match[1].lower(), "pin")
        return f"> ![{picture}](pixel:{picture}-32) **{match[2] or match[1].capitalize()}**\n>"

    out, math, fence = [], False, ""
    title = ""  # a symbol alone on the line above the title stands beside it
    for number, line in enumerate(body.splitlines(), offset):
        if lint.FOOTNOTE_DEF.match(line):
            continue
        if line.strip() == "$$" or re.fullmatch(r"\$\$.+\$\$", line.strip()):
            if line.strip() == "$$":
                math = not math
                out.append("```")
            else:
                out += ["```", plain_math(line.strip().strip("$")), "```"]
            continue
        if math:
            line = plain_math(line)
        else:
            line = INLINE_MATH.sub(lambda m: f"*{plain_math(m[1])}*", line)
            mark = re.match(r" {0,3}(```+|~~~+)", line)
            if fence:
                fence = "" if mark and mark[1].startswith(fence) else fence
            elif mark:
                fence = mark[1]
            else:
                line = symbols.show(journal.for_reading(line))
                if re.fullmatch(r"!\[[a-z-]+\]\(pixel:[^)]*\)", line.strip()) and not any(x.strip() for x in out):
                    title = line.strip()
                    continue
                if title and line.strip():
                    line = f"# {title} {line[2:]}" if line.startswith("# ") else f"{title}\n\n{line}"
                    title = ""
            line = line if fence or mark else styles.for_qt(line)
            line = re.sub(r"^> \[!(\w+)\]\s*(.*)", callout, line)
            line = lint.FOOTNOTE_USE.sub(cite, line)
            line = re.sub(r"(?<!!)\[\[([^\]|#]+)(?:\|([^\]]*))?\]\]",
                          lambda m: f"[{m[2] or m[1]}](page:{quote(m[1].strip())})", line)
            line = line.replace("⚠️ verify", f"[⚠️ verify](verify:{number})")
        out.append(line)
    return "\n".join([*out, title]) if title else "\n".join(out), sources
