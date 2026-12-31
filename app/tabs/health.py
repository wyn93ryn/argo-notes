"""The Health tab: checking the vault, and the counts above the Library."""
from datetime import date

import home
import lint
from look import theme

import review
from tabs import common
from tabs.claude import command_prompt
from tabs.common import Work, button, column


class HealthTab:
    def health_tab(self):
        self.report = theme.Page()
        contradictions = button("Check contradictions with Claude", lambda: self.run_claude(
            command_prompt("lint"), write=False))
        self.claude_buttons.append(contradictions)
        return column(self.report, [button("Run checks again", self.refresh), contradictions])

    def refresh(self):
        self.checked = self.state_of_files()
        self.show_report(home.build(common.ROOT, date.today()))
        self.list_pages()
        self.list_notes()
        self.next_card()

    def state_of_files(self):
        """Different after any change to what is checked or learned."""
        return {str(path): path.stat().st_mtime_ns for folder in ("wiki", "notes", "cards", "decisions", "raw", "text")
                for path in (common.ROOT / folder).rglob("*") if path.is_file()}

    def check(self):
        """Check the vault anew if a file changed since the last time, beside the window, as it takes seconds."""
        try:
            state = self.state_of_files()
        except OSError:  # a file removed just now; the next time will do
            return
        if self.checking or state == self.checked:
            return

        def done(report):
            self.checking = None
            if isinstance(report, Exception):  # such as a file removed meanwhile
                self.checked = None
                return
            self.show_report(home.build(root, date.today(), report))
            if not self.card.answered:
                self.next_card()
        self.checked, root = state, common.ROOT
        self.checking = Work(self, lambda _: lint.check(root, date.today()))
        self.checking.done.connect(done)
        self.checking.start()

    def show_counts(self):
        errors, warnings = self.found
        self.summary.setText(f"<b>{len(review.due(common.ROOT, review.clock()))}</b> cards due · <b>{errors}</b> errors · <b>{warnings}</b> warnings")

    def show_report(self, report):
        self.found = len(report["errors"]), len(report["warnings"])
        self.show_counts()
        lines = [f"[{level[:-1]}] {i['code']}  {i['file']}:{i['line']}\n    {i['message']}"
                 for level, items in report.items() for i in items]
        self.report.setPlainText("\n".join(lines) or "No problems found.")
        theme.pictures(self.report.document())
