"""The Claude tab: Claude Code beside the window, which may read the vault and write only to wiki/ and cards/."""
import shutil
import sys
from pathlib import Path

import vault
from look import theme
from look.scene import Scene
from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit

from tabs import common
from tabs.common import button, column


def claude_args(prompt, write):
    """Claude may only read the vault, and may only write to wiki/ and cards/."""
    tools = ["Read", "Glob", "Grep"] + (["Edit", "Write"] if write else [])
    allowed = ["Read(./**)", "Glob", "Grep"] + (["Edit(./wiki/**)", "Edit(./cards/**)"] if write else [])
    return ["-p", prompt, "--restricted", "--strict-mcp-config", "--permission-mode", "dontAsk",
            "--tools", ",".join(tools), "--allowedTools", *allowed]


def command_prompt(name, argument=""):
    body = vault.frontmatter(vault.read(common.ROOT / f".claude/commands/{name}.md"))[1]
    return ("Read CLAUDE.md first and follow it. You cannot run commands here; use the file tools.\n"
            + body.replace("$ARGUMENTS", argument))


class ClaudeTab:
    def claude_tab(self):
        self.output = QPlainTextEdit(readOnly=True)
        self.output.setPlaceholderText("Answers and ingest reports from Claude appear here.")
        self.claude, self.claude_state = QLabel(), QLabel(textFormat=Qt.PlainText, wordWrap=True)
        self.claude.setFixedSize(136, 128)
        self.claude.setAlignment(Qt.AlignHCenter | Qt.AlignBottom)
        self.steps = QTimer(self, interval=280)  # Claude's creature moves while there is work
        self.steps.timeout.connect(self.step)
        self.show_claude("Ask in the Library, and the answer comes here.")
        top = Scene()
        row = QHBoxLayout(top)
        row.setContentsMargins(12, 6, 12, 6)
        row.addWidget(self.claude)
        row.addWidget(self.claude_state, 1)
        return column(top, self.output, button("Stop", self.stop))

    def show_claude(self, state=None, picture="claude-rests"):
        self.claude.setPixmap(theme.symbol(picture).pixmap(128, 128))
        self.claude.setProperty("picture", picture)
        if state:
            self.claude_state.setText(state)

    def step(self):
        if self.claude_works():
            self.show_claude(picture="claude-rests" if self.claude.property("picture") == "claude-works" else "claude-works")
        else:
            self.steps.stop()
            self.show_claude()

    def ask(self):
        if question := self.query.text().strip():
            self.run_claude(command_prompt("ask", question), write=False)

    def summarize(self, page=None):
        page = page or self.page
        if not page:
            return
        page = self.readable(page)
        if vault.PATIENT.search(vault.read(page)):
            QMessageBox.warning(self, "Not sent", "This looks like identifiable patient data.")
            return
        self.run_claude(command_prompt("summarize", page.relative_to(common.ROOT).as_posix()), write=False)

    def run_claude(self, prompt, write, new_page=None, then=None):
        """then(exit code, answer): called at the end, for an answer that another tab shows. True if Claude was started."""
        name = "claude.exe" if sys.platform == "win32" else "claude"  # not claude.cmd: the command line would read signs in the question
        program = shutil.which(name) or str(Path.home() / ".local/bin" / name)
        if not Path(program).exists():
            QMessageBox.warning(self, "Claude Code not found", "Install Claude Code and sign in first.")
            return False
        self.new_page, self.then = new_page, then
        for widget in self.claude_buttons:
            widget.setEnabled(False)
        self.output.setPlainText("Working… this can take a few minutes.")
        if not then:
            self.tabs.setCurrentWidget(self.claude_page)
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(common.ROOT))
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.finished.connect(self.claude_done)
        self.process.start(program, claude_args(prompt, write))
        self.process.closeWriteChannel()
        self.show_claude("Claude is working…", "claude-works")
        self.steps.start()
        return True

    def claude_done(self, code, _status):
        text = bytes(self.process.readAll()).decode(errors="replace").strip()
        self.steps.stop()
        self.show_claude("Done. Here is what Claude wrote." if code == 0 else "Claude stopped before the end.")
        self.output.setPlainText(text if code == 0 else f"Claude stopped (exit {code}).\n\n{text}")
        for widget in self.claude_buttons:
            widget.setEnabled(True)
        self.show_buttons()
        self.refresh()
        self.krr.closer.setEnabled(self.krr.may_ask())
        if self.then:
            then, self.then = self.then, None
            then(code, text)
        if code == 0 and self.new_page and (common.ROOT / self.new_page).is_file():
            self.open_page(self.new_page)
            self.tabs.setCurrentWidget(self.library)

    def claude_works(self):
        return bool(self.process) and self.process.state() != QProcess.NotRunning

    def stop(self):
        if self.claude_works():
            common.end(self.process)
