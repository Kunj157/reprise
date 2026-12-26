import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "changelog.py"
spec = importlib.util.spec_from_file_location("changelog", SCRIPT)
changelog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(changelog)

READY = """# Changelog

## [Unreleased]

## [0.2.0] - 2026-12-30

### Added
- Datasets

## [0.1.0] - 2026-12-22

### Added
- Start page
"""


class NewestVersion(unittest.TestCase):
    def test_reads_version_date_and_only_its_own_notes(self):
        self.assertEqual(changelog.newest(READY), ("0.2.0", "2026-12-30", "### Added\n- Datasets"))

    def refused(self, text, reason):
        with self.assertRaisesRegex(changelog.ChangelogError, reason):
            changelog.newest(text)

    def test_refuses_entries_that_are_not_in_a_version(self):
        self.refused(
            READY.replace("## [Unreleased]\n", "## [Unreleased]\n- New thing\n"), "Unreleased section"
        )

    def test_refuses_a_changelog_without_a_version(self):
        self.refused("# Changelog\n\n## [Unreleased]\n", "no released version")

    def test_refuses_a_version_without_a_date(self):
        self.refused(READY.replace(" - 2026-12-30", ""), "no date")

    def test_refuses_an_empty_version(self):
        self.refused(READY.replace("### Added\n- Datasets\n", ""), "no entries")

    def test_refuses_a_repeated_or_unsorted_version(self):
        self.refused(READY.replace("0.2.0", "0.1.0"), "new to old")
        self.refused(READY.replace("0.2.0", "0.0.9"), "new to old")

    def test_compares_versions_as_numbers(self):
        text = READY.replace("0.2.0", "0.10.0").replace("0.1.0", "0.9.0")
        self.assertEqual(changelog.newest(text)[0], "0.10.0")


if __name__ == "__main__":
    unittest.main()
