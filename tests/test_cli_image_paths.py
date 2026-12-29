from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from click.testing import CliRunner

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
