# LeRatUltime — programme Termux

Serveur local qui relie opencode dans Termux à une extension Chrome via un WebSocket local.

L’extension Chrome est livrée séparément sur sa propre branche `vibe/`.

## Architecture

- Le serveur WebSocket écoute sur `ws://127.0.0.1:8765` par défaut.
- `--auto-interface` détecte automatiquement une IP locale privée pour le WebSocket.
- Le pont HTTP OpenAI-compatible reste strictement sur `http://127.0.0.1:8766/v1` dans Termux.
- opencode utilise le provider `leratultime` configuré dans `opencode.jsonc`.
- Le prototype supporte uniquement le modèle `qwen4-max` sur `https://chat.qwen.ai/`, avec les variantes `rapid`, `reflection` et `auto`.

## Installation rapide dans Termux

Python, pip et git doivent être disponibles. Installe le programme directement depuis la branche GitHub avec une seule commande :

```bash
python -m pip install --user "git+https://github.com/Jujublob/LeRatUltime.git@vibe/chromebook-termux-996626"
```

Si Python, pip ou git manque :

```bash
pkg install python python-pip git
```

## Lancement

Choisis un jeton local et lance le serveur avec la détection automatique :

```bash
env LERATULTIME_TOKEN='<VOTRE_JETON_LOCAL>' python -m leratultime --auto-interface
```

Remplace `<VOTRE_JETON_LOCAL>` par le jeton qui sera aussi saisi dans les options de l’extension Chrome.

Le serveur affiche séparément :

- l’URL WebSocket à copier dans l’extension Chrome ;
- l’API OpenCode locale, toujours sur `http://127.0.0.1:8766/v1`.

## Chromebook sans Crostini

Termux Android et ChromeOS Chrome n’utilisent pas le même loopback. `--auto-interface` liste les interfaces IPv4 avec `ioctl(SIOCGIFCONF)` et choisit une adresse locale privée, en préférant le réseau CGNAT `100.64.0.0/10`.

Le nom `arc0` n’est plus obligatoire. Si aucune adresse locale privée n’est visible, le message d’erreur liste les interfaces détectées. Ne passe ni en root, ni en mode développeur ChromeOS.

La connexion entre ChromeOS Chrome et Termux doit encore être validée sur l’appareil ; les tests sandbox ne le prouvent pas.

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

Depuis un clone du dépôt, exécute les tests du programme Termux :

```bash
make test
```

## Limites du prototype

- La connexion ChromeOS ↔ Termux via une IP locale doit encore être validée sur le Chromebook.
- Le prototype ne lit ni cookies, ni identifiants, ni stockage du site.
- Les sélecteurs du site Qwen peuvent changer ; l’extraction de la réponse doit être adaptée si la page évolue.
- Le prototype envoie le texte final dans un seul chunk SSE, sans streaming progressif depuis la page.
- Les statuts détaillés sont envoyés au serveur Termux, mais opencode affiche surtout son propre état d’attente.
- Les autres sites et modèles devront être ajoutés via des adaptateurs dédiés.
