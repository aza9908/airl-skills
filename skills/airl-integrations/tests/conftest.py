# test_outbox.py is a standalone script, not a pytest module: its checks share state and
# run in order from main() against a throwaway schema in PostgreSQL. pytest runs it as a
# whole through tests/test_db_suites.py, which skips unless DATABASE_URL is set.
collect_ignore = ["test_outbox.py"]
