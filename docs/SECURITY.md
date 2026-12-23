# Security boundaries

This is a local engineering demonstration. Use synthetic accounts and questions. Medical content, public service hardening and rights clearance require independent review.

## Before operation

- Serve only the ten files in `frontend/public/tour` for the standalone experience. Keep notices with the files. Restrict external connections and do not inject tracking. A hosting provider can still log requests.
- Bind demonstration services to loopback. Isolate Rasa, its action worker and SQLite from public access. Keep model loading limited to trusted archives with the expected digest. Never run a model received from a visitor.
- Use separate secrets for Flask and JWT signing. Preserve CSRF checks, cookie settings, role and owner checks, rate limiting and independent review. Use TLS and secure cookie settings before any approved non-local service.
- Keep history optional. Protect SQLite files, keys, backups, exports and operator access. Application data is not encrypted at rest by these controls. A timer for context is separate from database history retention.
- Normal retrieval must withhold unreviewed answers. Test records are illustrative only. Preview must remain private and clearly labeled. Optional local retrieval never authorizes publication.
- Install locked dependencies in isolated environments and review updates independently. Do not enable external AI, embeddings, analytics or translation integrations for troubleshooting.

Report suspected issues privately to the maintainer using synthetic reproduction steps. Omit live conversations, database extracts, credentials and raw tracker state. See [data flow](../README.md#architecture) and [privacy limits](../README.md#privacy-and-security).
