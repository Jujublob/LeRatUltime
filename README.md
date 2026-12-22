# LeRatUltime — programme Termux

Serveur local qui relie opencode dans Termux à une extension Chrome via un WebSocket sur `127.0.0.1`.

L’extension Chrome est livrée séparément sur la branche `vibe/chrome-extension-996626`.

## Architecture

- Termux exécute `python -m leratultime`.
- Le serveur WebSocket écoute sur `ws://127.0.0.1:8765`.
- Le pont HTTP OpenAI-compatible écoute sur `http://127.0.0.1:8766/v1`.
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

- Termux et Chrome doivent être sur le même appareil pour utiliser `127.0.0.1`.
- Le prototype ne lit ni cookies, ni identifiants, ni stockage du site.
- Les sélecteurs du site Qwen peuvent changer ; l’extraction de la réponse doit être adaptée si la page évolue.
- Le prototype envoie le texte final dans un seul chunk SSE, sans streaming progressif depuis la page.
- Les statuts détaillés sont envoyés au serveur Termux, mais opencode affiche surtout son propre état d’attente.
- Les autres sites et modèles devront être ajoutés via des adaptateurs dédiés.
