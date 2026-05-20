from pathlib import Path

from github_digital_twin.content import write_generated_repo_files


def test_write_generated_repo_files_recursive(tmp_path: Path) -> None:
    target = write_generated_repo_files(
        tmp_path,
        "sample-repo",
        {
            "README.md": "# demo",
            "src/demo/main.py": "print('ok')",
            "tests/test_smoke.py": "def test_smoke():\n    assert True\n",
        },
    )
    assert (target / "README.md").exists()
    assert (target / "src" / "demo" / "main.py").exists()
    assert (target / "tests" / "test_smoke.py").exists()


def test_write_generated_repo_files_rejects_parent_path(tmp_path: Path) -> None:
    target = write_generated_repo_files(
        tmp_path,
        "sample-repo",
        {"../evil.txt": "bad", "safe.txt": "good"},
    )
    assert not (target / ".." / "evil.txt").exists()
    assert (target / "safe.txt").exists()
