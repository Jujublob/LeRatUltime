const requestId = new URLSearchParams(location.search).get('requestId');
const summary = document.getElementById('summary');
const prompt = document.getElementById('prompt');
const status = document.getElementById('status');

async function loadRequest() {
  const response = await chrome.runtime.sendMessage({ type: 'get_pending_request', requestId });
  const request = response?.request;
  if (!request) {
    status.textContent = 'Cette demande a expiré ou a déjà été traitée.';
    document.getElementById('approve').disabled = true;
    document.getElementById('deny').disabled = true;
    return;
  }
  summary.textContent = `${request.modelName || request.model} — ${request.variant} — ${request.url}`;
  prompt.textContent = request.prompt;
}

function respond(approved) {
  chrome.runtime.sendMessage({ type: 'confirm_response', requestId, approved }).then(() => {
    window.close();
  });
}

document.getElementById('approve').addEventListener('click', () => respond(true));
document.getElementById('deny').addEventListener('click', () => respond(false));
loadRequest().catch((error) => {
  status.textContent = error.message;
});
