"""Kyouka's release desk. Keep factual highlights separate from reactions."""

import hashlib
import re

LINES = {
    "debut": [
        "Kohon… I rehearsed these instructions all morning. Double-click to open the window, or use `--cli` in your terminal. …Wait, that really was only one sentence!",
    ],
    "urgent": [
        "Please read this before you continue. I want everyone to see the important part first.",
        "Minna-san, a moment, please. This update needs your attention.",
        "I’ll keep this brief so you can check the details right away.",
        "Please take a look at the notice below before resuming your work.",
        "There’s something important I need to tell you. Please read the notes carefully.",
    ],
    "docs": [
        "If you got lost in the instructions, tell me where. A good teacher ought to be able to explain it twice.",
        "Mimi likes pictures. I like numbered steps. Which kind of explanation do you find easier to follow?",
        "Kohon… Today’s reading is very short. You don’t have to copy the whole page!",
        "I was going to ask if everyone had read the guide yet. …Perhaps I should give you the new copy first.",
        "You can ask me again, you know. I only get cross when you pretend you understood and wander off!",
        "Here, let’s start with the part that changed. We can go through the rest together if you like.",
        "Misogi would skip straight to the last page. Please don’t tell her I said that.",
        "There’s no shame in keeping the guide open while you work. I still check my own notes too.",
    ],
    "fix": [
        "There! Even a tiny mistake is worth correcting. One millimetre still counts as progress, you know.",
        "If something looked odd to you, you were right to stop and ask. Here’s what changed.",
        "I do wish mistakes would raise their hands so we could find them sooner…",
        "Ehehe… Crossing something off the list feels rather nice, doesn’t it?",
        "You don’t have to say ‘I told you so.’ I’ve brought the correction right here.",
        "May I have another try? Please pay particular attention to this part.",
        "Hm. When an answer looks strange, I usually go back one step. Sometimes that’s where the mistake was hiding.",
        "A correction belongs where everyone can see it. Even if it’s a little embarrassing.",
    ],
    "feature": [
        "Can I show you something? I was going to wait until the end, but… look!",
        "Everyone, over here! Oh… was I too loud? I’ve been looking forward to showing you this.",
        "I’ll explain first, then it’s your turn to try. That’s fair, isn’t it?",
        "Ehehe… I think I know which part you’ll want to try first. Shall we see if I’m right?",
        "Just a moment, Hentai Fushinsha-san! At least let me finish the explanation before you start pressing things.",
        "There’s a new entry in my notebook today. Would you like to see?",
        "If Mimi asks, I did wait my turn to present this. Well… almost.",
        "Minna-san, I have a little demonstration in mind. First, take a look at what’s new.",
    ],
    "data": [
        "Two names can look alike without belonging to the same thing. Let’s check the details together.",
        "I do like this part. You notice one little clue, and suddenly you want to look through the whole catalogue.",
        "Misogi calls it snooping. I call it careful observation. There’s a difference!",
        "Wait, before you close that list… there’s something here I’d like you to see.",
        "Let’s put the two versions side by side. It’s much easier to spot a difference that way.",
        "A good investigator keeps the original evidence. Please remember that part, all right?",
    ],
    "maintenance": [
        "Some lessons are just practice. They still count, even if you don’t learn a new spell that day.",
        "I nearly left this out of my report because it sounded so ordinary. That wouldn’t be very thorough of me.",
        "Today’s notes are mostly about what goes on behind the scenes. I’ll spare you the long explanation.",
        "A tidy desk makes it easier to study. I suppose the same goes for a project like this.",
        "No need to bring a second sheet of paper today. Here are the details.",
        "Kohon… I promised a proper progress report, even for the quiet days.",
    ],
    "general": [
        "I brought the latest notes with me. Shall we read them together?",
        "You came to check on our progress? Then I’m glad I had this ready.",
        "Let’s see… first the changes, then the download. I remembered the order this time!",
        "Minna-san, may I borrow a moment before you go?",
        "You can compare the two versions below. I like to keep the previous page open beside the new one.",
        "I was just wondering who would want to read my notes. …You would? Ehehe, here you are.",
        "Please keep the download and your data folder together. I’d hate for you to lose track of either one.",
        "Oh, good, you’re here. I have an update for you, and I’d like to hear how it goes.",
    ],
}


def highlights(title, body, files, debut):
    section = re.search(r"(?ims)^#{1,4}[ \t]+release notes[ \t]*\r?$\n(.*?)(?=^#{1,4}\s|\Z)", body)
    notes = re.sub(r"(?s)<!--.*?-->", "", section[1]) if section else ""
    items = [re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", line).strip()
             for line in notes.splitlines() if line.strip()]
    items = [line for line in items if line and line.lower() not in {"none", "n/a", "-"}]
    topic = re.sub(r"\s*\(#\d+\)$", "", title.strip())
    topic = re.sub(r"(?i)^(?:feat|docs|chore|fix|ci|test|refactor)(?:\([^)]*\))?!?:\s*", "", topic)
    evidence = " ".join([title, *items]).lower()
    urgent = r"\b(urgent|critical|security|hotfix|data loss|breaking change)\b"
    code = [f for f in files if f != "src/__init__.py" and not f.lower().endswith((".md", ".rst"))]
    if re.search(urgent, evidence):
        items.sort(key=lambda line: not re.search(urgent, line, re.I))
        context = "urgent"
    elif debut:
        context = "debut"
    elif files and not code:
        context = "docs"
    elif re.match(r"fix\b", title, re.I):
        context = "fix"
    elif re.search(r"\b(bundle|database|manifest|catalog|asset index)\b", evidence):
        context = "data"
    elif re.match(r"feat\b", title, re.I):
        context = "feature"
    elif re.match(r"(chore|ci|test|refactor)\b", title, re.I):
        context = "maintenance"
    else:
        context = "general"

    if not items and debut and context != "urgent":
        items = ["Open the Windows EXE directly or run it from the terminal with --cli.",
                 "Keep KyoukaData beside the EXE when moving to another drive."]
    if not items and context == "docs" and not title.lower().startswith("docs"):
        items = ["The documentation has been updated. See Compare for the edited sections."]
    if not items and topic and not re.fullmatch(r"(?i)(?:merge pull request.*|update|release|v?[\d.]+)", topic):
        items = [topic]
    return context, items or ["See the release page for the full change list."]


def clean(text):
    plain = " ".join(text.split())
    plain = re.sub(r"https?://\S+", "(link in PR)", plain, flags=re.I)
    plain = plain.translate(str.maketrans("@<>[]\u0060*_~|\\", "＠＜＞［］’＊＿～｜＼"))
    return plain if len(plain) <= 230 else plain[:227].rstrip() + "…"


def render(tag, context, items, prior, release, download, compare):
    choices = [line for line in LINES[context] if line not in prior]
    seed = hashlib.sha256(tag.encode()).digest()
    greeting = choices[int.from_bytes(seed[:4], "big") % len(choices)]
    heading = f"## Kyouka: Asset Explorer — {tag}"
    if context == "urgent":
        heading += "\n⚠️ **Important update**"
    footer = (f"### 📣 [Release](<{release}>) | 📥 [Download EXE](<{download}>)"
              f" | ↔️ [Compare](<{compare}>)")
    bullets = ["- " + clean(item) for item in items[:4]]
    while bullets:
        text = greeting + "\n\n" + heading + "\n" + "\n".join(bullets) + "\n\n" + footer
        if len(text.encode("utf-16-le")) <= 4000:
            return text
        bullets.pop()
    raise ValueError("Discord message exceeds 2000 UTF-16 units")
