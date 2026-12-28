"""The plugin's commands only point to SETUP.md, so what they point to must be there."""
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

    def test_the_plugin_holds_no_guide(self):
        """A guide in the plugin would be installed on the computer, not in the project."""
        self.assertEqual([p.name for p in (REPO / "plugin").rglob("*-style-guide")], [])


if __name__ == "__main__":
    unittest.main()
