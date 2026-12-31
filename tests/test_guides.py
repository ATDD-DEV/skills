"""Every guide follows template/SKILL.md, so that Claude finds it, checks its own work and knows where to stop."""
import importlib.util
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATE = REPO / "template"
GUIDES = sorted(path for path in (REPO / "style-guides").iterdir() if path.is_dir())
HOOK = importlib.util.spec_from_file_location("require_guides", REPO / "hooks/require_guides.py")
hook = importlib.util.module_from_spec(HOOK)
HOOK.loader.exec_module(hook)
# After Claude Code compacts a conversation, it keeps the first 5,000 tokens of a skill. This is well below that.
LONGEST = 16_000
BASH = "bash" if os.name != "nt" else str(Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()).parents[2] / "bin/bash.exe")


def read(path):
    return path.read_text(encoding="utf-8")


def problems(name, text):
    """What SKILL.md does differently from the template, in words that say how to fix it."""
    parts = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not parts:
        return ["start with frontmatter between two lines of ---"]
    fields = dict(line.split(": ", 1) for line in parts[1].splitlines() if ": " in line)
    description, body = fields.get("description", ""), re.sub(r"(?ms)^(`{3,}).*?^\1", "", parts[2])  # headings in examples don't count
    headings = re.findall(r"^## (.+)$", body, re.M)
    sections = dict(re.findall(r"(?ms)^## ([^\n]+)\n(.*?)(?=^## |\Z)", body))
    start = body.split("\n## ")[0]
    last = headings[:-1] if headings[-1:] == ["Reference files"] else headings
    covers = hook.said_in(text)
    files, commands = covers.get("covers-files", []), covers.get("covers-commands", [])
    items = lambda heading: len(re.findall(r"^(?:-|\d+\.) ", sections.get(heading, ""), re.M))
    checks = {
        "name: the same as the folder, in small letters, ending in -style-guide": fields.get("name") == name and re.fullmatch(r"[a-z0-9-]+-style-guide", name),
        "description: 1 to 1,024 characters": 0 < len(description) <= 1024,
        "description: no colon followed by a space, which breaks the frontmatter": ": " not in description,
        'description: say when to use it, with "Use it whenever"': re.search("Use (it|this) whenever", description),
        "description: at least two phrases that people type, between quotes": len(re.findall(r'"[^"]+"', description)) >= 2,
        'description: say what it is not for, with "Not for"': "Not for" in description,
        "metadata: say with covers-files or covers-commands what the guide covers": files or commands,
        "covers-files: put quotes around it, because a * at the start breaks the frontmatter": not files or re.search(r'^  covers-files: "[^"]+"$', parts[1], re.M),
        "covers-files: write a.ts, a.tsx and not a.{ts,tsx}": not re.search("[{}]", "".join(files)),
        f"covers-commands: only {', '.join(sorted(hook.KINDS))}": set(commands) <= hook.KINDS,
        "one # title, before everything else": body.strip().startswith("# ") and len(re.findall(r"^# ", body, re.M)) == 1,
        "say before the first section that the project's own rules win": re.search(r"\bwins?\b", start),
        'end with "Before you finish", then "Rails for agents", and only "Reference files" after that': last[-2:] == ["Before you finish", "Rails for agents"],
        "Before you finish: at least three checks": items("Before you finish") >= 3,
        "Rails for agents: at least two": items("Rails for agents") >= 2,
        "no TODO of the template is left": "TODO" not in text,
        f"at most {LONGEST:,} characters: move what is needed only sometimes to references/": len(text) <= LONGEST,
    }
    return [problem for problem, fine in checks.items() if not fine]


def filled_in():
    """The template, as somebody leaves it who only fills in the gaps."""
    text = re.sub(r"<!-- TODO.*?-->\n*", "", read(TEMPLATE / "SKILL.md"), flags=re.S)
    text = text.replace("<TODO topic>-style-guide", "x-style-guide")
    text = text.replace(", or delete this line>", ">")
    return re.sub(r"<TODO ([^>]*)>", r"\1", text)


class TestGuides(unittest.TestCase):
    def test_there_are_guides(self):
        self.assertTrue(GUIDES)

    def test_every_guide_follows_the_template(self):
        for guide in GUIDES:
            with self.subTest(guide.name):
                self.assertEqual(problems(guide.name, read(guide / "SKILL.md")), [])

    def test_a_guide_names_its_reference_files_and_no_file_that_is_missing(self):
        """Claude reads only what SKILL.md names."""
        for guide in GUIDES:
            with self.subTest(guide.name):
                text = read(guide / "SKILL.md")
                self.assertEqual([p.name for p in guide.glob("references/**/*.md") if p.relative_to(guide).as_posix() not in text], [])
                self.assertEqual([n for n in re.findall(r"(?:references|scripts|assets)/[\w./-]*\w", text) if not (guide / n).exists()], [])

    def test_every_guide_has_evals(self):
        for guide in GUIDES:
            with self.subTest(guide.name):
                text = read(guide / "evals/evals.json")
                data = json.loads(text)
                names = [e["name"] for e in data["evals"]]
                self.assertEqual(data["skill_name"], guide.name)
                self.assertGreaterEqual(len(names), 3)
                self.assertIn("negative-trigger", names)
                self.assertNotIn("TODO", text)

    def test_the_projects_of_the_evals_can_be_built(self):
        """For the guides without scripts. The others do this in their own tests."""
        for guide in (g for g in GUIDES if not (g / "tests").is_dir() and "<eval-name>" in read(g / "evals/make_fixture.sh")):
            for name in [e["fixture"] for e in json.loads(read(guide / "evals/evals.json"))["evals"] if "fixture" in e]:
                with self.subTest(guide.name, eval=name), tempfile.TemporaryDirectory() as folder:
                    done = subprocess.run([BASH, (guide / "evals/make_fixture.sh").as_posix(), name, Path(folder).as_posix()], capture_output=True, text=True)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertTrue((Path(folder) / "work/CLAUDE.md").is_file())

    def test_the_sections_a_guide_names_exist(self):
        """Claude searches for the name. When no heading has it, Claude works without the section."""
        for guide in GUIDES:
            for page in guide.rglob("*.md"):
                for file, name in re.findall(r'`(references/[\w/.-]+\.md)`,\s+"([^"]+)"', read(page)):
                    name = re.sub(r"\s+", " ", name)
                    with self.subTest(page=page.relative_to(guide.parent).as_posix(), section=name):
                        self.assertIn(name, re.findall(r"^#+ (.+?)\s*$", read(guide / file), re.M))

    def test_the_readme_knows_every_guide(self):
        for guide in GUIDES:
            with self.subTest(guide.name):
                self.assertIn(f"| [`{guide.name}`](style-guides/{guide.name}/SKILL.md) |", read(REPO / "README.md"))


class TestTemplate(unittest.TestCase):
    def test_the_template_passes_when_it_is_filled_in(self):
        self.assertEqual(problems("x-style-guide", filled_in()), [])
        self.assertIn("no TODO of the template is left", problems("x-style-guide", read(TEMPLATE / "SKILL.md")))

    def test_the_evals_of_the_template(self):
        names = [e["name"] for e in json.loads(read(TEMPLATE / "evals/evals.json"))["evals"]]
        self.assertEqual((len(names), names[-1]), (3, "negative-trigger"))

    def test_what_is_missing_is_named(self):
        good = filled_in()
        for old, new, problem in (("Not for", "Never", "Not for"), ("Use it whenever", "Use for", "Use it whenever"), ("they win", "read them", "own rules"),
                                  ("## Before you finish", "## Checks", "Before you finish"), ("## Rails for agents", "```\n## Rails for agents\n```", "Rails"),
                                  ("name: x", "name: y", "name"), ("House style for", "House style: for", "colon"), ("2. ", "", "three checks"),
                                  ('covers-files: "*.ext, folder/*"', "covers-files: *.ext", "quotes"), ("commit, request", "push", "only branch"),
                                  ("folder/*", "a.{ts,tsx}", "tsx}"), ("metadata:", "other:", "say with covers-files"),
                                  ("\n# ", "\n## ", "title"), ("# Topic style", "# Topic style\n" + "x" * LONGEST, "characters")):
            with self.subTest(problem):
                self.assertIn(old, good)
                self.assertIn(problem, " ".join(problems("x-style-guide", good.replace(old, new, 1))))


if __name__ == "__main__":
    unittest.main()
