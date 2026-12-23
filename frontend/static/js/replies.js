// A turn can contain several bubbles. Its last bubble owns the single rating.
export function replyBubbles(data) {
  const messages = data.messages ?? [data.reply];
  if (!Array.isArray(messages) || !messages.length ||
      messages.some(text => typeof text !== 'string' || !text.trim())) {
    throw new Error('No reply');
  }
  return messages.map((text, i) => ({
    sender: 'bot',
    text,
    ...(i === messages.length - 1 && {
      interactionId: data.interaction_id,
      knowledge: data.knowledge,
    }),
  }));
}

export function feedbackBody({ interactionId, rating }, comment) {
  return JSON.stringify({ interaction_id: interactionId, rating, comment: comment.trim() });
}

export function reference(knowledge, language) {
  const reviewed = knowledge.review_status === 'reviewed';
  const status = language === 'hi'
    ? (reviewed ? 'समीक्षित' : 'समीक्षा बाकी है')
    : (reviewed ? 'Reviewed' : 'Unreviewed');
  const date = reviewed && knowledge.reviewed_at ? ' · ' + knowledge.reviewed_at : '';
  const url = /^https?:\/\//i.test(knowledge.source_url || '') ? knowledge.source_url : null;
  return {
    label: (reviewed ? '' : (language === 'hi' ? 'परीक्षण · ' : 'Development preview · ')) + status + date + ' · v' + knowledge.content_version,
    title: knowledge.source_title || (url ? (language === 'hi' ? 'स्रोत' : 'Source') : ''),
    url,
  };
}
