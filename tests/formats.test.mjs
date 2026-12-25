import assert from 'node:assert/strict';
import test from 'node:test';
import { validate } from '../scripts/quality/formats.mjs';

for (const [file, good, bad] of [
  ['example.md', '# Title\n\n$x$\n', '# Title\n\n### Skipped\n'],
  ['example.yml', 'x: 1', 'x: 1\nx: 2'],
  ['example.toml', 'x = 1', 'x = 1\nx = 2'],
  ['example.json', '{}', '{'],
  ['example.schema.json', '{"type":"integer"}', '{"type":"invented"}'],
  ['example.mmd', 'flowchart TD\nA-->B', 'unknown diagram'],
  ['fenced.md', '# Title\n\n~~~json\n{}\n~~~\n', '# Title\n\n~~~json\n{\n~~~\n'],
]) {
  test(file, async () => {
    await validate(file, good);
    await assert.rejects(validate(file, bad));
  });
}
test('refuse remote schema resolution', async () => {
  await assert.rejects(
    validate('data.json', '{"$schema":"https://example.invalid/schema.json"}'),
    /local JSON schema/,
  );
});
