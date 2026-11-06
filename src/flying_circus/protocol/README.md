# Monty wire schema

`monty.proto` is copied from Monty commit `591527397445bf734873252d1ee20c1b6308fe7f`.
The benchmark client supports versions 5–7 for its text-only Configure, Feed, Reset and Print exchange.
These fields retain their wire encoding across those versions; the client does not export values or service OS calls.
It tries version 7 first and restarts with a supported version advertised by a rejecting worker.
Unknown protocol versions remain errors.
The schema and generated client are covered by the accompanying `MONTY_LICENSE`.

Regenerate from this directory:

```sh
uv run --no-project --with grpcio-tools==1.78.0 python -m grpc_tools.protoc \
  -I . --python_out=. monty.proto
```
