from datetime import datetime
from pathlib import Path

CONTEXT_FILES = ("USER.md", "PROJECTS.md", "INBOX.md")


class MarkdownMemory:
    def __init__(self, brain_dir: str) -> None:
        self.root = Path(brain_dir).expanduser().resolve()

    def load_context(self) -> str:
        sections: list[str] = []
        for filename in CONTEXT_FILES:
            path = self.root / filename
            if path.is_file():
                content = path.read_text(encoding="utf-8").strip()
                if content:
                    sections.append(f"## {filename}\n{content}")
        return "\n\n".join(sections)

    def append_inbox(self, note: str) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        inbox = self.root / "INBOX.md"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        with inbox.open("a", encoding="utf-8") as f:
            f.write(f"- [{timestamp}] {note.strip()}\n")
        return inbox
