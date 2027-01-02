"""The plugin's commands that change a project only point to SETUP.md, so what they point to must be there."""
import json
import re
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GUIDES = REPO / "style-guides"
REVIEW = REPO / "plugin/skills/review/SKILL.md"
# The review reads only what is in the project, so it needs no clone and no step from SETUP.md
COMMANDS = sorted(path for path in (REPO / "plugin/skills").glob("*/SKILL.md") if path != REVIEW)


class TestPlugin(unittest.TestCase):
    def test_every_command_points_to_a_section_of_setup_md(self):
        sections = re.findall(r"^### (.+)$", (REPO / "SETUP.md").read_text(encoding="utf-8"), re.M)
        self.assertTrue(COMMANDS)
        for path in COMMANDS:
            with self.subTest(path.parent.name):
                text = path.read_text(encoding="utf-8")
                self.assertIn(re.search(r'follow "(.+?)"', text)[1], sections)
                self.assertIn("disable-model-invocation: true", text)

    def test_every_command_uses_the_newest_release(self):
        texts = [p.read_text(encoding="utf-8") for p in COMMANDS]
        steps = {re.search(r"(?s)Find the newest release.+?(?=\n\nThen follow )", text)[0] for text in texts}
        self.assertEqual(len(steps), 1, "the commands don't all say the same")

    def test_the_review_is_done_by_an_agent_that_knows_nothing_yet_and_can_not_edit(self):
        frontmatter = REVIEW.read_text(encoding="utf-8").split("\n---\n")[0].splitlines()
        for line in ("context: fork", "agent: Explore", "background: false", "disable-model-invocation: true"):
            self.assertIn(line, frontmatter)

    def test_the_review_looks_for_what_every_guide_has(self):
        """tests/test_guides.py makes sure that the guides have it."""
        text, template = REVIEW.read_text(encoding="utf-8"), (REPO / "template/SKILL.md").read_text(encoding="utf-8")
        for name, there in (("Before you finish", "\n## Before you finish\n"), ("covers-files", "\n  covers-files: "), ("covers-commands", "\n  covers-commands: ")):
            self.assertIn(name, text)
            self.assertIn(there, template)

    def test_the_readme_names_every_command(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        for path in (*COMMANDS, REVIEW):
            self.assertIn(f"| `/atdd-skills:{path.parent.name}` |", readme)

    def test_the_steps_get_the_tag_and_not_a_branch_with_its_name(self):
        text = (REPO / "plugin/skills/setup/SKILL.md").read_text(encoding="utf-8")
        commands = [line for block in re.findall(r"(?s)```bash\n(.+?)```", text) for line in block.splitlines()]
        with tempfile.TemporaryDirectory() as tmp:
            origin, folder = Path(tmp, "origin"), Path(tmp, "clone")

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True, text=True).stdout

            git("init", "-q", "-b", "main", str(origin))
            for name in ("v0.2.0", "v0.10.0", "v0.11.0-rc.1", "unreleased"):
                git("-C", str(origin), "commit", "-q", "--allow-empty", "-m", name)
                if name[0] == "v":
                    git("-C", str(origin), "tag", "-a", name, "-m", name)
            git("-C", str(origin), "branch", "v0.10.0")  # the newest release's name, on work that isn't released
            tag = ""
            for command in commands:
                words = {"https://github.com/ATDD-DEV/skills": origin.as_uri(), "FOLDER": str(folder), "refs/tags/TAG": f"refs/tags/{tag}"}
                out = git(*(words.get(word, word) for word in shlex.split(command)[1:]))
                if "ls-remote" in command:
                    tag = next(t for t in re.findall(r"refs/tags/(\S+)", out) if "-" not in t)
            self.assertEqual(git("-C", str(folder), "log", "-1", "--format=%s").strip(), "v0.10.0")

    def test_the_marketplace_takes_the_plugin_from_a_release(self):
        source = json.loads((REPO / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))["plugins"][0]["source"]
        self.assertRegex(source["ref"], r"^v\d+\.\d+\.\d+$")
        self.assertTrue((REPO / source["path"] / ".claude-plugin/plugin.json").is_file())
        version = json.loads((REPO / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        if not version.endswith("-dev"):
            self.assertEqual(source["ref"], f"v{version}")

    def test_the_plugin_holds_no_guide(self):
        """A guide in the plugin would be installed on the computer, not in the project."""
        self.assertEqual([p.name for p in (REPO / "plugin").rglob("*-style-guide")], [])

    def test_every_guide_is_in_the_folder_for_guides(self):
        """The commands and the workflow that runs the tests look nowhere else."""
        listed = subprocess.run(["git", "ls-files", "*SKILL.md"], cwd=REPO, check=True, capture_output=True, text=True).stdout.splitlines()
        guides = [path for path in listed if not path.startswith(("plugin/", "template/"))]
        self.assertTrue(guides)
        for path in guides:
            with self.subTest(path):
                self.assertRegex(path, r"^style-guides/[a-z-]+-style-guide/SKILL\.md$")

    def test_every_guide_names_its_license(self):
        """A guide is copied into projects without the LICENSE file, so it has to say it itself."""
        owner = re.search(r"^Copyright .+$", (REPO / "LICENSE").read_text(encoding="utf-8"), re.M)[0]
        for path in sorted(GUIDES.glob("*/SKILL.md")):
            with self.subTest(path.parent.name):
                frontmatter = path.read_text(encoding="utf-8").split("\n---\n")[0]
                self.assertIn(f"\nlicense: MIT, {owner}", frontmatter)

    def test_a_guide_with_scripts_says_what_it_needs_and_how_to_go_on_without_it(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        guides = sorted(GUIDES.glob("*-style-guide"))
        self.assertTrue(guides)
        for guide in guides:
            needs = re.search(rf"^\| \[`{guide.name}`\].*\| (.+?) \|$", readme, re.M)[1]
            text = "".join(p.read_text(encoding="utf-8") for p in (guide / "SKILL.md", *guide.glob("references/**/*.md")))
            for suffix, program in ((".sh", "Bash"), (".py", "Python")):
                if any((guide / "scripts").glob(f"*{suffix}")):
                    with self.subTest(guide.name, program=program):
                        self.assertIn(program, needs)
                        self.assertRegex(text, rf"(?i)without {program}")

    def test_the_changelog_is_about_the_version_of_the_plugin(self):
        version = json.loads((REPO / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        newest = re.search(r"^## (\S+)", (REPO / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)[1]
        self.assertEqual(newest, "Unreleased" if version.endswith("-dev") else f"v{version}")


if __name__ == "__main__":
    unittest.main()
