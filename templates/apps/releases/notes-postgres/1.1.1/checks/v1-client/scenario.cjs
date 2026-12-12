const assert = require('node:assert/strict');
const { NotesClient } = require('./api/client.js');
const client = new NotesClient({ enabled: true, profile: 'development', contractVersion: 1, apiUrl: process.env.GPTCLAW_COMPAT_URL });

module.exports = {
  read: () => client.list(),
  async before() {
    const note = await client.save({ title: 'Native v1 compatibility', body: 'Persisted before migration.' });
    const updated = await client.save({ title: note.title, body: 'The old native client still works.' }, note.id);
    assert.deepEqual(await client.get(note.id), updated);
    assert((await client.list()).items.some(item => item.id === note.id));
    return updated;
  },
  async after(note) {
    assert.deepEqual(await client.get(note.id), note);
    const updated = await client.save({ title: note.title, body: 'Updated after additive migration.' }, note.id);
    assert.equal(updated.id, note.id);
    await client.remove(note.id);
    await assert.rejects(client.get(note.id), { kind: 'missing' });
  },
};
