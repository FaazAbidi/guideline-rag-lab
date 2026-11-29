# Security policy

## Reporting a vulnerability

Please do not report security problems in public issues. Use GitHub's [private vulnerability reporting](https://github.com/FaazAbidi/guideline-rag-lab/security/advisories/new) instead. You will get an answer as soon as possible, and a fix will be published once it is ready.

## Things to know

- `grl serve` has no login. It listens only on `127.0.0.1` unless you pass `--public`; do not expose it to a network you do not trust.
- Model endpoints are restricted to loopback and private addresses unless cloud use is enabled explicitly. API keys are read from environment variables and are never stored in the workspace.
- `grl` is a research tool and is not intended for clinical use.
