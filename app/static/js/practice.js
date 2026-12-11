/* Heart-free, server-scored recall. The queue contains prompts, never answers. */
(function () {
  "use strict";
  const root = document.querySelector('[data-practice]');
  if (!root) return;
  const get = (name) => root.querySelector('[data-review-' + name + ']');
  const start = get('start');
  if (!start) return;
  let cards = [];
  let index = 0;
  let correct = 0;
  let busy = false;
  let feedback = false;
  let alreadySaved = 0;
  const missed = [];

  function error(message) {
    get('error').textContent = message;
    get('error').hidden = !message;
  }
  function render() {
    error('');
    feedback = false;
    if (index >= cards.length) {
      get('round').hidden = true;
      get('finish').hidden = false;
      const reviewed = correct + missed.length;
      get('result').textContent = correct + ' of ' + reviewed + (reviewed === 1 ? ' word' : ' words') + ' remembered. Your next reviews are saved.' + (alreadySaved ? ' ' + alreadySaved + ' already saved in another request.' : '');
      const recap = get('recap');
      missed.forEach(function (item) {
        const line = document.createElement('p');
        const word = document.createElement('strong');
        word.textContent = item.answer;
        line.append(word, document.createTextNode(' — ' + item.prompt));
        recap.appendChild(line);
      });
      get('finish-title').focus();
      window.DodoSound.play('complete');
      return;
    }
    const card = cards[index];
    get('counter').textContent = 'Word ' + (index + 1) + ' of ' + cards.length;
    get('progress').max = cards.length;
    get('progress').value = index;
    get('direction').textContent = card.flag + ' Translate into ' + card.language;
    get('prompt').textContent = card.prompt;
    get('prompt').lang = card.source_code;
    get('answer').lang = card.target_code;
    get('answer').value = '';
    get('answer').disabled = false;
    get('check').disabled = false;
    get('skip').disabled = false;
    get('form').hidden = false;
    get('feedback').hidden = true;
    get('answer').focus();
  }
  start.addEventListener('click', async function () {
    start.disabled = true;
    start.setAttribute('aria-busy', 'true');
    try {
      const filter = root.dataset.course ? '?course=' + encodeURIComponent(root.dataset.course) : '';
      const result = await window.DodoAPI.fetch('/api/practice/queue' + filter);
      if (!result.cards.length) {
        window.dodoToast('All caught up! Your next words will be ready soon.', 'success');
        return;
      }
      cards = result.cards;
      root.querySelectorAll('[data-practice-hide]').forEach(function (item) { item.hidden = true; });
      get('panel').hidden = false;
      start.hidden = true;
      render();
      get('panel').scrollIntoView({ behavior: 'instant', block: 'start' });
    } catch (failure) {
      window.dodoToast(failure.message, 'error');
    } finally {
      start.disabled = false;
      start.removeAttribute('aria-busy');
    }
  });
  async function submit(skip) {
    if (busy || feedback) return;
    const value = get('answer').value.trim();
    if (!skip && !value) return;
    busy = true;
    get('check').disabled = true;
    get('skip').disabled = true;
    get('next').disabled = true;
    get('form').setAttribute('aria-busy', 'true');
    error('');
    try {
      const result = await window.DodoAPI.fetch('/api/practice/' + cards[index].id + '/answer', {
        method: 'POST', body: { answer: skip ? '' : value, skip: Boolean(skip) }
      });
      feedback = true;
      if (result.correct) correct += 1;
      else missed.push({ prompt: cards[index].prompt, answer: result.answer });
      get('feedback').classList.toggle('is-correct', result.correct);
      get('feedback-title').textContent = result.correct ? 'That one is taking root! 🌱' : 'A little reminder for next time';
      get('feedback-answer').textContent = result.answer + (result.romanization ? ' · ' + result.romanization : '');
      get('feedback-answer').lang = cards[index].target_code;
      get('schedule').textContent = 'Next review: ' + result.next_review + '.';
      get('speak').dataset.speak = result.answer;
      get('speak').dataset.locale = cards[index].locale;
      get('form').hidden = true;
      get('feedback').hidden = false;
      get('next').textContent = index + 1 === cards.length ? 'Finish review' : 'Next word →';
      get('progress').value = index + 1;
      window.DodoSound.play(result.correct ? 'success' : 'click');
    } catch (failure) {
      if (failure.status === 409) {
        // A lost response or another tab may already have saved this card.
        index += 1;
        alreadySaved += 1;
        render();
        window.dodoToast('This word was already saved. Moving on.', 'info');
      } else {
        error(failure.message);
        get('check').disabled = false;
        get('skip').disabled = false;
      }
    } finally {
      busy = false;
      get('next').disabled = false;
      if (feedback) get('next').focus();
      get('form').removeAttribute('aria-busy');
    }
  }
  get('form').addEventListener('submit', function (event) { event.preventDefault(); submit(false); });
  get('skip').addEventListener('click', function () { submit(true); });
  get('next').addEventListener('click', function () { if (!busy && feedback) { index += 1; render(); } });
})();
