# HMRC sandbox client (DooDoc)
Application-restricted OAuth2 client + Hello World smoke test.

    ./scripts/run_tests.sh        # unit tests (mocked, no credentials)
    ./scripts/smoke_test.sh       # live sandbox call (needs .env)

Copy .env.example to .env and fill in sandbox credentials. Never commit .env.
