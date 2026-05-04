from pathlib import Path


def test_changelog_mentions_current_mvp_work() -> None:
    changelog = Path("CHANGELOG.md").read_text()

    assert "Added persisted auth registration and login with UUID-backed users." in changelog
    assert "Added business setup and business item API routes." in changelog
    assert "Added paginated business item listing for lazy loading." in changelog
