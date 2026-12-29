"""Tests of how relative paths to images and templates are handled.

Each scenario builds a small project with several input folders, runs
WireViz, and records what happened: the exit status or error, which image
files ended up in the diagram (relative to the project folder), and which
HTML template was used (each custom template contains a marker with its
location). The record is compared with tests/references/paths/<name>.txt.

The records describe the current behavior, right or wrong, so that any
change in how paths are handled shows up as a reference difference.
Intended changes are accepted with `python -m pytest --update-references`.

Scenarios where several folders contain the same relative path are run
in separate processes with different hash seeds, to detect results that
vary between runs; the record then says whether all runs agree.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner
from test_regression import REFERENCES, ROOT, read, write

from wireviz.wireviz import parse
from wireviz.wv_cli import wireviz

IMAGE = ROOT / "examples" / "resources" / "stereo-phone-plug-TRS.png"
TEMPLATE = ROOT / "src" / "wireviz" / "templates" / "simple.html"
BUILTIN_TEMPLATES = ROOT / "src" / "wireviz" / "templates"
PATH_REFERENCES = REFERENCES / "paths"
HASH_SEEDS = range(10)

CONNECTIONS = """\
cables:
  W1:
    wirecount: 2
connections:
  - - X1: [1-2]
    - W1: [1-2]
    - X2: [1-2]
"""


def connectors(image):
    return f"""\
connectors:
  X1:
    pincount: 2
    image:
      src: {image}
  X2:
    pincount: 2
"""


def template(name):
    return f"metadata:\n  template:\n    name: {name}\n"


# Files are given relative to the project folder. "IMAGE" copies a PNG file,
# "TEMPLATE" copies the built-in simple template with a marker naming the
# file's own location. "{project}" in a text is replaced by the project path.
INPUT = connectors("images/con.png") + CONNECTIONS
SCENARIOS = {
    "image_relative_output_folder": {  # #200
        "files": {"src/sub/harness.yml": INPUT, "src/sub/images/con.png": "IMAGE"},
        "cli": ["src/sub/harness.yml", "-o", "out/rel", "-f", "gh"],
        "output": "out/rel",
    },
    "image_output_folder_elsewhere": {  # #284
        "files": {"src/sub/harness.yml": INPUT, "src/sub/images/con.png": "IMAGE"},
        "cli": ["{project}/src/sub/harness.yml", "-o", "{project}/build", "-f", "gh"],
        "output": "build",
    },
    "image_unrelated_current_folder": {
        "files": {"src/sub/harness.yml": INPUT, "src/sub/images/con.png": "IMAGE"},
        "cli": ["{project}/src/sub/harness.yml", "-f", "gh"],
        "cwd": "elsewhere",
        "output": "src/sub",
    },
    "image_in_prepended_library": {
        "files": {
            "src/sub/harness.yml": CONNECTIONS,
            "lib1/library.yml": connectors("images/con.png"),
            "lib1/images/con.png": "IMAGE",
        },
        "cli": ["src/sub/harness.yml", "-p", "lib1/library.yml", "-o", "build"],
        "output": "build",
    },
    "image_in_input_and_library_folders": {
        "files": {
            "src/sub/harness.yml": CONNECTIONS,
            "src/sub/images/con.png": "IMAGE",
            "lib1/library.yml": connectors("images/con.png"),
            "lib1/images/con.png": "IMAGE",
        },
        "cli": ["src/sub/harness.yml", "-p", "lib1/library.yml", "-o", "build"],
        "output": "build",
        "seeds": True,
    },
    "image_in_two_library_folders": {
        "files": {
            "src/sub/harness.yml": CONNECTIONS,
            "lib1/library.yml": connectors("images/con.png"),
            "lib1/images/con.png": "IMAGE",
            "lib2/other.yml": "options:\n  bgcolor: WH\n",
            "lib2/images/con.png": "IMAGE",
        },
        "cli": [
            "src/sub/harness.yml",
            *("-p", "lib1/library.yml", "-p", "lib2/other.yml", "-o", "build"),
        ],
        "output": "build",
        "seeds": True,
    },
    "image_path_with_parent_folder": {
        "files": {
            "src/sub/harness.yml": connectors("../../shared/con.png") + CONNECTIONS,
            "shared/con.png": "IMAGE",
        },
        "cli": ["src/sub/harness.yml", "-o", "build"],
        "output": "build",
    },
    "image_absolute_path": {
        "files": {
            "src/sub/harness.yml": connectors("{project}/shared/con.png") + CONNECTIONS,
            "shared/con.png": "IMAGE",
        },
        "cli": ["src/sub/harness.yml", "-o", "build"],
        "output": "build",
    },
    "image_in_library_image_paths": {
        "files": {"src/sub/harness.yml": INPUT, "extra/images/con.png": "IMAGE"},
        "library": {"input": "text of src/sub/harness.yml", "image_paths": ["extra"]},
        "output": "build",
    },
    "image_in_input_and_library_image_paths": {
        "files": {
            "src/sub/harness.yml": INPUT,
            "src/sub/images/con.png": "IMAGE",
            "extra/images/con.png": "IMAGE",
        },
        "library": {"input": "src/sub/harness.yml", "image_paths": ["extra"]},
        "output": "build",
    },
    "template_next_to_input": {
        "files": {
            "src/sub/harness.yml": template("custom") + INPUT,
            "src/sub/images/con.png": "IMAGE",
            "src/sub/custom.html": "TEMPLATE",
        },
        "cli": ["src/sub/harness.yml", "-f", "h"],
        "output": "src/sub",
    },
    "template_next_to_input_output_folder_elsewhere": {  # #472
        "files": {
            "src/sub/harness.yml": template("custom") + INPUT,
            "src/sub/images/con.png": "IMAGE",
            "src/sub/custom.html": "TEMPLATE",
        },
        "cli": ["src/sub/harness.yml", "-o", "build", "-f", "h"],
        "output": "build",
    },
    "template_next_to_library": {  # #473 discussion, #444
        "files": {
            "src/sub/harness.yml": INPUT,
            "src/sub/images/con.png": "IMAGE",
            "lib1/library.yml": template("custom"),
            "lib1/custom.html": "TEMPLATE",
        },
        "cli": ["src/sub/harness.yml", "-p", "lib1/library.yml", "-o", "build"],
        "output": "build",
    },
    "template_named_like_builtin_next_to_input": {
        "files": {
            "src/sub/harness.yml": template("simple") + INPUT,
            "src/sub/images/con.png": "IMAGE",
            "src/sub/simple.html": "TEMPLATE",
        },
        "cli": ["src/sub/harness.yml", "-f", "h"],
        "output": "src/sub",
    },
    "template_builtin_output_folder_elsewhere": {
        "files": {
            "src/sub/harness.yml": template("din-6771") + INPUT,
            "src/sub/images/con.png": "IMAGE",
        },
        "cli": ["src/sub/harness.yml", "-o", "build", "-f", "h"],
        "output": "build",
    },
}


def create_project(project, files):
    for name, content in files.items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if content == "IMAGE":
            path.write_bytes(IMAGE.read_bytes())
        elif content == "TEMPLATE":
            marker = f"<!-- template: {name} -->\n"
            path.write_text(marker + read(TEMPLATE), encoding="utf-8")
        else:
            text = content.replace("{project}", project.as_posix())
            path.write_text(text, encoding="utf-8")


def relative(path, project):
    path = Path(path)
    for base, name in ((project, ""), (BUILTIN_TEMPLATES, "<built-in>/")):
        try:
            return name + path.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            pass
    return path.name


def describe_error(message, project):
    message = message.strip().splitlines()[0] if message.strip() else ""
    for base, name in ((project, "<project>"), (BUILTIN_TEMPLATES, "<built-in>")):
        path = str(base.resolve())
        separator = "\\" if "\\" in path else "/"
        # repr() of an exception doubles the backslashes of Windows paths
        for text, sep in (
            (path.replace("\\", "\\\\"), separator.replace("\\", "\\\\")),
            (path, separator),
        ):
            pattern = re.escape(text) + f"((?:{re.escape(sep)}[\\w.-]+)*)"
            message = re.sub(
                pattern,
                lambda match: name + match[1].replace(sep, "/"),
                message,
                flags=re.IGNORECASE if separator == "\\" else 0,
            )
    return message


def record(project, output, error=None):
    lines = [f"error: {describe_error(error, project)}" if error else "exit: ok"]
    out_dir = project / output
    gv = out_dir / "harness.gv"
    if gv.is_file():
        for src in re.findall(r'src="([^"]*)"', read(gv)):
            lines.append(f"image: {relative(src, project)}")
    html = out_dir / "harness.html"
    if html.is_file():
        marker = re.search(r"<!-- template: (.*?) -->", read(html))
        lines.append(f"template: {marker[1] if marker else '<built-in>'}")
    return "".join(f"{line}\n" for line in lines)


def cli_args(project, scenario):
    """Return the scenario's arguments, always writing .gv and .html output."""
    args = [arg.replace("{project}", str(project)) for arg in scenario["cli"]]
    if "-f" in args:
        index = args.index("-f") + 1
        args[index] = "".join(sorted(set(args[index] + "gh")))
    else:
        args += ["-f", "gh"]
    return args


def run_cli(project, scenario):
    args = cli_args(project, scenario)
    cwd = project / scenario.get("cwd", ".")
    cwd.mkdir(exist_ok=True)
    old_cwd = os.getcwd()
    os.chdir(cwd)
    try:
        result = CliRunner().invoke(wireviz, args)
    finally:
        os.chdir(old_cwd)
    error = None if result.exit_code == 0 else repr(result.exception)
    return record(project, scenario["output"], error)


def run_cli_with_seeds(project, scenario):
    args = cli_args(project, scenario)
    records = set()
    for seed in HASH_SEEDS:
        environment = dict(os.environ, PYTHONHASHSEED=str(seed))
        result = subprocess.run(
            [sys.executable, "-m", "wireviz.wv_cli", *args],
            cwd=project,
            env=environment,
            capture_output=True,
            text=True,
            timeout=60,
        )
        error = None
        if result.returncode != 0:
            error = result.stderr.strip().splitlines()[-1]
        records.add(record(project, scenario["output"], error))
    if len(records) == 1:
        return records.pop()
    return "varies between runs:\n" + "".join(
        "---\n" + text for text in sorted(records)
    )


def run_library(project, scenario):
    options = scenario["library"]
    source = options["input"]
    if source.startswith("text of "):
        source = read(project / source[len("text of ") :])
    else:
        source = project / source
    out_dir = project / scenario["output"]
    try:
        parse(
            source,
            output_formats=("gv", "html"),
            output_dir=out_dir,
            output_name="harness",
            image_paths=[project / folder for folder in options["image_paths"]],
        )
    except Exception as error:
        return record(project, scenario["output"], repr(error))
    return record(project, scenario["output"])


@pytest.mark.parametrize("name", SCENARIOS)
def test_path_handling_matches_reference(name, tmp_path, request):
    scenario = SCENARIOS[name]
    project = tmp_path / "project"
    create_project(project, scenario["files"])
    if "library" in scenario:
        actual = run_library(project, scenario)
    elif scenario.get("seeds"):
        actual = run_cli_with_seeds(project, scenario)
    else:
        actual = run_cli(project, scenario)
    reference = PATH_REFERENCES / f"{name}.txt"
    if request.config.getoption("--update-references"):
        if not reference.is_file() or read(reference) != actual:
            write(reference, actual)
        return
    assert reference.is_file(), (
        f"missing reference {reference.relative_to(ROOT)}; "
        "run `python -m pytest --update-references`"
    )
    assert actual == read(reference)


SEED_SCENARIOS = [name for name, scenario in SCENARIOS.items() if scenario.get("seeds")]


# Not strict: all runs can agree by chance (about 0.2 % for 10 runs).
@pytest.mark.xfail(reason="#519: random image search order", strict=False)
@pytest.mark.parametrize("name", SEED_SCENARIOS)
def test_same_image_in_every_run(name, tmp_path):
    scenario = SCENARIOS[name]
    project = tmp_path / "project"
    create_project(project, scenario["files"])
    assert not run_cli_with_seeds(project, scenario).startswith("varies")


# parse() has a mutable default image_paths=[] and appends the input folder
# to the list it gets, see
# https://github.com/wireviz/WireViz/issues/519#issuecomment-8198109661
MUTABLE_DEFAULT = "#519: parse() changes its image_paths list"


@pytest.mark.xfail(reason=MUTABLE_DEFAULT)
def test_earlier_input_folder_is_not_searched(tmp_path):
    create_project(
        tmp_path,
        {
            "first/harness.yml": INPUT,
            "first/images/con.png": "IMAGE",
            "second/harness.yml": INPUT,
        },
    )
    parse(tmp_path / "first/harness.yml", return_types="harness")
    with pytest.raises(Exception, match="was not found"):
        parse(tmp_path / "second/harness.yml", return_types="harness")


@pytest.mark.xfail(reason=MUTABLE_DEFAULT)
def test_image_paths_of_the_caller_are_unchanged(tmp_path):
    create_project(tmp_path, {"src/harness.yml": INPUT, "src/images/con.png": "IMAGE"})
    folders = [tmp_path / "lib"]
    parse(tmp_path / "src/harness.yml", return_types="harness", image_paths=folders)
    assert folders == [tmp_path / "lib"]


@pytest.mark.xfail(reason=MUTABLE_DEFAULT)
def test_image_paths_as_str_with_file_input(tmp_path):
    create_project(tmp_path, {"src/harness.yml": INPUT, "lib/images/con.png": "IMAGE"})
    parse(
        tmp_path / "src/harness.yml",
        return_types="harness",
        image_paths=str(tmp_path / "lib"),
    )


def test_no_path_reference_without_scenario():
    expected = {PATH_REFERENCES / f"{name}.txt" for name in SCENARIOS}
    orphans = [
        str(path.relative_to(ROOT))
        for path in PATH_REFERENCES.glob("*")
        if path.is_file() and path not in expected
    ]
    assert not orphans, "references without scenario (delete them): " + ", ".join(
        orphans
    )
