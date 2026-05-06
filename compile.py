import hashlib
import textwrap
import re
from pathlib import Path
from datetime import datetime
from chat import chat
from ingest import append_log

# --- Configuration ---
VAULT_ROOT = Path("./Vault")
SOURCES_DIR = VAULT_ROOT / "wiki/sources"
DRAFTS_DIR = VAULT_ROOT / "wiki/drafts"
WIKI_DIR = VAULT_ROOT / "wiki"
REJECTIONS_DIR = VAULT_ROOT / "wiki/rejections" 

_WRITE_SYSTEM = """
Tu es un éditeur de wiki strict. Ton but est de fusionner les nouvelles informations dans l'article existant.
- Garde le ton encyclopédique et neutre.
- Utilise des [[wikilinks]] pour tous les concepts importants.
- Si un paragraphe existe déjà, enrichis-le avec les nouveaux détails.
- Ne répète pas les informations déjà présentes dans l'article actuel.
- Ne sers-toi QUE du matériel source fourni dans la section 'NOUVELLES INFORMATIONS'.
"""

def get_rejection_feedback(concept_name):
    """Récupère les raisons des rejets passés pour ce concept."""
    rejection_path = REJECTIONS_DIR / f"{concept_name}.md"
    if rejection_path.exists():
        return rejection_path.read_text(encoding="utf-8")
    return ""

def extract_wikilinks(text):
    """Extrait tous les concepts entre [[ ]] dans le texte."""
    # Capture le contenu entre [[ ]] en ignorant les alias après le |
    return set(re.findall(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", text))

def get_already_processed_sources(existing_content):
    """Extrait la liste des fichiers sources déjà enregistrés dans le YAML de la note."""
    if not existing_content:
        return set()
    
    processed = set()
    if "sources:" in existing_content:
        parts = existing_content.split("---")
        if len(parts) >= 2:
            yaml_part = parts[1]
            for line in yaml_part.splitlines():
                line = line.strip()
                if line.startswith("- ") and ("raw/" in line or ".md" in line):
                    path = line.replace("- ", "").strip()
                    processed.add(path)
    return processed

def get_existing_content(concept_name):
    """Récupère le contenu actuel (Draft prioritaire, puis Wiki)."""
    draft_path = DRAFTS_DIR / f"{concept_name}.md"
    wiki_path = WIKI_DIR / f"{concept_name}.md"
    
    if draft_path.exists():
        return draft_path.read_text(encoding="utf-8")
    if wiki_path.exists():
        return wiki_path.read_text(encoding="utf-8")
    return ""

def compile_concept(concept_name: str, force: bool = False):
    print(f"🧠 Analyse incrémentale : {concept_name}...")
    
    # 1. État des lieux
    existing_article = get_existing_content(concept_name)
    processed_sources = get_already_processed_sources(existing_article)
    rejection_feedback = get_rejection_feedback(concept_name) 
    
    new_sources_paths = []
    new_context_items = []
    all_known_paths = list(processed_sources)

    # 2. Recherche des mentions et filtrage des nouveautés
    if not SOURCES_DIR.exists():
        print("❌ Dossier sources introuvable.")
        return

    for f in SOURCES_DIR.glob("*.md"):
        content = f.read_text(encoding="utf-8")
        if f"[[{concept_name}]]" in content:
            rel_path = f"raw/{f.name}"
            for line in content.splitlines():
                if line.startswith("source_file:"):
                    rel_path = line.split(":", 1)[1].strip()
                    break
            
            if rel_path not in processed_sources:
                new_sources_paths.append(rel_path)
                all_known_paths.append(rel_path)
                
                if "## Summary" in content:
                    summary = content.split("## Summary")[1].split("##")[0].strip()
                else:
                    summary = content
                new_context_items.append(f"--- SOURCE: {f.stem} ---\n{summary}")

    # 3. Validation
    if not new_sources_paths:
        print(f"✅ [[{concept_name}]] est déjà à jour avec toutes les sources disponibles.")
        return

    print(f"🆕 {len(new_sources_paths)} nouvelle(s) source(s) à intégrer.")

    # 4. Construction du Prompt
    prompt = f"CONCEPT : {concept_name}\n\n"

    if rejection_feedback:
        # On injecte le feedback en haut pour que le modèle le voie en priorité
        prompt += f"⚠️ ATTENTION - FEEDBACK DES RÉVISIONS PRÉCÉDENTES :\n{rejection_feedback}\n"
        prompt += "Tu DOIS impérativement corriger ces points dans la nouvelle version.\n\n"

    if existing_article:
        body = existing_article.split("---")[-1].strip()
        prompt += f"ARTICLE ACTUEL :\n{body}\n\n"
    
    prompt += "NOUVELLES INFORMATIONS À AJOUTER :\n"
    prompt += "\n\n".join(new_context_items)
    prompt += "\n\nInstruction : Fusionne les informations. Si un feedback de rejet est présent, priorise sa résolution."

    # 5. Appel au LLM
    response = chat(_WRITE_SYSTEM, prompt)
    
    if isinstance(response, dict):
        synthesis = response.get('contenu', str(response))
    else:
        synthesis = response

    # 6. Génération du nouveau fichier (YAML mis à jour)
    today = datetime.now().strftime("%Y-%m-%d")
    confidence = min(1.0, len(all_known_paths) * 0.25)
    
    # Préparation des sources
    sources_yaml = "\n".join([f"- {s}" for s in sorted(all_known_paths)])
    sources_links = "\n".join([f"- [[{Path(s).stem}]]" for s in sorted(all_known_paths)])
    source_names = set(Path(s).stem for s in all_known_paths)

    # Logique "See Also" : Uniquement les concepts mentionnés dans le texte
    mentioned_concepts = extract_wikilinks(synthesis)
    
    # Filtrage : On enlève les concepts qui sont déjà des sources
    see_also_list = mentioned_concepts - source_names
    
    # Ajout des liens de navigation obligatoires
    see_also_list.update([])
    # On retire le concept lui-même s'il est cité dans le texte
    see_also_list.discard(concept_name)
    
    see_also_links = "\n".join([f"- [[{i}]]" for i in sorted(list(see_also_list))])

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

    # 7. Écriture finale
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DRAFTS_DIR / f"{concept_name}.md"
    out_path.write_text(md_content, encoding="utf-8")
    
    print(f"✨ Draft mis à jour : {out_path.name} (Total sources : {len(all_known_paths)})")
    append_log("compile", f"incremental update for {concept_name} (+{len(new_sources_paths)} sources)")

def run():
    import sys
    args = sys.argv[2:] 
    force = "--force" in args
    concept_parts = [a for a in args if not a.startswith("--")]
    
    if not concept_parts:
        print("❌ Usage : wiki compile [Nom du Concept]")
        return

    concept = " ".join(concept_parts)
    compile_concept(concept, force=force)

if __name__ == "__main__":
    run()