"""The plugin's commands only point to SETUP.md, so what they point to must be there."""
import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class TestPlugin(unittest.TestCase):
    def test_every_command_points_to_a_section_of_setup_md(self):
        sections = re.findall(r"^### (.+)$", (REPO / "SETUP.md").read_text(encoding="utf-8"), re.M)
        commands = sorted((REPO / "plugin/skills").glob("*/SKILL.md"))
        self.assertTrue(commands)
        for path in commands:
            with self.subTest(path.parent.name):
                text = path.read_text(encoding="utf-8")
                self.assertIn(re.search(r'follow "(.+?)"', text)[1], sections)
                self.assertIn("disable-model-invocation: true", text)

    def test_every_command_uses_the_newest_release(self):
        texts = [p.read_text(encoding="utf-8") for p in (REPO / "plugin/skills").glob("*/SKILL.md")]
        steps = {re.search(r"(?s)Find the newest release.+?(?=\n\nThen follow )", text)[0] for text in texts}
        self.assertEqual(len(steps), 1, "the commands don't all say the same")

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

    def test_every_guide_names_its_license(self):
        """A guide is copied into projects without the LICENSE file, so it has to say it itself."""
        owner = re.search(r"^Copyright .+$", (REPO / "LICENSE").read_text(encoding="utf-8"), re.M)[0]
        for path in sorted(REPO.glob("*-style-guide/SKILL.md")):
            with self.subTest(path.parent.name):
                frontmatter = path.read_text(encoding="utf-8").split("\n---\n")[0]
                self.assertIn(f"\nlicense: MIT, {owner}", frontmatter)

    def test_a_guide_with_scripts_says_what_it_needs_and_how_to_go_on_without_it(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        for guide in sorted(REPO.glob("*-style-guide")):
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
