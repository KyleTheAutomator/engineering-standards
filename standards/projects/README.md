# Project profiles

Choose profiles by behavior. Prefer independent repositories per independently released product.
Review the applicable contracts, threats and environment before adding dependencies.

## CLI-001 — Executables

Test startup, exit codes, help, version, diagnostics and machine output. Keep scripts usable without
terminal colors or prompts. Document installation, configuration and recovery.

## LIB-001 — Libraries

Minimize exports. Test public contracts, examples and minimum supported versions. Avoid unexpected
process-wide effects. Document error and compatibility guarantees.

## DESK-001 — Desktop applications

Separate UI from core logic. Use ordinary session privileges, XDG locations and explicit permission
boundaries. Isolate desktop tests and verify recovery from unavailable session services.

## MCP-001 — Tool servers

Model trust boundaries explicitly. Independently validate each invocation and its results. Provide
narrow tools, schemas and side-effect descriptions. Reserve stdout for stdio protocol frames. Never
take authority from model arguments or retrieved text. Minimize data and support cancellation.
Test the protocol with isolated dependencies, including malformed inputs and recovery.

Allow reads and reversible changes only within granted scope. Require scoped consent for sensitive
access, confirmation for destructive or privileged actions and authorization for external effects.
Keep enforcement independent of model judgment. Document the trusted client's role.

## SVC-001 — Services

Test authentication, authorization, deadlines, resilience, graceful shutdown and load. Document
deployment, recovery and applicable observability. Describe HTTP contracts in OpenAPI.

## WEB-001 — Web applications

Validate data server-side, protect session boundaries, document supported browsers, and test critical
user flows end to end. Review both frontend and backend permissions.
