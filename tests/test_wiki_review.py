"""Include the plugin-specific suite in the marketplace discovery command."""
from pathlib import Path


def load_tests(loader, tests, pattern):
    folder = Path(__file__).resolve().parent / "agent-wiki"
    return loader.discover(str(folder), pattern or "test_*.py", top_level_dir=str(folder))
