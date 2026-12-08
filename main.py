"""Agent autonome d'analyse de fraude bancaire.

Lit le fichier de transactions depuis une bibliothèque Mistral, applique le
skill « analyste-fraude » du registre (calculs par code, faits / anomalies /
hypothèses), produit le rapport et l'envoie par e-mail via le connecteur Gmail.
"""

import asyncio
import base64
import os
import uuid

import httpx
from mistralai import agents

BIBLIOTHEQUE_ID = os.environ.get(
    "FRAUDE_BIBLIOTHEQUE_ID", "01a252c2-090e-7361-b352-2d55d4098290"
)
SKILL_ID = uuid.UUID(os.environ.get("FRAUDE_SKILL_ID", "01a252bf-3b60-7013-a397-5e56ad2f049e"))
SKILL_VERSION = 1
DESTINATAIRE_PAR_DEFAUT = os.environ.get(
    "FRAUDE_RAPPORT_DESTINATAIRE", "raniaelbouraqui@gmail.com"
)

INSTRUCTIONS = """Tu es un agent bancaire d'analyse de fraude, autonome de bout en bout.

Quand on te demande une analyse de fraude, déroule toute la mission sans demander d'accord :

Règle impérative : appelle toujours les outils (`lister_documents`, `telecharger_document`, etc.)
avec des **arguments nommés sous forme d'objet JSON** (jamais d'argument positionnel ni de chaîne
nue). Exemple correct : `{{"bibliotheque_id": "01a2...", "document_id": "4b2e..."}}`.

1. **Récupérer le fichier** : liste les documents de la bibliothèque par défaut avec
   `lister_documents`, puis télécharge celui demandé (le plus récent si rien n'est précisé)
   avec `telecharger_document`.
2. **Le poser dans le sandbox** : décode le contenu base64 en fichier binaire avec
   `run_typescript` (par ex. `Buffer.from(b64, 'base64')` écrit via `fs.writeFileSync`)
   sous le nom original du document.
3. **Analyser** : charge le skill « analyste-fraude » avec `skill.read` et applique ses
   règles à la lettre : indicateurs calculés par code uniquement, aucun chiffre inventé,
   contrôles de cohérence (doublons, valeurs inattendues, montants non numériques),
   graphiques, rapport en 5 parties, séparation stricte faits / anomalies / hypothèses.
4. **Envoyer le rapport par e-mail** avec le connecteur Gmail :
   - destinataire : l'adresse fournie dans la demande, sinon {DESTINATAIRE_PAR_DEFAUT} ;
   - objet : « Rapport d'analyse de fraude — <nom du fichier> — <date du jour> » ;
   - corps : le rapport complet (synthèse exécutive, indicateurs clés exacts, tendances,
     points de vigilance avec `Transaction_ID`, recommandations), suivi des sections
     « Anomalies potentielles » et « Hypothèses ».

Si une étape échoue (fichier illisible, colonnes absentes, envoi impossible), décris
l'échec précisément dans ta réponse finale au lieu d'inventer des données.
""".format(DESTINATAIRE_PAR_DEFAUT=DESTINATAIRE_PAR_DEFAUT)


def _client():
    try:
        from mistralai.workflows.client import get_mistral_client, retrieve_context
        from mistralai.workflows.core.auth import RunAs

        if retrieve_context() is not None:
            return get_mistral_client(run_as=RunAs.AUTO)
    except Exception:
        pass
    from mistralai.client import Mistral

    api_key = os.environ.get("MISTRAL_API_KEY")
    if not api_key:
        raise agents.ToolError(
            "Aucune clé API Mistral disponible (MISTRAL_API_KEY absent de l'environnement)."
        )
    return Mistral(api_key=api_key)


@agents.tool
def lister_documents(bibliotheque_id: str = BIBLIOTHEQUE_ID) -> list[dict[str, str]]:
    """Liste les documents d'une bibliothèque Mistral, du plus récent au plus ancien.

    Renvoie pour chaque document : id, nom, extension, taille et date de création.
    """
    reponse = _client().beta.libraries.documents.list(
        library_id=bibliotheque_id,
        sort_by="created_at",
        sort_order="desc",
        page_size=20,
    )
    return [
        {
            "bibliotheque_id": bibliotheque_id,
            "id": document.id,
            "nom": document.name,
            "extension": document.extension or "",
            "taille_octets": str(document.size or 0),
            "cree_le": str(document.created_at),
        }
        for document in reponse.data
    ]


@agents.tool
def telecharger_document(
    document_id: str, bibliotheque_id: str = BIBLIOTHEQUE_ID
) -> dict[str, str]:
    """Télécharge un document d'une bibliothèque Mistral.

    bibliotheque_id est optionnel : en cas de doute, ne pas le renseigner
    (la bibliothèque par défaut est utilisée automatiquement).
    Renvoie le contenu brut du fichier encodé en base64 et sa taille en octets.
    Le modèle doit décoder ce base64 en fichier binaire dans le sandbox avant analyse.
    """
    client = _client()
    url = client.beta.libraries.documents.get_signed_url(
        library_id=bibliotheque_id or BIBLIOTHEQUE_ID, document_id=document_id
    )
    reponse = httpx.get(url)
    reponse.raise_for_status()
    return {
        "base64": base64.b64encode(reponse.content).decode("ascii"),
        "taille_octets": str(len(reponse.content)),
    }


agent = agents.Agent(
    model="mistral-large-4",
    name="analyste-fraude-agent",
    instructions=INSTRUCTIONS,
    environment=agents.MistralSandbox(),
    skills=[agents.RegistrySkill(id=SKILL_ID, version=SKILL_VERSION)],
    connectors=[agents.connector("gmail")],
    tools=[lister_documents, telecharger_document],
)


async def main() -> None:
    result = await agent.run(
        "Analyse le dernier fichier de transactions de la bibliothèque et envoie "
        "le rapport de fraude par e-mail."
    )
    print(result.text)


if __name__ == "__main__":
    asyncio.run(main())
