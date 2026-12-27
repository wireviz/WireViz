"""Tests of the command line interface and the ways to start it.

The generated files are compared with the references of the regression
test. Messages printed while running are not checked, so that they can
change without breaking these tests.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner
from test_regression import KINDS, ROOT, normalize_text, read, reference_path

from wireviz import __version__
from wireviz.wv_cli import wireviz

DEMO = ROOT / "examples" / "demo01.yml"
WITH_IMAGES = ROOT / "examples" / "ex08.yml"  # images next to the input


def run(*args):
    return CliRunner().invoke(wireviz, [str(arg) for arg in args])


@pytest.mark.parametrize("yaml_file", [DEMO, WITH_IMAGES], ids=["demo01", "ex08"])
def test_output_matches_reference(yaml_file, tmp_path):
    result = run(yaml_file, "-f", "ghpst", "-o", tmp_path)
    assert result.exit_code == 0, result.output
    for suffix, (generated_suffixes, normalize) in KINDS.items():
        generated = [tmp_path / (yaml_file.stem + s) for s in generated_suffixes]
        generated = next(path for path in generated if path.is_file())
        actual = normalize(read(generated), yaml_file)
        assert actual == read(reference_path(yaml_file, suffix))


def test_only_requested_formats(tmp_path):
    assert run(DEMO, "-f", "g", "-o", tmp_path).exit_code == 0
    assert [path.name for path in tmp_path.iterdir()] == ["demo01.gv"]


def test_output_name(tmp_path):
    assert run(DEMO, "-f", "g", "-o", tmp_path, "-O", "other").exit_code == 0
    assert [path.name for path in tmp_path.iterdir()] == ["other.gv"]


def test_prepend_gives_same_result_as_whole_file(tmp_path):
    lines = read(DEMO).splitlines(keepends=True)
    cut = next(i for i, line in enumerate(lines) if line.startswith("cables:"))
    (tmp_path / "head.yml").write_text("".join(lines[:cut]), encoding="utf-8")
    (tmp_path / "tail.yml").write_text("".join(lines[cut:]), encoding="utf-8")
    result = run(
        tmp_path / "tail.yml",
        *("-p", tmp_path / "head.yml", "-f", "g", "-o", tmp_path, "-O", "demo01"),
    )
    assert result.exit_code == 0, result.output
    actual = normalize_text(read(tmp_path / "demo01.gv"), DEMO)
    assert actual == read(reference_path(DEMO, ".gv"))


def test_several_input_files(tmp_path):
    assert run(DEMO, WITH_IMAGES, "-f", "g", "-o", tmp_path).exit_code == 0
    assert sorted(path.name for path in tmp_path.iterdir()) == ["demo01.gv", "ex08.gv"]


def test_missing_input_file_fails(tmp_path):
    assert run(tmp_path / "missing.yml").exit_code != 0


def test_version():
    result = run("-V")
    assert result.exit_code == 0
    assert __version__ in result.output


def installed_command():
    scripts = Path(sys.executable).parent
    command = shutil.which("wireviz", path=str(scripts))
    if command is None:
        pytest.skip("the wireviz command is not installed in this environment")
    return [command]


@pytest.mark.parametrize(
    "command",
    [
        installed_command,
        lambda: [sys.executable, "-m", "wireviz.wv_cli"],
        lambda: [sys.executable, str(ROOT / "src" / "wireviz" / "wv_cli.py")],
    ],
    ids=["wireviz", "python -m wireviz.wv_cli", "python wv_cli.py"],
)
def test_entry_point_starts(command):
    result = subprocess.run(
        command() + ["-V"], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert __version__ in result.stdout


@pytest.mark.xfail(reason="ImportError when wireviz.py is run as a script")
def test_running_wireviz_py_points_to_the_cli():
    script = ROOT / "src" / "wireviz" / "wireviz.py"
    result = subprocess.run(
        [sys.executable, str(script)], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert "wv_cli" in result.stdout
