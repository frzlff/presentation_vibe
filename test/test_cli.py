"""CLI: exit codes and output of the commands that need no rendering."""

import json
import shutil

from click.testing import CliRunner

from presentation_vibe.cli import main
from presentation_vibe.paths import DECKS

from helpers import write_deck


def run(*args):
    return CliRunner().invoke(main, list(args))


def test_check_reports_errors_with_exit_code(tmp_path):
    p = write_deck(tmp_path, "---\ntitle: T\n---\n## A {layout=bulets}\n- x\n")
    r = run("check", str(p), "--fast")
    assert r.exit_code == 1
    assert "unknown layout 'bulets'" in r.output and "did you mean 'bullets'" in r.output
    assert 'slide 2 "A"' in r.output


def test_check_clean(tmp_path):
    p = write_deck(tmp_path, "---\ntitle: T\n---\n## A {layout=bullets}\n- x\n")
    r = run("check", str(p), "--fast")
    assert r.exit_code == 0 and "no problems" in r.output


def test_status_json(tmp_path):
    p = write_deck(tmp_path, "---\ntitle: T\n---\n## A {layout=full-figure}\n"
                   "```animate {id=x1}\nA dot appears.\n```\n")
    r = run("status", str(p), "--json")
    data = json.loads(r.output)
    assert data[0]["id"] == "x1" and data[0]["state"] == "missing"
    assert len(data[0]["description_sha256"]) == 64


def test_new_creates_a_deck_that_checks_clean():
    name = "pv_cli_new_test"
    try:
        r = run("new", name)
        assert r.exit_code == 0, r.output
        assert (DECKS / name / f"{name}.md").exists()
        assert run("check", name, "--fast").exit_code == 0
        assert run("new", name).exit_code != 0  # never overwrites
    finally:
        shutil.rmtree(DECKS / name, ignore_errors=True)
