"""Symbols for the folders of the tree. Each is a picture made by scripts/pixel_art.py."""
import re
import unicodedata

THEMES = {"ai": "AI", "humanities": "Humanities", "medicine": "Medicine", "navigation": "Navigation",
          "documents": "Classic documents", "sea": "Sea life", "day": "Day planner", "marks": "Marks", "": "General"}
FACES = {"documents": "letter", "sea": "whale", "day": "coffee", "marks": "idea", "": "star"}  # the picture of a theme that is no field; a field has its own
# Picture -> its theme, its label, and the words in a folder's name that bring it. The first that fits is taken,
# so the picture for a whole theme comes after its special ones.
SYMBOLS = {
    "code": ("ai", "Code", ("python code coding programming algorithm algorithms software "
                           "파이썬 코딩 프로그래밍 알고리즘")),
    "robot": ("ai", "Robot", "robot robots robotics 로봇"),
    "eye": ("ai", "Vision", "vision image images 비전"),
    "network": ("ai", "Neural network", "neural network networks deep dl transformer transformers llm llms 딥러닝 신경망"),
    "ai": ("ai", "Chip", "ai ml machine data 인공지능 머신러닝 기계학습"),
    "claude": ("ai", "Claude", "claude 클로드"),
    "folder-ai": ("ai", "Folder", ""),
    "scales": ("humanities", "Law", "law legal ethics regulation regulations 법률 법학 윤리"),
    "scroll": ("humanities", "History", "history historical 역사"),
    "book": ("humanities", "Book", "philosophy literature language languages reading books 철학 문학 독서"),
    "chart": ("humanities", "Management", "management business economics finance strategy 경영 경제"),
    "humanities": ("humanities", "Column", "humanities art arts culture 인문"),
    "folder-humanities": ("humanities", "Folder", ""),
    "heart": ("medicine", "Heart", "heart cardiology cardiac hypertension 심장 고혈압"),
    "pulse": ("medicine", "Heartbeat", "emergency anesthesia anaesthesia icu critical 응급 마취"),
    "flask": ("medicine", "Research", "research trial trials lab pharmacology chemistry 임상 연구 약리"),
    "cross": ("medicine", "Cross", "hospital clinic clinical nursing surgery 병원 간호 수술"),
    "medicine": ("medicine", "Capsule", "medicine medical health drug drugs 의학 의료"),
    "folder-medicine": ("medicine", "Folder", ""),
    "compass": ("navigation", "Compass", "compass passage route routes voyage pilotage 항로"),
    "lighthouse": ("navigation", "Lighthouse", "lighthouse colreg colregs lights 등대"),
    "ship": ("navigation", "Ship", "ship ships vessel vessels maritime boat boats 선박 해사"),
    "waves": ("navigation", "Waves", "sea ocean tide tides weather meteorology 바다 해양 기상"),
    "navigation": ("navigation", "Anchor", "navigation nautical 항해"),
    "folder-navigation": ("navigation", "Folder", ""),
    "letter": ("documents", "Letter", "letter letters mail correspondence 편지"),
    "quill": ("documents", "Quill and ink", "writing essay essays draft drafts diary journal planner 글쓰기 일기 플래너"),
    "ledger": ("documents", "Ledger", "ledger logbook records 장부 기록"),
    "diploma": ("documents", "Diploma", "diploma certificate certificates exam exams 자격증 시험"),
    "map": ("documents", "Old chart", "map maps chart charts atlas 지도 해도"),
    "archive": ("documents", "Archive box", "archive archives old 보관"),
    "page": ("documents", "Page", "document documents paper papers 문서 논문"),
    "whale": ("sea", "Whale", "whale whales 고래"),
    "octopus": ("sea", "Octopus", "octopus 문어"),
    "turtle": ("sea", "Sea turtle", "turtle turtles 거북"),
    "crab": ("sea", "Crab", "crab crabs"),
    "jellyfish": ("sea", "Jellyfish", "jellyfish 해파리"),
    "seahorse": ("sea", "Seahorse", "seahorse hippocampus 해마"),
    "shell": ("sea", "Shell", "shell shells 조개"),
    "fish": ("sea", "Fish", "fish fishes 물고기"),
    "sun": ("day", "Sunny", ""),
    "cloud": ("day", "Cloudy", ""),
    "umbrella": ("day", "Rain", ""),
    "snowman": ("day", "Snow", ""),
    "lightning": ("day", "Storm", ""),
    "moon": ("day", "Clear night", ""),
    "coffee": ("day", "Coffee", ""),
    "meal": ("day", "Meal", ""),
    "bed": ("day", "Sleep", ""),
    "bath": ("day", "Bath", ""),
    "bag": ("day", "Shopping", ""),
    "gift": ("day", "Present", ""),
    "cake": ("day", "Birthday", ""),
    "shoe": ("day", "Exercise", ""),
    "train": ("day", "Train", ""),
    "car": ("day", "Car", ""),
    "plane": ("day", "Flight", ""),
    "phone": ("day", "Call", ""),
    "talk": ("day", "Meeting", ""),
    "camera": ("day", "Photo", ""),
    "music": ("day", "Music", ""),
    "clock": ("day", "Appointment", ""),
    "flag": ("day", "Goal", ""),
    "happy": ("day", "Happy", ""),
    "calm": ("day", "Calm", ""),
    "sad": ("day", "Sad", ""),
    "idea": ("marks", "Idea", "idea ideas 아이디어"),
    "question": ("marks", "Question", "question questions 질문"),
    "pin": ("marks", "Pin", ""),
    "check": ("marks", "Checked", ""),
    "warning": ("marks", "Warning", ""),
    "star": ("", "Star", ""),
    "lessons": ("", "Korean Lesson STT", ""),
    "folder": ("", "Folder", ""),
}

# What the planner offers first, in the parts of its menu.
DAY = {
    "Weather": "sun cloud umbrella snowman lightning moon",
    "Mood": "happy calm sad heart",
    "Daily life": "coffee meal bed bath shoe bag cake gift music camera",
    "On the way": "train car plane ship",
    "Work": "talk phone letter book quill pulse medicine flask code",
    "Marks": "star check flag clock pin idea question warning",
}


# A symbol in a note is written as Obsidian does it, so that it is shown there too.
EMBED = re.compile(r"!\[\[(?:assets/pixel/)?([a-z-]+)\.svg(?:\|(\d{1,4}))?\]\]")
CODE = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")


def whole(size):
    """The nearest size at which the dots of a symbol are whole: 16, 32, 48 and so on, to 128."""
    return min(max((size + 8) // 16, 1), 8) * 16


def embed(picture, size=32):
    return f"![[assets/pixel/{picture}.svg|{size}]]"


def show(line):
    """A line of Markdown with its symbols as images that theme.dress() knows, and without other pictures.

    What is `code` stays.
    """
    def image(match):
        name, size = match[1], whole(int(match[2] or 128))  # Obsidian shows 128 without a size
        return f"![{name}](pixel:{name}-{size})" if name in SYMBOLS else match[0]

    def pictures(text):
        return re.sub(r"!\[\[[^\]]*\]\]\s*", "", EMBED.sub(image, text))
    out, end = [], 0
    for code in CODE.finditer(line):
        out += [pictures(line[end:code.start()]), code[0]]
        end = code.end()
    return "".join([*out, pictures(line[end:])])


def fill(menu, icon, add):
    """Give a menu a part for each theme; add(part, label, picture) makes an entry."""
    for theme, title in THEMES.items():
        part = menu.addMenu(icon(FACES.get(theme, theme)), title)
        for picture, (its_theme, label, _) in SYMBOLS.items():
            if its_theme == theme:
                add(part, label, picture)


def usual(kind, value, label, above=""):
    """The picture of a row unless the user chose another. above: that of the row it is in.

    A folder whose name says nothing gets a folder in the color of the theme around it.
    """
    if kind == "section":
        return value
    if value == "notes":
        return "folder"
    name = unicodedata.normalize("NFC", label).casefold()
    words = set(re.findall(r"[a-z]+", name))
    for picture, (_, _, known) in SYMBOLS.items():
        if any(x in words if x.isascii() else x in name for x in known.split()):
            return picture
    theme = SYMBOLS.get(above, ("",))[0]
    return f"folder-{theme}" if f"folder-{theme}" in SYMBOLS else "folder"
