# README for tests
This project uses pytest.

Structure:
- tests/test_core.py - Core converter logic (path management, job validation)
- tests/test_ocio_parser.py - Config parsing and colorspace resolution
- tests/integration/ - Smoke/entrypoint tests (requires Rez/Maketx - skipped typically on dev machines)