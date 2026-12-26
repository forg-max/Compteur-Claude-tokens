# Compteur-Claude-tokens

Un tableau de bord pour voir combien de tokens tu consommes avec Claude Code : total, valeur en dollars au tarif de l'API, répartition par modèle, et un curseur pour lire le total à une heure précise.

Les chiffres viennent des journaux que Claude Code garde sur ton ordinateur. Seuls les totaux par heure et par modèle partent vers ta page, jamais le contenu de tes conversations. L'envoi n'appelle pas le modèle, donc il ne consomme pas de tokens.

## Ce qu'il y a ici

- `page/index.html` : la page, à publier comme artifact claude.ai avec la capacité `db`. Garde l'artifact privé.
- `mod/` : le mod Claude Code qui met la page à jour après chaque réponse et toutes les 5 minutes. Il lui faut Python 3, avec la commande `python`.

## Installer

1. Dans `page/index.html`, change la date `START`, puis demande à Claude de publier la page avec la capacité `db`.
2. Copie `mod/config.exemple.json` vers `~/.claude/compteur-tokens/config.json`, puis mets-y l'identifiant de ta page et ta date de départ, en UTC.
3. Installe le mod :

```
claude plugin marketplace add ./mod
claude plugin install compteur-tokens@compteur-claude
```

## Limites

- Les discussions sur claude.ai, Claude Duet et les sessions cloud ne sont pas comptées par le mod.
- La valeur en dollars est celle du même usage payé à l'API. Ce n'est pas un montant facturé.
- Un nouveau modèle se compte en tokens, mais vaut 0 $ tant que son tarif n'est pas ajouté dans `mod/scripts/collecte.py`.

Tester le mod : `claude plugin test mod`
