import assert from 'node:assert/strict';
import test from 'node:test';
import { feedbackBody, reference, replyBubbles } from '../static/js/replies.js';

test('multiple replies stay in order and provide one feedback target', () => {
  const knowledge = { id: 7 };
  const turns = replyBubbles({ messages: ['one', 'two'], interaction_id: 'id', knowledge });
  assert.deepEqual(turns, [
    { sender: 'bot', text: 'one' },
    { sender: 'bot', text: 'two', interactionId: 'id', knowledge },
  ]);
  const body = feedbackBody({ ...turns[1], rating: 'good', userMessage: 'private' }, ' ok ');
  assert.deepEqual(JSON.parse(body), { rating: 'good', interaction_id: 'id', comment: 'ok' });
});

test('legacy replies render and empty messages fail visibly', () => {
  assert.equal(replyBubbles({ reply: 'नमस्ते' })[0].text, 'नमस्ते');
  for (const messages of [[], [' '], ['a', 9], 'invalid']) {
    assert.throws(() => replyBubbles({ messages }));
  }
});

test('sources distinguish review status, date and version and reject unsafe links', () => {
  const entry = { content_version: 2, source_url: 'javascript:alert(1)' };
  assert.equal(reference(entry, 'en').url, null);
  assert.match(reference(entry, 'en').label, /Unreviewed/);
  const reviewed = reference({ ...entry, source_url: 'https://example.invalid',
    review_status: 'reviewed', reviewed_at: '2020-02-02' }, 'hi');
  assert.equal(reviewed.label, 'समीक्षित · 2020-02-02 · v2');
  assert.equal(reviewed.url, 'https://example.invalid');
});
