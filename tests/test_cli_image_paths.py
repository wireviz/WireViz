from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from click.testing import CliRunner
from PIL import Image

from wireviz.wireviz import parse
from wireviz.wv_cli import wireviz


class ImagePathTests(TestCase):
    def test_main_directory_then_unique_prepend_directories_in_argument_order(self):
        runner = CliRunner()
        with TemporaryDirectory() as tmp, patch("wireviz.wv_cli.wv.parse") as parse:
            main = Path(tmp, "main/input.yml")
            first = Path(tmp, "first/lib.yml")
            second = Path(tmp, "second/lib.yml")
            extra = Path(tmp, "first/extra.yml")
            for path in (main, first, second, extra):
                path.parent.mkdir(exist_ok=True)
                path.touch()

            for a, b in ((first, second), (second, first)):
                args = [str(main), "-p", str(a), "-p", str(b), "-p", str(extra)]
                result = runner.invoke(wireviz, args)
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertEqual(
                    parse.call_args[1]["image_paths"], [main.parent, a.parent, b.parent]
                )

    def test_parse_searches_beside_input_then_in_caller_order(self):
        with TemporaryDirectory() as tmp:
            main, first, second = (
                Path(tmp, name) for name in ("main", "first", "second")
            )
            for directory in (main, first, second):
                directory.mkdir()
                Image.new("RGB", (4, 2)).save(directory / "con.png")
            source = main / "input.yml"
            source.write_text(
                "connectors:\n  X1:\n    pincount: 1\n    image: {src: con.png}\n"
                "connections:\n  - [X1]\n"
            )

            def chosen(paths):
                harness = parse(source, return_types="harness", image_paths=paths)
                return Path(harness.connectors["X1"].image.src)

            other = first / "other.yml"
            other.write_text(source.read_text())
            for path in (source, other):
                harness = parse(path, return_types="harness")
                self.assertEqual(
                    Path(harness.connectors["X1"].image.src),
                    (path.parent / "con.png").resolve(),
                )

            paths = [first, second]
            self.assertEqual(chosen(paths), (main / "con.png").resolve())
            self.assertEqual(paths, [first, second])
            (main / "con.png").unlink()
            self.assertEqual(chosen(paths), (first / "con.png").resolve())
            self.assertEqual(chosen([second, first]), (second / "con.png").resolve())
            self.assertEqual(chosen(str(first)), (first / "con.png").resolve())
            self.assertEqual(chosen(second), (second / "con.png").resolve())
