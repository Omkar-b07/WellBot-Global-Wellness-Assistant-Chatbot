import { replyBubbles, feedbackBody, reference } from './replies.js';
import { apiFetch } from './api.js';
document.addEventListener('DOMContentLoaded', () => {
    const chatbox = document.getElementById('chatbox');
    const messageForm = document.getElementById('messageForm');
    const userInput = document.getElementById('userInput');
    const errorMessage = document.getElementById('errorMessage');
    const langSwitchBtn = document.getElementById('langSwitchBtn');

    function addMessage(sender, text, interactionId, knowledge) {
        const messageWrapper = document.createElement('div');
        messageWrapper.classList.add('message', sender);

        const messageText = document.createElement('span');
        messageText.textContent = text;
        messageWrapper.appendChild(messageText);

        if (knowledge) {
            const note = document.createElement('small');
            const { label, title, url } = reference(knowledge, langSwitchBtn?.dataset.current);
            note.textContent = label + (title ? ' · ' : '');
            note.append(title);
            if (url) {
                note.append(document.createElement('br'), url);
                note.style.overflowWrap = 'anywhere';
            }
            messageWrapper.appendChild(note);
        }

        if (sender === 'bot' && interactionId) {
            const feedbackContainer = document.createElement('div');
            feedbackContainer.classList.add('feedback-container');

            const buttonsDiv = document.createElement('div');
            buttonsDiv.classList.add('feedback-buttons');

            const createFeedbackBtn = (ratingType) => {
                const btn = document.createElement('button');
                btn.classList.add('feedback-btn', ratingType === 'good' ? 'thumb-up' : 'thumb-down');
                btn.dataset.rating = ratingType;
                btn.innerHTML = ratingType === 'good'
                    ? '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"></path></svg>'
                    : '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 15v7a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zM17 2h3a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-3"></path></svg>';

                btn.addEventListener('click', () => {
                    buttonsDiv.style.display = 'none';
                    commentDiv.style.display = 'flex';
                    commentDiv.dataset.rating = ratingType;
                    // Small delay to ensure element is visible before focusing
                    setTimeout(() => submitBtn.focus(), 50);
                });
                return btn;
            };

            const thumbUpBtn = createFeedbackBtn('good');
            const thumbDownBtn = createFeedbackBtn('bad');

            buttonsDiv.appendChild(thumbUpBtn);
            buttonsDiv.appendChild(thumbDownBtn);
            feedbackContainer.appendChild(buttonsDiv);

            const commentDiv = document.createElement('div');
            commentDiv.classList.add('feedback-comment-box');
            commentDiv.style.display = 'none';

            const submitBtn = document.createElement('button');
            submitBtn.textContent = 'Submit rating';

            commentDiv.appendChild(submitBtn);
            feedbackContainer.appendChild(commentDiv);

            messageWrapper.appendChild(feedbackContainer);

            const sendFeedback = async () => {
                const rating = commentDiv.dataset.rating;
                if (submitBtn.disabled) return;
                submitBtn.disabled = true;
                try {
                    const response = await apiFetch('/feedback', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: feedbackBody({ interactionId, rating }, ''),
                    });
                    if (!response.ok && response.status !== 409) throw new Error('Feedback failed');
                    feedbackContainer.textContent = 'Thanks for your feedback!';
                } catch {
                    submitBtn.disabled = false;
                    errorMessage.textContent = 'Could not save feedback. Please retry.';
                }
            };

            submitBtn.addEventListener('click', sendFeedback);

        }

        chatbox.appendChild(messageWrapper);
        chatbox.scrollTop = chatbox.scrollHeight;
    }

    if (messageForm) {
        messageForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            const messageText = userInput.value.trim();
            errorMessage.textContent = '';

            if (!messageText || userInput.disabled) return;
            userInput.disabled = true;
            messageForm.setAttribute('aria-busy', 'true');
            errorMessage.textContent = 'Waiting for a reply…';

            addMessage('user', messageText);
            userInput.value = '';

            try {
                const response = await apiFetch('/chat', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ message: messageText }),
                });

                const data = await response.json();

                if (response.ok) {
                    for (const msg of replyBubbles(data)) {
                        addMessage('bot', msg.text, msg.interactionId, msg.knowledge);
                    }
                    errorMessage.textContent = '';
                } else {
                    errorMessage.textContent = data.error || data.msg || 'Error sending message.';
                    if (response.status === 401 || response.status === 422 ) {
                        window.location.href = '/login_page';
                    }
                }
            } catch {
                errorMessage.textContent = 'No reply received. Please retry.';
            } finally {
                if (errorMessage.textContent) userInput.value = messageText;
                userInput.disabled = false;
                messageForm.removeAttribute('aria-busy');
                userInput.focus();
            }
        });
    }

    if (langSwitchBtn) {
        langSwitchBtn.addEventListener('click', async () => {
            const currentLang = langSwitchBtn.dataset.current;
            const newLang = currentLang === 'en' ? 'hi' : 'en';

            langSwitchBtn.disabled = true;
            langSwitchBtn.textContent = "Switching...";

            try {
                const response = await apiFetch('/profile', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ preferred_language: newLang })
                });

                if (response.ok) {
                    window.location.reload();
                } else {
                    alert("Failed to switch language.");
                    langSwitchBtn.disabled = false;
                    langSwitchBtn.textContent = currentLang === 'en' ? 'Switch to Hindi (हिन्दी)' : 'Switch to English';
                }
            } catch {
                alert("Error connecting to server.");
                langSwitchBtn.disabled = false;
                langSwitchBtn.textContent = currentLang === 'en' ? 'Switch to Hindi (हिन्दी)' : 'Switch to English';
            }
        });
    }
});
