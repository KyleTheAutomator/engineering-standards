# Adoption and verification plan

The Rust pilot installs hooks via just setup and checks selected rules. It does not configure branch protection.
Review the applicable rule IDs in each PR. Check that links resolve, IDs are unique and the language,
workload and project rules agree. Do not report missing checks as successful.

1. Inventory the project and existing edits. Measure tests, coverage, permissions and available CI.
2. Pin the reviewed source. Record version, project type, languages and platforms in standards.toml.
   Preserve project files. Track hashes of centrally managed files, update only unchanged copies,
   and preview shared section edits. Keep personal preferences outside the repository.
3. Expand the pilot Rust standards CLI with offline check, verify, init, diff, update, doctor, version,
   status, explain, exceptions and migrate. Require dry runs before writes, machine-readable results,
   conflict handling, idempotence and tests. Never execute untrusted project scripts during inspection.
4. Extend the reusable Rust workflow and templates to other languages. Validate in isolated
   fixtures before a pilot. Assess security, dependency licenses, test coverage and documentation.
5. Remediate gaps before enforcement. Obtain approval for exceptions and verify expiry independently.
   Enable protected branches where supported. Verify both passing and deliberately failing cases.
6. Verify signed tags, SBOM, build provenance, installation and rollback before release.
