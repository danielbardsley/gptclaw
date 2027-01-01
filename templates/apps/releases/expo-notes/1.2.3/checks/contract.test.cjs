const { test } = require('node:test');
const assert = require('node:assert/strict');
const { generate } = require('./contract.cjs');

const event = {
  type: 'object',
  required: ['active'],
  properties: {
    active: { type: 'boolean' },
    label: { type: 'string', maxLength: 32 },
    readings: { type: 'array', items: { type: 'number' } },
    parent: {
      anyOf: [{ $ref: '#/components/schemas/Event' }, { type: 'null' }],
    },
  },
};
const operation = { operationId: 'record', responses: { 201: {} } };
const source = {
  openapi: '3.1.0',
  paths: { '/api/v2/events': { post: operation } },
  components: { schemas: { Event: event } },
};

test('models and routes follow the contract, including validation changes', () => {
  const output = generate(source);
  assert.match(output, /"record": "\/v2\/events"/);
  assert.match(output, /"active": boolean/);
  assert.match(output, /"readings"\?: \(number\)\[\]/);
  assert.match(output, /"parent"\?: \(Event \| null\)/);
  const reordered = Object.fromEntries(Object.entries(source).reverse());
  assert.equal(output, generate(reordered));
  const changed = structuredClone(source);
  changed.components.schemas.Event.properties.label.maxLength++;
  assert.notEqual(output, generate(changed));
});

test('ambiguous operations and unknown models fail closed', () => {
  for (const paths of [
    {},
    { '/events': { get: operation, post: operation } },
    { '/events': { get: { responses: { 200: {} } } } },
  ])
    assert.throws(() => generate({ ...source, paths }));
  for (const model of [
    { $ref: '#/components/schemas/Missing' },
    { $ref: 'https://example.invalid/schema' },
    { type: 'unsupported' },
  ])
    assert.throws(() =>
      generate({ ...source, components: { schemas: { Event: model } } }),
    );
});
