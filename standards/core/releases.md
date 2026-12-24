# Releases and compatibility

## REL-001 — Classify changes

Use SemVer starting at 0.1.0. Increment patch for compatible fixes, minor for compatible features
and deprecations, major for breaking stable changes. Before 1.0, increment minor for breaks and
document migration. Require owner approval for breaking changes, 1.0 and major releases. Establish
intentional stable APIs, tested upgrades, complete documentation, operational automation and no
blockers before 1.0. Distinguish alpha, beta and rc builds from stable channels.

## REL-002 — Publish only verified builds

Only approved CI may publish eligible compatible patches and minors after all checks. Use a release
PR, canonical version metadata, user-facing notes, migration guidance and known limitations.
Require signed annotated immutable v-prefixed tags, verified source, SHA-256 checksums, CycloneDX
JSON SBOM with direct and transitive components, licenses, notices and provenance where supported.
Verify artifacts after publication. Correct defects with new versions. Never replace published assets.
Do not expose signing credentials to agents. Local release commands only prepare candidates.

Publish through GitHub Releases. Document source builds. Offer compressed binaries and applicable
Ubuntu .deb packages for installable Linux applications. Require approval for new channels. Verify
Linux x86_64 and support ARM64 where runtime testing is practical. Prefer package managers. Never
pipe downloaded code directly to a shell or silently check for updates or replace binaries.

## REL-003 — Protect consumers

Respect stable APIs, tool schemas, flags, exit codes, settings, machine output and persistent formats.
Provide a replacement and migration guide. Deprecate for both one stable minor release and 90 days
before breaking removal. Support the current major and maintain security fixes on the previous major
for six months. Before 1.0 support the latest minor. Test migrations, interruption and restoration.
Back up important data and obtain explicit authorization before destructive operations.
