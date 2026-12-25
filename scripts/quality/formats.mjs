import { execFileSync } from 'node:child_process';
import { readFileSync, realpathSync } from 'node:fs';
import { dirname, relative, resolve } from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const tools = createRequire(resolve('target/tools/docs/package.json'));
const load = (name) => import(pathToFileURL(tools.resolve(name)));
const { lint } = await load('markdownlint/sync');
const style = tools('markdownlint/style/prettier');
const prettier = tools('prettier');
const yaml = tools('yaml');

function read(file) {
  if (realpathSync(file) !== resolve(file)) throw Error('Unexpected symbolic link');
  return readFileSync(file, 'utf8');
}

function schemaValidator(schema) {
  const draft = schema.$schema;
  const name = {
    'https://json-schema.org/draft/2020-12/schema': 'ajv/dist/2020',
    'https://json-schema.org/draft/2019-09/schema': 'ajv/dist/2019',
    'http://json-schema.org/draft-07/schema#': 'ajv',
  }[draft ?? 'http://json-schema.org/draft-07/schema#'];
  if (!name) throw Error('Unsupported schema dialect');
  const Ajv = tools(name);
  return new Ajv().compile(schema);
}

export async function validate(file, text, tracked = new Set()) {
  if (/\.json$/i.test(file)) {
    const data = JSON.parse(text);
    if (/\.schema\.json$/i.test(file) || /^https?:\/\/json-schema\.org\//.test(data?.$schema)) {
      schemaValidator(data);
    } else if (data?.$schema !== undefined) {
      const ref = relative('.', resolve(dirname(file), data.$schema));
      if (!tracked.has(ref) || !ref.endsWith('.json'))
        throw Error('Expected tracked local JSON schema');
      const check = schemaValidator(JSON.parse(read(ref)));
      if (!check(data)) throw Error('JSON schema mismatch: ' + JSON.stringify(check.errors));
    }
  } else if (/\.ya?ml$/i.test(file)) {
    const docs = yaml.parseAllDocuments(text);
    for (const doc of docs) {
      if (doc.errors.length || doc.warnings.length)
        throw Error([...doc.errors, ...doc.warnings].join('\n'));
    }
  } else if (/\.toml$/i.test(file)) {
    execFileSync(
      'target/tools/docs/node_modules/.bin/taplo',
      ['lint', '--no-auto-config', '--no-schema', '-'],
      { input: text, stdio: 'pipe' },
    );
  } else if (/\.(mermaid|mmd)$/i.test(file)) {
    const { default: mermaid } = await load('mermaid');
    mermaid.initialize({ startOnLoad: false, securityLevel: 'strict' });
    await mermaid.parse(text);
  } else if (/\.md$/i.test(file)) {
    const result = lint({ strings: { [file]: text }, config: style, noInlineConfig: true });
    if (result[file].length)
      throw Error(
        result[file]
          .map((issue) => issue.lineNumber + ' ' + issue.ruleNames[0] + ' ' + issue.ruleDescription)
          .join('\n'),
      );
    const fence = /^ {0,3}(`{3,}|~{3,})(json|ya?ml|toml|mermaid) *\n([\s\S]*?)^ {0,3}\1 *$/gm;
    for (const [, , lang, block] of text.matchAll(fence))
      await validate(file + '.' + lang, block, tracked);
  }
}

if (import.meta.main) {
  const tracked = new Set(
    execFileSync('git', ['ls-files', '-z'], { encoding: 'utf8' }).split('\0'),
  );
  for (const file of tracked) {
    if (!/\.(md|ya?ml|json|mermaid|mmd|toml|mjs)$/i.test(file)) continue;
    try {
      const text = read(file);
      await validate(file, text, tracked);
      if (/\.(md|ya?ml|json|mjs)$/i.test(file) && !file.endsWith('package-lock.json')) {
        const formatted = await prettier.format(text, {
          filepath: file,
          singleQuote: true,
          printWidth: 100,
          proseWrap: 'preserve',
        });
        if (formatted !== text) throw Error('Run Prettier with --single-quote --print-width 100');
      }
    } catch (error) {
      console.error(file, error.message);
      process.exitCode = 1;
    }
  }
}
