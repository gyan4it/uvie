# Security

## Posture

UVIE is local-first by default:
- Binds REST to `127.0.0.1` unless explicitly configured otherwise.
- Restricts file access to configured allowed input roots.
- Does not fetch arbitrary remote URLs by default.
- Validates media content signatures; rejects path traversal and oversized media.
- Does not write raw media contents to logs.
- Cleans up temporary files after success and failure.

## Vulnerability reporting

Report security issues privately to the project maintainer. Do not open
public issues for security vulnerabilities.

## Model and data

No model weights or datasets ship with this repository. Record every
model/dataset in a licence inventory before distribution or commercial use.
