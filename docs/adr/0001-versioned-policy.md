# Versioned policy distribution

Accepted on 2026-12-24 for implementation.

Independent projects must build offline and retain reviewable requirements. Pin policy versions,
synchronize applicable files locally and reference reusable CI by immutable commit. Remote-only lookup
would make offline checks unreliable. Manual copies drift and submodules complicate initial setup.
Track provenance, preview changes and preserve local edits. Review upstream changes before adoption.
