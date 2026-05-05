import hashlib
import textwrap
from pathlib import Path
from datetime import datetime
from chat import chat
from ingest import append_log

# Configuration
VAULT_ROOT = Path("./Vault")
SOURCES_DIR = VAULT_ROOT / "wiki/sources"
DRAFTS_DIR = VAULT_ROOT / "wiki/drafts"
WIKI_DIR = VAULT_ROOT / "wiki"

_WRITE_SYSTEM = """
Tu es un éditeur de wiki strict. Ton but est de fusionner les nouvelles informations dans l'article existant.
- Garde le ton encyclopédique.
- Utilise des [[wikilinks]].
- Si un paragraphe existe déjà, enrichis-le ou modifie-le si les nouvelles sources sont plus précises.
- Ne répète pas les informations.
- Ne sers-toi QUE du matériel source fourni.
"""

def get_mentions(concept_name: str):
    """Parcours les fichiers sources pour trouver les mentions du concept."""
    sources_paths = []
    context_parts = []
    
    if not SOURCES_DIR.exists():
        return sources_paths, ""

    for f in SOURCES_DIR.glob("*.md"):
        content = f.read_text(encoding="utf-8")
        # On cherche si le concept est lié dans la source
        if f"[[{concept_name}]]" in content:
            # Chemin relatif pour le YAML (ex: raw/News_1.md)
            # On essaie de récupérer le chemin d'origine stocké dans le frontmatter
            rel_path = f"raw/{f.name}"
            for line in content.splitlines():
                if line.startswith("source_file:"):
                    rel_path = line.split(":", 1)[1].strip()
                    break
            
            sources_paths.append(rel_path)
            
            # Extraction du résumé pour le contexte du LLM
            if "## Summary" in content:
                summary = content.split("## Summary")[1].split("##")[0].strip()
            else:
                summary = content # Fallback
                
            context_parts.append(f"--- SOURCE: {f.stem} ---\n{summary}")

    return sources_paths, "\n\n".join(context_parts)

def get_existing_content(concept_name):
    """Récupère le contenu actuel si le fichier existe (soit en draft, soit en wiki)."""
    draft_path = DRAFTS_DIR / f"{concept_name}.md"
    wiki_path = WIKI_DIR / f"{concept_name}.md"
    
    # On privilégie le draft s'il existe (travail en cours)
    if draft_path.exists():
        return draft_path.read_text(encoding="utf-8")
    if wiki_path.exists():
        return wiki_path.read_text(encoding="utf-8")
    return ""

def compile_concept(concept_name: str, force: bool = False):
    print(f"🧠 Compilation de : {concept_name}...")
    
    # 1. Protection contre l'écrasement (Manual Edit Protection)
    wiki_path = WIKI_DIR / f"{concept_name}.md"
    if wiki_path.exists() and not force:
        print(f"⏩ Skip : {concept_name} est déjà validé. Utilise --force pour mettre à jour.")
        return

    # 2. Collecte des sources et de l'existant
    sources_paths, context_text = get_mentions(concept_name)
    existing_article = get_existing_content(concept_name)
    
    if not sources_paths:
        print(f"⚠️ Aucune source trouvée pour [[{concept_name}]].")
        return

    # 3. Préparation du prompt de fusion
    prompt = f"CONCEPT : {concept_name}\n\n"
    if existing_article:
        # On essaie de ne donner que le corps du texte (après le YAML) au LLM
        body = existing_article.split("---")[-1].strip()
        prompt += f"ARTICLE ACTUEL (corps du texte) :\n{body}\n\n"
    
    prompt += f"NOUVELLES SOURCES (Extraits) :\n{context_text}\n\n"
    prompt += "Instructions : Rédige une synthèse fluide. Si l'article actuel existe, fusionne les nouvelles informations."

    # 4. Appel LLM
    response = chat(_WRITE_SYSTEM, prompt)
    
    if isinstance(response, dict):
        if 'erreur' in response and 'contenu' in response:
            synthesis = response['contenu']
        else:
            # Cas où il renvoie un JSON valide mais qu'on veut juste le texte
            # On prend la première valeur trouvée ou on convertit tout en string
            synthesis = str(response.get('summary', response))
    else:
        synthesis = response

    # 5. Calcul de confiance et métadonnées
    today = datetime.now().strftime("%Y-%m-%d")
    confidence = min(1.0, len(sources_paths) * 0.25)
    
    sources_yaml = "\n".join([f"- {s}" for s in sources_paths])
    sources_links = "\n".join([f"- [[{Path(s).stem}]]" for s in sources_paths])
    
    # See Also dynamique
    see_also = sorted(list(set([Path(s).stem for s in sources_paths] + ["Wiki Index", "Operation Log"])))
    see_also_links = "\n".join([f"- [[{i}]]" for i in see_also])

    md_content = f"""---
aliases:
- {concept_name}
confidence: {confidence}
created: '{today}'
sources:
{sources_yaml}
status: draft
tags:
- concept
- draft
title: {concept_name}
updated: '{today}'
---

{synthesis}

## Sources
{sources_links}

## See Also
{see_also_links}
"""

    # 6. Écriture
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DRAFTS_DIR / f"{concept_name}.md"
    out_path.write_text(md_content, encoding="utf-8")
    
    print(f"✅ Draft mis à jour : {out_path.name}")
    append_log("compile", f"draft updated for {concept_name} ({len(sources_paths)} sources)")


def run():
    import sys
    # sys.argv sera : ['wiki', 'compile', 'Draco', 'Malfoy', '--force']
    args = sys.argv[2:] 
    
    force = "--force" in args
    concept_parts = [a for a in args if not a.startswith("--")]
    
    if not concept_parts:
        print("❌ Erreur : Tu dois spécifier un concept. Exemple : wiki compile Draco Malfoy")
        return

    concept = " ".join(concept_parts)
    compile_concept(concept, force=force)

if __name__ == "__main__":
    run()