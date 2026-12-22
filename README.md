# LeRatUltime — extension Chrome

Extension Chrome MV3 locale qui communique avec le programme Termux via un WebSocket sur `127.0.0.1`.

Le prototype supporte uniquement `https://chat.qwen.ai/`, avec le modèle `qwen4-max` et les variantes `rapid`, `reflection` et `auto`. Il ne lit ni cookies, ni identifiants, ni stockage du site. La confirmation Chrome est active par défaut.

## Installation dans Chrome

Ouvre `chrome://extensions`, active le mode développeur, puis charge le dossier `extension` de cette branche comme extension non empaquetée.

Ouvre les options de l’extension depuis sa fiche dans `chrome://extensions` ou depuis son icône, puis renseigne :

- `ws://127.0.0.1:8765` comme adresse WebSocket ;
- le même jeton local que celui configuré dans le programme Termux ;
- la confirmation avant chaque action, activée par défaut.

Le programme Termux et la configuration opencode sont sur la branche `main` de ce dépôt.

## Tests

```bash
make test
```

## Limites du prototype

- Termux et Chrome doivent être sur le même appareil pour utiliser `127.0.0.1`.
- Les sélecteurs du site Qwen peuvent changer ; l’extraction de la réponse doit être adaptée si la page évolue.
- Le prototype envoie le texte final dans un seul chunk SSE, sans streaming progressif depuis la page.
- Les statuts détaillés sont envoyés au serveur Termux, mais opencode affiche surtout son propre état d’attente.
- Les autres sites et modèles devront être ajoutés via des adaptateurs dédiés.
