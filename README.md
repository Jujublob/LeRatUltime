# LeRatUltime — programme Termux

Serveur local qui relie opencode dans Termux à une extension Chrome via un WebSocket local.

L’extension Chrome est livrée séparément sur sa propre branche `vibe/`.

## Architecture

- Termux exécute `python -m leratultime`.
- Le serveur WebSocket écoute sur `ws://127.0.0.1:8765`, ou sur l’IP locale détectée avec `--interface arc0` sur Chromebook.
- Le pont HTTP OpenAI-compatible reste strictement sur `http://127.0.0.1:8766/v1` dans Termux.
- opencode utilise le provider `leratultime` configuré dans `opencode.jsonc`.
- Le prototype supporte uniquement le modèle `qwen4-max` sur `https://chat.qwen.ai/`, avec les variantes `rapid`, `reflection` et `auto`.

## Installation dans Termux

Place-toi à la racine du dépôt. Si ton clone est dans `~/LeRatUltime`, utilise cette commande :

```bash
cd ~/LeRatUltime
```

Vérifie que tu es bien à la racine :

```bash
pwd
```

Installe Python, pip et make :

```bash
pkg install python python-pip make
```

Crée un environnement virtuel :

```bash
python -m venv .venv
```

Installe les dépendances :

```bash
.venv/bin/pip install -r requirements.txt
```

Choisis un jeton local et définis-le pour le serveur :

```bash
env LERATULTIME_TOKEN='<VOTRE_JETON_LOCAL>' .venv/bin/python -m leratultime
```

Remplace `<VOTRE_JETON_LOCAL>` par le jeton qui sera aussi saisi dans les options de l’extension Chrome.

## Chromebook sans Crostini

Sur un Chromebook, Termux Android et ChromeOS Chrome n’utilisent pas le même loopback. Lance plutôt le serveur avec la détection de l’IP de l’interface Android :

```bash
env LERATULTIME_TOKEN='<VOTRE_JETON_LOCAL>' .venv/bin/python -m leratultime --interface arc0
```

Le serveur affiche alors une URL WebSocket comme `ws://100.115.92.2:8765`. Copie exactement cette URL dans les options de l’extension Chrome, avec le même jeton. L’API opencode reste joignable dans Termux sur `http://127.0.0.1:8766/v1`.

La détection utilise `ioctl(SIOCGIFADDR)` et ne demande ni root, ni accès à `/proc/net/dev`. Si elle échoue, le message d’erreur exact doit être transmis ; ne passe ni en root, ni en mode développeur ChromeOS.

## Configuration opencode

Ajoute le contenu de `opencode.jsonc` à ta configuration opencode existante, ou utilise-le comme configuration de projet. Le provider s’appelle `leratultime` et le modèle `leratultime/qwen4-max`.

Lance opencode avec le même jeton :

```bash
env LERATULTIME_TOKEN='<VOTRE_JETON_LOCAL>' opencode
```

Dans opencode, utilise `/models` pour sélectionner `leratultime/qwen4-max`. Les variantes configurées sont `rapid`, `reflection` et `auto`.

## Vérification

Avec le serveur Termux démarré, vérifie l’API locale :

```bash
curl http://127.0.0.1:8766/health
```

Vérifie le catalogue authentifié :

```bash
curl -H "Authorization: Bearer <VOTRE_JETON_LOCAL>" http://127.0.0.1:8766/v1/models
```

Exécute les tests du programme Termux :

```bash
make test
```

## Limites du prototype

- Sur Chromebook, la connexion entre ChromeOS Chrome et Termux via `arc0` doit encore être validée sur l’appareil ; les tests sandbox ne le prouvent pas.
- Le prototype ne lit ni cookies, ni identifiants, ni stockage du site.
- Les sélecteurs du site Qwen peuvent changer ; l’extraction de la réponse doit être adaptée si la page évolue.
- Le prototype envoie le texte final dans un seul chunk SSE, sans streaming progressif depuis la page.
- Les statuts détaillés sont envoyés au serveur Termux, mais opencode affiche surtout son propre état d’attente.
- Les autres sites et modèles devront être ajoutés via des adaptateurs dédiés.
