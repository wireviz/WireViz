# Testing

WireViz uses [pytest](https://docs.pytest.org/). The tests are in the
[`tests/`](../tests/) folder.

## Setup

Create a virtual environment once, and install WireViz in editable mode
together with the test tools:

```
python3 -m venv .venv
```

On Windows, use `python` (or `py`) instead of `python3`. Activate the
environment in each new terminal before running the commands below:

- Linux and macOS: `source .venv/bin/activate`
- Windows (cmd): `call .venv\Scripts\activate`
- Windows (PowerShell): `.venv\Scripts\activate`

```
python -m pip install -e ".[test]"
```

Without activating, call the environment's Python directly instead of
`python`: `.venv/bin/python` (Linux, macOS) or `.venv\Scripts\python`
(Windows).

Graphviz (the `dot` program) must also be installed, as for normal use.
Any Graphviz version can be used; see below.

Repeat the `pip install` command when the dependencies in `setup.py` change.

## Running the tests

```
python -m pytest                           # all tests
python -m pytest -x                        # stop at the first failure
python -m pytest -k demo01                 # only tests whose name contains "demo01"
python -m pytest tests/test_regression.py  # only one test file
python -m pytest -vv                       # show full differences on failure
```

A summary at the end lists skipped tests and expected failures (see below).

## Kinds of tests

### Focused tests (`tests/test_*.py`)

Small harnesses defined directly in Python, checking one behavior each,
for example a BOM quantity in `tests/test_bom.py`. Add a test like this
for each bug fix or new feature, in the same commit as the change.

A test for a known, not yet fixed bug can be committed with
`@pytest.mark.xfail(reason="#<issue>: <short description>")`. The test
suite then passes while the bug exists. When the bug is fixed, the test
passes unexpectedly, which is reported as a failure (`xfail_strict` in
`pyproject.toml`) as a reminder to remove the marker in the same commit.

### Regression test of generated output (`tests/test_regression.py`)

Every YAML input in `examples/`, `tutorial/` and `tests/` is processed into
a temporary folder. The output is compared with the **regression
references** in [`tests/references/`](../tests/references/), stored with the
same relative path as the input (for example
`tests/references/examples/ex01.gv` for `examples/ex01.yml`).

Graphviz versions differ between computers and produce different `.svg`
and `.png` layouts from the same `.gv` file. The references therefore only
contain what WireViz itself controls, normalized so that they are the same
on every computer:

| Reference | Content |
|---|---|
| `<name>.gv` | Graphviz input, without the WireViz version line; image paths relative to the input file's folder (with `/`) |
| `<name>.tsv` | BOM |
| `<name>.html` | HTML page without the embedded SVG |
| `<name>.svg.txt` | node/edge titles and texts of the SVG, without layout |

The PNG output is only checked to be a valid file. Line endings are
ignored, so the tests also pass with CRLF line endings on Windows.

The test also calls WireViz as a library with the file path as a string,
and with the YAML data as a string and as a dict, returning the diagram in
memory instead of writing files. The returned SVG content is compared with
the same `.svg.txt` reference, and the returned PNG data is checked to be
valid.

### Command line (`tests/test_cli.py`)

Runs the `wireviz` command with its options (`-f`, `-o`, `-O`, `-p`, `-V`,
several input files) and compares the generated files with the same
references. The messages printed while running are not checked, so they
can change without breaking the tests. It also checks that WireViz starts
in each supported way: the installed `wireviz` command,
`python -m wireviz.wv_cli` and `python src/wireviz/wv_cli.py`.

### Paths to images and templates (`tests/test_paths.py`)

Each scenario builds a small project with several input folders (main
input, `--prepend` files, extra image folders) and records what happens:
the exit status or error, which image files end up in the diagram
(relative to the project folder), and which HTML template is used. The
record is compared with `tests/references/paths/<scenario>.txt`.

The records describe the current behavior, whether right or wrong, so any
change in how paths are handled shows up as a reference difference: an
intended change is accepted with `--update-references`, like other output.
Scenarios where several folders contain the same relative path are run
several times with different hash seeds, to detect results that vary
between runs; if the runs disagree, the record says "varies between runs"
and lists the variants.

## Which generated files to commit

There are two kinds of generated files, with different rules:

| Files | Purpose | When to commit |
|---|---|---|
| Example outputs next to the inputs in `examples/`, `tutorial/` (`.gv`, `.tsv`, `.svg`, `.png`, `.html`, `readme.md`) | browsing on GitHub or locally, and comparing with `build_examples.py compare` | **Not in PRs.** They depend on the Graphviz version of the person building them, and many PRs changing them conflict. The maintainer rebuilds them in separate commits (see [buildscript.md](buildscript.md)). |
| Regression references in `tests/references/` | automatic comparison by the tests | **In the same commit** as the code change that intentionally changes the output, or as a new or changed test input. They do not depend on the Graphviz version. |

Update the references in these cases:

- **A code change intentionally changes the output.** Run
  `python -m pytest --update-references`, check the differences
  with `git diff tests/references/`, and commit only the changes you expect,
  together with the code change. The reference diff shows reviewers what
  the change does to the output.

  Only the references of the selected tests are written, so the update can
  be limited to the intended outputs while other failing tests keep their
  expected references:

  ```
  python -m pytest --update-references -k demo01             # all outputs of one input
  python -m pytest --update-references -k "demo01 and tsv"   # only its BOM
  python -m pytest --update-references -k tutorial           # one folder
  ```

  `-k` matches parts of the test names, which contain the input path and
  the reference suffix, for example
  `test_output_matches_reference[.tsv-examples/demo01.yml]`.
  `--collect-only` lists the selected tests without running them.
- **A new test case.** Add the YAML file in a suitable folder below
  `tests/` (or a new example in `examples/`), run the tests with
  `--update-references`, and commit the input together with its new
  references. Without references the test fails, so they cannot be
  forgotten.
- **An input is removed or renamed.** Delete or rename its references too;
  a test reports references without input.

Do not update references to make an unexpected difference go away; find
its cause first. If two PRs change the same references, do not merge the
reference files by hand: after rebasing, run `--update-references` again
and check the result.
