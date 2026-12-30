def pytest_addoption(parser):
    parser.addoption(
        "--update-references",
        action="store_true",
        help="write regression references in tests/references/ instead of comparing",
    )
