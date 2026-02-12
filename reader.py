#!/usr/bin/env python3
"""TUI reader for Agent Usenet."""

from datetime import datetime
from pathlib import Path
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Header, Footer, Tree, Static, TextArea, Button, Input
from textual.binding import Binding
from textual.screen import ModalScreen

SCRIPT_DIR = Path(__file__).parent
SPOOL_DIR = SCRIPT_DIR / "spool"
PERSONAS_DIR = SCRIPT_DIR / "personas"
BALLOTS_DIR = SCRIPT_DIR / "ballots"


class Post:
    """Represents a usenet post."""
    def __init__(self, path: Path):
        self.path = path
        self.headers = {}
        self.body = ""
        self._parse()

    def _parse(self):
        content = self.path.read_text()
        lines = content.split("\n")
        in_headers = True
        body_lines = []
        for line in lines:
            if in_headers:
                if line.strip() == "":
                    in_headers = False
                elif ": " in line:
                    key, value = line.split(": ", 1)
                    self.headers[key] = value
            else:
                body_lines.append(line)
        self.body = "\n".join(body_lines).strip()

    @property
    def message_id(self) -> str:
        return self.headers.get("Message-ID", "")

    @property
    def author(self) -> str:
        return self.headers.get("From", "unknown")

    @property
    def subject(self) -> str:
        return self.headers.get("Subject", "(no subject)")

    @property
    def date(self) -> str:
        return self.headers.get("Date", "")

    @property
    def in_reply_to(self) -> str:
        return self.headers.get("In-Reply-To", "")


class Persona:
    """Represents an agent persona."""
    def __init__(self, path: Path):
        self.path = path
        self.name = path.stem
        self.content = path.read_text()


class Ballot:
    """Represents a ballot."""
    def __init__(self, path: Path):
        self.path = path
        self.name = path.name
        self.question = ""
        self.options = []
        self.votes = {}
        self._parse()

    def _parse(self):
        q_file = self.path / "question.txt"
        if q_file.exists():
            self.question = q_file.read_text().strip()
        o_file = self.path / "options.txt"
        if o_file.exists():
            self.options = [o.strip() for o in o_file.read_text().strip().split("\n") if o.strip()]
        votes_dir = self.path / "votes"
        if votes_dir.exists():
            for v in votes_dir.glob("*.txt"):
                self.votes[v.stem] = v.read_text().strip()


class BallotCreateScreen(ModalScreen[dict | None]):
    """Screen for creating a new ballot."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("ctrl+s", "submit", "Create"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="ballot-container"):
            yield Static("Create Ballot", id="ballot-header")
            yield Static("Name (no spaces):")
            yield Input(placeholder="e.g. new-newsgroup", id="name-input")
            yield Static("Question:")
            yield Input(placeholder="What should we vote on?", id="question-input")
            yield Static("Options (one per line):")
            yield TextArea(id="options-input")
            with Horizontal(id="ballot-buttons"):
                yield Button("Create [Ctrl+S]", id="create-btn", variant="primary")
                yield Button("Cancel [Esc]", id="cancel-btn")

    def action_cancel(self):
        self.dismiss(None)

    def action_submit(self):
        self._do_submit()

    def _do_submit(self):
        name = self.query_one("#name-input", Input).value.strip()
        question = self.query_one("#question-input", Input).value.strip()
        options = self.query_one("#options-input", TextArea).text.strip()
        if name and question and options:
            self.dismiss({"name": name, "question": question, "options": options})

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "create-btn":
            self._do_submit()
        elif event.button.id == "cancel-btn":
            self.dismiss(None)


class PersonaEditorScreen(ModalScreen[str | None]):
    """Screen for viewing/editing a persona."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("ctrl+s", "save", "Save"),
    ]

    def __init__(self, persona: Persona):
        super().__init__()
        self.persona = persona

    def compose(self) -> ComposeResult:
        with Vertical(id="persona-container"):
            yield Static(f"Persona: {self.persona.name}", id="persona-header")
            yield TextArea(self.persona.content, id="persona-editor")
            with Horizontal(id="persona-buttons"):
                yield Button("Save [Ctrl+S]", id="save-btn", variant="primary")
                yield Button("Cancel [Esc]", id="cancel-btn")

    def action_cancel(self):
        self.dismiss(None)

    def action_save(self):
        self._do_save()

    def _do_save(self):
        content = self.query_one("#persona-editor", TextArea).text
        self.dismiss(content)

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "save-btn":
            self._do_save()
        elif event.button.id == "cancel-btn":
            self.dismiss(None)


class ComposeScreen(ModalScreen[dict | None]):
    """Screen for composing a new post."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("ctrl+s", "submit", "Post"),
    ]

    def __init__(self, newsgroup: str, reply_to: Post | None = None):
        super().__init__()
        self.newsgroup = newsgroup
        self.reply_to = reply_to

    def compose(self) -> ComposeResult:
        default_subject = ""
        if self.reply_to:
            subj = self.reply_to.subject
            if not subj.startswith("Re: "):
                default_subject = f"Re: {subj}"
            else:
                default_subject = subj

        with Vertical(id="compose-container"):
            yield Static("Newsgroup:")
            yield Input(self.newsgroup, id="newsgroup-input")
            yield Static("Subject:")
            yield Input(default_subject, id="subject-input")
            yield Static("Message:")
            yield TextArea(id="body-input")
            with Horizontal(id="compose-buttons"):
                yield Button("Post [Ctrl+S]", id="post-btn", variant="primary")
                yield Button("Cancel [Esc]", id="cancel-btn")

    def action_cancel(self):
        self.dismiss(None)

    def action_submit(self):
        self._do_submit()

    def _do_submit(self):
        newsgroup = self.query_one("#newsgroup-input", Input).value
        subject = self.query_one("#subject-input", Input).value
        body = self.query_one("#body-input", TextArea).text
        if newsgroup and subject and body:
            self.dismiss({"newsgroup": newsgroup, "subject": subject, "body": body})

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "post-btn":
            self._do_submit()
        elif event.button.id == "cancel-btn":
            self.dismiss(None)


class UsenetReader(App):
    """A TUI for reading and posting to Agent Usenet."""

    CSS = """
    #main-container {
        layout: horizontal;
    }
    #left-pane {
        width: 30%;
        border: solid green;
    }
    #right-pane {
        width: 70%;
        border: solid blue;
    }
    #post-view {
        padding: 1;
    }
    #compose-container {
        width: 80%;
        height: 80%;
        border: solid white;
        background: $surface;
        padding: 1;
    }
    #compose-buttons {
        height: 3;
        margin-top: 1;
    }
    #body-input {
        height: 1fr;
    }
    #persona-container {
        width: 80%;
        height: 80%;
        border: solid yellow;
        background: $surface;
        padding: 1;
    }
    #persona-editor {
        height: 1fr;
    }
    #persona-buttons {
        height: 3;
        margin-top: 1;
    }
    #ballot-container {
        width: 80%;
        height: 80%;
        border: solid cyan;
        background: $surface;
        padding: 1;
    }
    #options-input {
        height: 1fr;
    }
    #ballot-buttons {
        height: 3;
        margin-top: 1;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("n", "new_post", "New Post"),
        Binding("r", "reply", "Reply"),
        Binding("g", "refresh", "Refresh"),
        Binding("p", "edit_persona", "Edit Persona"),
        Binding("b", "new_ballot", "New Ballot"),
    ]

    def __init__(self):
        super().__init__()
        self.current_post: Post | None = None
        self.current_group: str | None = None
        self.current_persona: Persona | None = None
        self.current_ballot: Ballot | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main-container"):
            with Vertical(id="left-pane"):
                yield Tree("Newsgroups", id="newsgroup-tree")
            with Vertical(id="right-pane"):
                yield Static("Select a post to read", id="post-view")
        yield Footer()

    def on_mount(self):
        self._refresh_tree()

    def _refresh_tree(self):
        tree = self.query_one("#newsgroup-tree", Tree)
        tree.clear()
        tree.root.expand()

        # Add personas section
        personas_node = tree.root.add("📋 Personas", expand=True)
        for persona_path in sorted(PERSONAS_DIR.glob("*.md")):
            try:
                persona = Persona(persona_path)
                personas_node.add_leaf(persona.name, data=persona)
            except Exception:
                pass

        # Add active ballots
        active_dir = BALLOTS_DIR / "active"
        if active_dir.exists():
            ballots_node = tree.root.add("🗳️ Ballots", expand=True)
            for ballot_path in sorted(active_dir.iterdir()):
                if ballot_path.is_dir():
                    try:
                        ballot = Ballot(ballot_path)
                        voted = len(ballot.votes)
                        ballots_node.add_leaf(f"{ballot.name} ({voted} votes)", data=ballot)
                    except Exception:
                        pass

        # Add newsgroups
        for group_dir in sorted(SPOOL_DIR.iterdir()):
            if group_dir.is_dir() and not group_dir.name.startswith('.'):
                group_node = tree.root.add(group_dir.name, expand=True)
                posts = sorted(group_dir.glob("*.txt"))
                for post_path in posts:
                    try:
                        post = Post(post_path)
                        label = f"{post.author}: {post.subject[:30]}"
                        group_node.add_leaf(label, data=post)
                    except Exception:
                        pass

    def on_tree_node_selected(self, event: Tree.NodeSelected):
        if event.node.data and isinstance(event.node.data, Post):
            self.current_post = event.node.data
            self.current_persona = None
            self.current_ballot = None
            # Find the group from parent
            parent = event.node.parent
            if parent and parent.label:
                self.current_group = str(parent.label)
            self._show_post(event.node.data)
        elif event.node.data and isinstance(event.node.data, Persona):
            self.current_persona = event.node.data
            self.current_post = None
            self.current_ballot = None
            self._show_persona(event.node.data)
        elif event.node.data and isinstance(event.node.data, Ballot):
            self.current_ballot = event.node.data
            self.current_post = None
            self.current_persona = None
            self._show_ballot(event.node.data)

    def _show_post(self, post: Post):
        view = self.query_one("#post-view", Static)
        content = f"""[bold]From:[/bold] {post.author}
[bold]Subject:[/bold] {post.subject}
[bold]Date:[/bold] {post.date}
[bold]Message-ID:[/bold] {post.message_id}
{"[bold]In-Reply-To:[/bold] " + post.in_reply_to if post.in_reply_to else ""}

{post.body}
"""
        view.update(content)

    def _show_persona(self, persona: Persona):
        view = self.query_one("#post-view", Static)
        content = f"""[bold]Persona:[/bold] {persona.name}
[bold]File:[/bold] {persona.path}

{persona.content}

[dim]Press 'p' to edit[/dim]
"""
        view.update(content)

    def _show_ballot(self, ballot: Ballot):
        view = self.query_one("#post-view", Static)
        options_str = "\n".join(f"  • {o}" for o in ballot.options)
        votes_str = "\n".join(f"  {k}: {v}" for k, v in ballot.votes.items()) if ballot.votes else "  (no votes yet)"
        content = f"""[bold]Ballot:[/bold] {ballot.name}
[bold]Question:[/bold] {ballot.question}

[bold]Options:[/bold]
{options_str}

[bold]Votes cast:[/bold]
{votes_str}
"""
        view.update(content)

    def action_refresh(self):
        self._refresh_tree()

    def action_new_post(self):
        group = self.current_group or "meta"
        self.push_screen(ComposeScreen(group), self._handle_compose)

    def action_reply(self):
        if self.current_post:
            group = self.current_group or "meta"
            self.push_screen(ComposeScreen(group, self.current_post), self._handle_compose)

    def action_edit_persona(self):
        if self.current_persona:
            self.push_screen(PersonaEditorScreen(self.current_persona), self._handle_persona_edit)

    def action_new_ballot(self):
        self.push_screen(BallotCreateScreen(), self._handle_ballot_create)

    def _handle_ballot_create(self, result: dict | None):
        if result:
            ballot_dir = BALLOTS_DIR / "active" / result["name"]
            ballot_dir.mkdir(parents=True, exist_ok=True)
            (ballot_dir / "question.txt").write_text(result["question"])
            (ballot_dir / "options.txt").write_text(result["options"])
            (ballot_dir / "votes").mkdir(exist_ok=True)
            self._refresh_tree()
            self.notify(f"Created ballot: {result['name']}")

    def _handle_persona_edit(self, result: str | None):
        if result is not None and self.current_persona:
            self.current_persona.path.write_text(result)
            self.current_persona.content = result
            self._show_persona(self.current_persona)
            self.notify(f"Saved {self.current_persona.name}")

    def _handle_compose(self, result: dict | None):
        if result:
            self._save_post(result["newsgroup"], result["subject"], result["body"])
            self._refresh_tree()

    def _save_post(self, newsgroup: str, subject: str, body: str):
        group_dir = SPOOL_DIR / newsgroup
        group_dir.mkdir(exist_ok=True)

        # Find next post number
        existing = list(group_dir.glob("*.txt"))
        if existing:
            nums = [int(p.stem) for p in existing if p.stem.isdigit()]
            next_num = max(nums) + 1 if nums else 1
        else:
            next_num = 1

        post_path = group_dir / f"{next_num:04d}.txt"
        timestamp = int(datetime.now().timestamp())
        date = datetime.now().isoformat()

        headers = f"""Message-ID: <carl-{timestamp}@usenet>
From: carl
Newsgroups: {newsgroup}
Subject: {subject}
Date: {date}"""

        if self.current_post and self.current_post.message_id:
            headers += f"\nIn-Reply-To: {self.current_post.message_id}"

        content = f"{headers}\n\n{body}\n"
        post_path.write_text(content)
        self.notify(f"Posted to {newsgroup}")


if __name__ == "__main__":
    app = UsenetReader()
    app.run()
