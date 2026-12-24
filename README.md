# LeRatUltime — pont terminal Chrome ACP

Ce programme relie opencode dans Termux à la **vraie extension officielle Chrome ACP**.

Il n’utilise plus :

- de second WebSocket LeRatUltime ;
- d’extension Chrome personnalisée ;
- de variable `LERATULTIME_TOKEN`.

Le pont appelle les outils MCP officiels de Chrome ACP : `browser_tabs`, `browser_read` et `browser_execute`.

## Architecture

- Chrome ACP exécute le proxy officiel et son agent ACP.
- L’extension officielle Chrome ACP communique avec ce proxy sur `/ws`.
- Le pont Python de ce dépôt appelle les outils navigateur de Chrome ACP sur `/mcp`.
- opencode communique avec le pont Python sur `http://127.0.0.1:8766/v1`.
- Le provider opencode est `chrome_acp`, le modèle est `chrome_acp/qwen4-max`.
- Les variantes sont `rapid`, `reflection` et `auto`, avec `reflection` par défaut.

Le prototype cible `https://chat.qwen.ai/` et le modèle `qwen4-max`.

## Installation sur le Chromebook

Ouvrez d’abord [les releases officielles de Chrome ACP](https://github.com/Areo-Joe/chrome-acp/releases), téléchargez `chrome-acp.zip`, puis extrayez-le.

Dans Chrome, ouvrez `chrome://extensions`, activez le mode développeur, choisissez « Charger l’extension non empaquetée » et sélectionnez le dossier extrait qui contient `manifest.json`.

Dans les options de l’extension officielle Chrome ACP, connectez-la à :

```text
ws://100.115.92.2:9315/ws
```

Ouvrez ensuite `https://chat.qwen.ai/` dans Chrome. Le pont terminal utilise cet onglet existant.

Installez le proxy Chrome ACP si ce n’est pas déjà fait, selon sa documentation officielle.

Démarrez le proxy Chrome ACP sur l’IP locale `arc0` :

```bash
acp-proxy --no-auth --host 100.115.92.2 opencode acp
```

Cette commande désactive l’authentification de Chrome ACP. Ne l’utilisez que sur votre réseau local et jamais avec `0.0.0.0` ou une exposition publique.

Clonez la branche du pont terminal :

```bash
git clone --branch vibe/chrome-acp-terminal-996626 https://github.com/Jujublob/LeRatUltime.git "$HOME/LeRatUltime-chrome-acp"
```

Démarrez le pont Termux :

```bash
PYTHONPATH="$HOME/LeRatUltime-chrome-acp" python -m leratultime --models "$HOME/LeRatUltime-chrome-acp/models.json" --acp-url http://100.115.92.2:9315
```

Vérifiez que l’extension officielle est joignable :

```bash
curl http://127.0.0.1:8766/health
```

Vérifiez le catalogue opencode :

```bash
curl http://127.0.0.1:8766/v1/models
```

Si vous n’avez pas de configuration opencode existante, entrez dans le dossier du pont pour utiliser son `opencode.jsonc` :

```bash
cd "$HOME/LeRatUltime-chrome-acp"
```

Lancez opencode :

```bash
opencode
```

Dans opencode, sélectionnez `chrome_acp/qwen4-max` avec `/models`. Vous pouvez ensuite choisir `rapid`, `reflection` ou `auto`.

Si vous avez déjà une configuration opencode, ajoutez le provider `chrome_acp` depuis `opencode.jsonc` sans écraser vos autres providers.

## Statuts et reCAPTCHA

En mode streaming, opencode reçoit les étapes `navigating`, `new_chat`, `variant`, `typing`, `sending`, `waiting_response` et `extraction`.

Si un reCAPTCHA visible est détecté, le pont envoie :

```text
reCAPTCHA détecté, cliquez manuellement
```

L’automatisation attend alors votre intervention. Elle reprend après résolution ou renvoie une erreur claire après expiration.

## Tests

Exécutez les tests avec :

```bash
make -C "$HOME/LeRatUltime-chrome-acp" test
```

## Limites

- L’extension officielle Chrome ACP et l’onglet Qwen doivent être ouverts dans Chrome.
- La connexion ChromeOS ↔ Termux via `arc0` et Chrome Local Network Access reste à valider sur l’appareil.
- Les sélecteurs de Qwen peuvent changer ; les scripts de page peuvent devoir être adaptés.
- La réponse est extraite après stabilization du texte, pas en streaming progressif depuis la page.
- N’exposez pas le proxy Chrome ACP ou le pont opencode sur Internet.
