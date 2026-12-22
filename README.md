# LeRatUltime — extension Chrome

Extension Chrome MV3 locale qui communique avec le programme Termux via un WebSocket sur `127.0.0.1` ou une IP locale privée.

Le prototype supporte uniquement `https://chat.qwen.ai/`, avec le modèle `qwen4-max` et les variantes `rapid`, `reflection` et `auto`. Il ne lit ni cookies, ni identifiants, ni stockage du site. La confirmation Chrome est active par défaut.

## Installation dans Chrome

Ouvre `chrome://extensions`, active le mode développeur, puis charge la racine de cette branche comme extension non empaquetée. Après extraction du ZIP, sélectionne le dossier qui contient `manifest.json` à sa racine.

Ouvre les options de l’extension depuis sa fiche dans `chrome://extensions` ou depuis son icône, puis renseigne :

- `ws://127.0.0.1:8765` comme adresse WebSocket sur un PC Linux, ou l’URL privée affichée par Termux sur Chromebook ;
- le même jeton local que celui configuré dans le programme Termux ;
- la confirmation avant chaque action, activée par défaut.

Le programme Termux de base et la configuration opencode sont sur la branche `main`.

## Chromebook sans Crostini

Lance Termux avec `--auto-interface`, puis copie dans les options l’URL WebSocket exacte affichée par le serveur, par exemple `ws://100.115.92.2:8765`. L’extension accepte les IP privées `10/8`, `172.16/12`, `192.168/16` et CGNAT `100.64/10`, mais refuse les IP publiques et `0.0.0.0`.

L’API opencode reste sur `http://127.0.0.1:8766/v1` dans Termux. La connexion entre ChromeOS et Termux via une IP locale doit encore être validée sur le Chromebook.

## Tests

```bash
make test
```

## Limites du prototype

- Sur Chromebook, la connexion ChromeOS ↔ Termux via une IP locale reste à tester sur l’appareil.
- Les sélecteurs du site Qwen peuvent changer ; l’extraction de la réponse doit être adaptée si la page évolue.
- Le prototype envoie le texte final dans un seul chunk SSE, sans streaming progressif depuis la page.
- Les statuts détaillés sont envoyés au serveur Termux, mais opencode affiche surtout son propre état d’attente.
- Les autres sites et modèles devront être ajoutés via des adaptateurs dédiés.
