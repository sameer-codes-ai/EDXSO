const byId = (id) => document.getElementById(id);
const configuration = fetch('/config.json', { cache: 'no-store' }).then((response) => {
  if (!response.ok) throw new Error('Studio configuration is unavailable.');
  return response.json();
});
let token;
let jobPoll;
let pendingSubmission;

async function api(path, options = {}) {
  const { apiBase } = await configuration;
  const url = new URL(`${apiBase}${path}`, location.origin);
  if (url.origin !== location.origin) throw new Error('The studio API must use this origin.');
  const headers = new Headers(options.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(url, { ...options, headers });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === 'string' ? body.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  return body;
}

function feedback(id, message, problem = false) {
  byId(id).textContent = message;
  byId(id).classList.toggle('error', problem);
}

function setSession(email) {
  for (const id of ['session', 'workspace', 'credits']) byId(id).hidden = !token;
  byId('sign-in').hidden = !!token;
  byId('account-label').textContent = email || '';
}

async function refreshCredits() {
  const credits = await api('/credits');
  byId('available').textContent = credits.available;
  byId('reserved').textContent = credits.reserved;
}

byId('account-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const email = byId('email').value;
  const password = byId('password').value;
  const buttons = Array.from(event.currentTarget.querySelectorAll('button'));
  buttons.forEach((button) => { button.disabled = true; });
  feedback('auth-status', 'Connecting…');
  try {
    if (event.submitter?.value === 'register') {
      await api('/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) });
    }
    const data = await api('/login', { method: 'POST', body: new URLSearchParams({ username: email, password }) });
    token = data.access_token;
    await refreshCredits();
    setSession(email);
    byId('password').value = '';
    byId('description').focus();
    feedback('auth-status', '');
  } catch (error) {
    token = undefined;
    feedback('auth-status', error.message, true);
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
});

byId('logout').addEventListener('click', () => {
  token = undefined;
  clearTimeout(jobPoll);
  pendingSubmission = undefined;
  feedback('job-status', '');
  setSession();
});

async function watch(jobId, sessionToken) {
  if (token !== sessionToken) return;
  try {
    const job = await api(`/jobs/${jobId}`);
    if (token !== sessionToken) return;
    const labels = { pending: 'Waiting for the queue', queued: 'Queued', running: 'Generating', succeeded: 'Simulation complete', failed: 'Generation failed. Reserved credits released.' };
    feedback('job-status', `${labels[job.status] || job.status} · ${job.id}`, job.status === 'failed');
    if (job.status === 'succeeded' || job.status === 'failed') {
      await refreshCredits();
    } else {
      jobPoll = setTimeout(() => watch(jobId, sessionToken), 3000);
    }
  } catch (error) {
    if (token === sessionToken) feedback('job-status', error.message, true);
  }
}

byId('generation-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const sessionToken = token;
  const button = event.submitter;
  const description = byId('description').value.trim();
  if (pendingSubmission?.description !== description) {
    pendingSubmission = { description, key: crypto.randomUUID() };
  }
  button.disabled = true;
  feedback('job-status', 'Submitting…');
  try {
    const job = await api('/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Idempotency-Key': pendingSubmission.key },
      body: JSON.stringify({ description }),
    });
    if (token !== sessionToken) return;
    pendingSubmission = undefined;
    clearTimeout(jobPoll);
    feedback('job-status', `Accepted · ${job.id}`);
    await refreshCredits();
    watch(job.id, sessionToken);
  } catch (error) {
    if (token === sessionToken) feedback('job-status', error.message, true);
  } finally {
    button.disabled = false;
  }
});

byId('show-examples').addEventListener('click', async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  feedback('demo-status', '');
  try {
    await api('/demo/challenge', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"confirmed":true}' });
    const data = await api('/demo');
    const entries = data.examples.map((example) => {
      const li = document.createElement('li');
      li.textContent = example;
      return li;
    });
    byId('example-list').replaceChildren(...entries);
  } catch (error) {
    feedback('demo-status', error.message, true);
  } finally {
    button.disabled = false;
  }
});
