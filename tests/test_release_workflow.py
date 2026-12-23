"""What the release workflows (.github/workflows/release.yml, auto-tag.yml)
rely on in the repo, checked on every pull request instead of only when a
version is released."""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "deb"))
import build_deb                                               # noqa: E402

VERSION = build_deb.read_version()


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


RELEASE = read(".github", "workflows", "release.yml")
AUTO_TAG = read(".github", "workflows", "auto-tag.yml")
TESTS = read(".github", "workflows", "tests.yml")


def test_the_version_has_its_release_notes_and_changelog_entry():
    assert read("release-notes", f"{VERSION}.md").strip()
    assert f"## [{VERSION}](" in read("CHANGELOG.md")


def test_the_tag_patterns_take_the_version():
    [pattern] = re.findall(r'"\$TAG" =~ (\^v\S+\$) \]\]', RELEASE)
    assert re.fullmatch(pattern, f"v{VERSION}")
    [pattern] = re.findall(r'"\$version" =~ (\^\S+\$) \]\]', AUTO_TAG)
    assert re.fullmatch(pattern, VERSION)


def test_auto_tag_reads_the_version_and_starts_the_release():
    assert 'paths: ["server/version.py"]' in AUTO_TAG
    # Its sed line, on the real file.
    [line] = [x for x in read("server", "version.py").splitlines()
              if re.fullmatch(r'__version__ = "([^"]+)"', x)]
    assert line == f'__version__ = "{VERSION}"'
    assert "'s/^__version__ = \"([^\"]+)\"$/\\1/p' server/version.py" in AUTO_TAG
    assert 'gh workflow run release.yml --ref main -f tag="$tag"' in AUTO_TAG
    assert re.search(r"^  workflow_dispatch:\n    inputs:\n      tag:$",
                     RELEASE, re.M)
    # The built-in token only, allowed to tag and to start a workflow.
    assert "contents: write" in AUTO_TAG and "actions: write" in AUTO_TAG
    assert "secrets." not in AUTO_TAG


def test_the_release_waits_for_every_test_job_of_main():
    """Renaming a job of tests.yml, or changing a matrix, must change them."""
    [required] = re.findall(r"required=\((.*?)\n?\)\n", RELEASE, re.S)
    names = re.findall(r'"([^"]+)"', required)
    jobs = re.findall(r"^  (\w+):$", TESTS.split("\njobs:\n")[1], re.M)
    assert jobs == ["pytest", "deb"]
    [pythons] = re.findall(r"python-version: \[(.*)\]", TESTS)
    [systems] = re.findall(r"os: \[(.*)\]", TESTS)
    want = [f"pytest ({p})" for p in re.findall(r'"([^"]+)"', pythons)]
    want += [f"deb ({s.strip()})" for s in systems.split(",")]
    assert sorted(names) == sorted(want)


def test_the_released_package_is_the_artifact_of_the_tests():
    [name] = re.findall(r"name: (\S+-deb)$", TESTS, re.M)
    assert f"-n {name} -D pkg" in RELEASE
    assert "path: build/secretspace-server_*_all.deb" in TESTS


def test_the_files_have_the_names_of_every_release_before():
    """5.1.8: secretspace-server_5.1.8_all.deb, secretspace-server-linux-
    5.1.8.tar.gz, SHA256SUMS.txt. The apt repository takes the .deb and the
    sums, the README the archive."""
    assert f"{build_deb.PACKAGE}_${{deb_version}}_all.deb" in RELEASE
    assert 'echo "TGZ=secretspace-server-linux-$version.tar.gz"' in RELEASE
    assert "secretspace-server-linux-<version>.tar.gz" in read("README.md")
    assert '"pkg/$TGZ" "pkg/$DEB" pkg/SHA256SUMS.txt --clobber' in RELEASE


def test_publishing_comes_after_every_check():
    steps = re.findall(r"^      - name: (.*)$", RELEASE, re.M)
    assert steps == [
        "The tag is a version tag",
        "The tag matches version.py and the release notes are there",
        "The tagged commit is on main",
        "Every required check on that commit passed",
        "The tested package and the source",
        "A draft release with the package",
        "The uploaded files download and match",
        "Publish",
        "The apt repository has it"]
    before, after = RELEASE.split("      - name: Publish\n")
    assert "--draft=false" not in before and "--draft=false" in after
    assert "--draft --verify-tag" in before
