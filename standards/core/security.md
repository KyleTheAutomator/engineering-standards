# Security, privacy and supply chain

## SEC-001 — Model trust boundaries

Assess each project. Document assets, actors, entry points, trust boundaries, privileges, threats,
controls, assumptions and residual risks for MCP, networked and other high-risk projects. Use formal
models for authentication, privileged services and sensitive data. Revisit material boundary changes.
Default deny, minimize privileges and validate syntax, size, encoding, allowed values, ranges, depth
and semantics at every boundary. Exercise rejected inputs and failure paths in tests.

## SEC-002 — Limit capabilities

Obtain owner approval for elevated privileges, system modifications, unsafe memory, dynamic code
execution, new cryptographic functionality, security bypasses, new outbound communication categories
or external listeners. Prefer native APIs, local sockets and loopback. Authenticate protected access,
validate destinations and TLS, and bound requests and rates. Use maintained cryptographic libraries
and secure randomness. Never design custom cryptography. Review key storage and rotation.

## SEC-003 — Isolate resources

Execute fixed programs with separate validated arguments and minimal environments. Avoid shell
interpolation. Limit output, check status and reap processes on timeout. Use secure temporary paths,
guard against traversal, links and races, and prefer atomic replacements. Default to 0700 private
directories, 0600 private files, 0644 public documents and 0755 executables. Preserve tighter controls.

## PRIV-001 — Minimize data

No advertising or behavioral tracking. External reporting, analytics and telemetry require owner
approval and explicit user opt-in. Never transmit diagnostics automatically without consent.
Allowlist log fields, prevent injection and exclude secrets, personal data, raw bodies, environment
dumps, clipboard, screenshots, keystrokes, private titles and documents at every verbosity level.

## SEC-004 — Protect credentials

Use OS secret stores, protected files, systemd credentials, CI secrets or short-lived federation.
Scope, rotate and revoke credentials. Never commit, log, hardcode, pass on the command line or
include real credentials in examples. Use synthetic test credentials. Scan history and changes.
Treat exposed secrets as compromised. Report findings privately.

## SEC-005 — Triage exposure

Assess active exploitation immediately. Target critical fixes within 24 hours, high within 7 days,
medium within 30 and low within 90. Block affected releases for high and critical findings.
Document reachability and false-positive evidence. Obtain approval for risk acceptance. Track
remediation privately until disclosure is safe.

## DEP-001 — Vet additions and updates

Prefer the standard library. Assess necessity, alternatives, provenance, maintenance, security,
licenses, maturity, documentation, complexity, performance and portability. Inspect native code,
macros and installation hooks. Require approval for high-risk, abandoned, experimental or restricted
dependencies and new security architecture. Remove unused dependencies and unnecessary features.
Commit applicable locks. Pin tools, actions by full SHA, images by digest and Git sources by commit.
Build locked. Inspect transitive changes. Vendor only with justification, provenance and notices.

## DEP-002 — Check licensing

Review direct and transitive obligations, preserve notices and document compatibility. MIT, BSD-2,
BSD-3, ISC and Apache-2.0 are generally acceptable when obligations are met. Review MPL and LGPL
integration individually. Obtain approval for GPL, AGPL, proprietary, noncommercial, source-available
or conflicting terms. Block unidentified licenses pending resolution.

## DEP-003 — Automate maintenance

Use Dependabot for weekly patch, minor, image and action updates, separate majors, prompt security
updates and monthly development tools where supported. Auto-merge only verified low-risk patches.
Exclude new direct dependencies, licensing or unexpected graph or hook changes, sensitive manual
reviews, exceptions and inadequate checks. Review minor and major dependency updates. Distinguish
dependency upgrades from policy synchronization and product releases.
