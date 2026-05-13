import os
from datetime import datetime
from pathlib import Path
from chat import chat 
import re
import textwrap

# Configuration des dossiers
RAW_DIR = Path("./Vault/raw")
SOURCES_DIR = Path("./Vault/wiki/sources")

# MODIFICATION DU PROMPT : On ajoute l'instruction pour les [[wikilinks]]
SYSTEM_PROMPT = """
Tu es un analyste expert. Analyse le texte fourni et réponds EXCLUSIVEMENT au format JSON, sans les json tags.
Instructions de formatage :
- "summary": Un résumé factuel. Tu DOIS impérativement entourer chaque concept clé, lieu, organisation ou personne par des doubles crochets (ex: [[Harry Potter]], [[Poudlard]]).

RÈGLE CRITIQUE : N'utilise que les informations du texte. Pas de connaissances externes.
"""

def extract_wikilinks(text):
    """Extrait tous les concepts entre [[ ]] dans le texte."""
    # Capture le contenu entre [[ ]] en ignorant les alias après le |
    return set(re.findall(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", text))

def ingest_file(file_path: Path):
    # 1. Lecture du fichier brut
    content = file_path.read_text(encoding="utf-8")
    
    # 2. Interrogation du LLM
    print(f"Analyse de {file_path.name}...")
    data = chat(SYSTEM_PROMPT, content)
    
    # Gestion de la réponse (robuste au cas où le JSON échoue)
    if isinstance(data, dict) and 'erreur' in data:
        summary = data.get('contenu', "Résumé indisponible.")
        concepts = []
        quality = "medium"
    else:
        summary = data.get("summary", "Résumé indisponible.")
        concepts = data.get("concepts", [])
        quality = data.get("quality", "medium")

    today = datetime.now().strftime("%Y-%m-%d")
    title = file_path.stem
    rel_path = f"raw/{file_path.name}"
    
    # Création de la liste de concepts pour la section dédiée
    concepts_list = extract_wikilinks(summary)
    concepts_list.update([])
    concepts_list = "\n".join([f"- [[{i}]]" for i in sorted(list(concepts_list))])

    # 3. Construction du contenu Markdown (Aligné à gauche pour le YAML)
    md_content = f"""---
aliases: []
created: '{today}'
source_file: {rel_path}
source_url: Source à préciser
status: published
tags:
- source
title: {title}
---

# {title}

## Summary
{summary}

## Concepts
{concepts_list}

## Source Info
- **Raw file:** {rel_path}
- **Ingested:** {today}"""

    # 4. Écriture
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    output_path = SOURCES_DIR / f"{title}.md"
    output_path.write_text(md_content.strip(), encoding="utf-8")
    print(f"✅ Fichier créé : {output_path}")

# --- Les fonctions update_index, append_log et run restent identiques ---
# (Pense juste à appliquer le même style d'alignement à gauche pour le YAML dans append_log)


def update_index(path):
    index_path = Path(path) 
    sources_dir = SOURCES_DIR 
    
    all_concepts = set()
    
    # 1. Scanner tous les fichiers pour collecter uniquement les concepts
    if sources_dir.exists():
        for f in sorted(sources_dir.glob("*.md")):
            if f.name == "index.md":
                continue
                
            content = f.read_text(encoding="utf-8")
            
            # Extraction des concepts (section ## Concepts)
            if "## Concepts" in content:
                parts = content.split("## Concepts")
                if len(parts) > 1:
                    # On isole la section jusqu'au prochain titre ##
                    concepts_part = parts[1].split("##")[0]
                    for line in concepts_part.strip().splitlines():
                        if "[[" in line:
                            concept = line.split("[[")[1].split("]]")[0]
                            all_concepts.add(concept)

    # 2. Préparation des données
    today = datetime.now().strftime("%Y-%m-%d")
    concepts_sorted = sorted(list(all_concepts))
    concepts_formatted = "\n".join([f"- [[{c}]]" for c in concepts_sorted])

    # 3. Écriture du fichier (Template sans la section Sources)
    index_content = f"""---
tags:
- meta
- index
title: Wiki Index
updated: '{today}'
---

# Wiki Index

## Concepts
{concepts_formatted}
"""

    # Création du dossier et écriture
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(index_content, encoding="utf-8")
    
    print(f"📝 Index mis à jour : {index_path} ({len(concepts_sorted)} concepts)")


def append_log(action: str, message: str):
    """Ajoute une entrée au journal des opérations log.md."""
    log_path = Path("./Vault/wiki/log.md")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    # Si le fichier n'existe pas, on crée l'en-tête
    if not log_path.exists():
        header = textwrap.dedent("""---
        tags:
        - meta
        title: Operation Log
        ---

        # Operation Log
        """).strip() + "\n"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(header, encoding="utf-8")

    # On prépare la nouvelle ligne
    log_entry = f"\n## [{now}] {action} | {message}\n"

    # On ajoute à la fin du fichier
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(log_entry)
    
    print(f"📝 Log mis à jour : {action}")


def run():
    if not RAW_DIR.exists():
        print(f"❌ Dossier {RAW_DIR} introuvable.")
        return

    # On liste les fichiers à traiter
    files = [f for f in RAW_DIR.iterdir() if f.is_file() and f.suffix in [".md", ".txt"]]
    
    if not files:
        print("ℹ️ Aucun nouveau fichier à traiter.")
        return

    count = 0
    for f in files:
        # On vérifie si la source existe déjà pour ne pas la recréer
        if (SOURCES_DIR / f"{f.stem}.md").exists():
            print(f"⏩ Skip : {f.name}")
            continue
            
        try:
            ingest_file(f)
            count += 1
        except Exception as e:
            print(f"❌ Erreur sur {f.name} : {e}")
    
    # Actions de fin si au moins un fichier a été traité
    if count > 0:
        update_index("./Vault/wiki/index_temp.md")
        append_log("ingest", f"{count} notes ingested")
    else:
        print("✅ Tout est déjà à jour.")

if __name__ == "__main__":
    run()