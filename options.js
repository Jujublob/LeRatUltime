const { normalizeSettings } = globalThis.LeRatShared;
const wsUrl = document.getElementById('wsUrl');
const token = document.getElementById('token');
const requireConfirmation = document.getElementById('requireConfirmation');
const status = document.getElementById('status');

async function loadSettings() {
  const result = await chrome.storage.local.get(['leratultimeSettings', 'leratultimeConnection']);
  const settings = normalizeSettings(result.leratultimeSettings || {});
  wsUrl.value = settings.wsUrl;
  token.value = settings.token;
  requireConfirmation.checked = settings.requireConfirmation;
  const connection = result.leratultimeConnection;
  if (connection) {
    status.textContent = `Connexion: ${connection.state} — ${connection.message}`;
  }
}

document.getElementById('save').addEventListener('click', async () => {
  try {
    const settings = normalizeSettings({
      wsUrl: wsUrl.value,
      token: token.value,
      requireConfirmation: requireConfirmation.checked,
    });
    await chrome.storage.local.set({ leratultimeSettings: settings });
    const response = await chrome.runtime.sendMessage({ type: 'settings_updated', settings });
    if (!response?.ok) {
      throw new Error(response?.error || 'Impossible de mettre à jour la connexion');
    }
    status.textContent = 'Paramètres enregistrés et connexion actualisée.';
  } catch (error) {
    status.textContent = error.message;
  }
});

loadSettings().catch((error) => {
  status.textContent = error.message;
});
