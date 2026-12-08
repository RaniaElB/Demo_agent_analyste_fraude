# analyste-fraude-agent

Agent autonome d'analyse de fraude bancaire, construit avec le Mistral Agents SDK.

## Ce qu'il fait

1. Liste les documents de la bibliothèque Mistral « Bibliothèque Use Case 1 » et télécharge
   le fichier de transactions demandé (le plus récent par défaut).
2. Charge le skill du registre **analyste-fraude** et applique ses règles strictes :
   indicateurs calculés par code, aucun chiffre inventé, contrôles de cohérence,
   séparation faits / anomalies / hypothèses, rapport en 5 parties.
3. Envoie le rapport par e-mail via le connecteur Gmail.

## Configuration

Copier `.env.example` vers `.env` (exclu de git) et renseigner :

- `MISTRAL_API_KEY` : clé API avec accès Workflows (rôle Developer ou Workspace Contributor).
- `FRAUDE_RAPPORT_DESTINATAIRE` : adresse e-mail du destinataire du rapport.
- `FRAUDE_BIBLIOTHEQUE_ID` (optionnel) : autre bibliothèque de documents.
- `FRAUDE_SKILL_ID` (optionnel) : autre version/skill d'analyse.

Le connecteur **Gmail** doit être connecté sur le compte qui lance la session
(Studio › Connecteurs : https://console.mistral.ai/build/connectors).

## Lancer localement

```bash
uv run --env-file .env agents chat
```

## Déployer (Mistral-managed)

```bash
git push
uv run --env-file .env agents deploy
```

Le skill du registre doit être partagé au workspace avant le déploiement
(les agents déployés ne voient que les skills partagés au workspace).

Appeler l'agent déployé :

```python
import asyncio
from mistralai import agents


async def main():
    agent = agents.Agent.load_from(agent_name="analyste-fraude-agent")
    result = await agent.run("Analyse le dernier fichier et envoie le rapport par e-mail.")
    print(result.text)


asyncio.run(main())
```

## Planification (cron)

Les exécutions planifiées n'agissent pas en votre nom : le connecteur Gmail doit alors être
configuré avec un identifiant d'espace de travail (`run_as="deployment"`), ou l'envoi passe
par un token stocké dans un secret d'espace de travail. Créer un schedule une fois l'agent
déployé (l'agent est enregistré comme workflow sous son nom).