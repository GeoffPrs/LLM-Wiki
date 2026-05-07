import os
import difflib
import re
from pathlib import Path
from datetime import datetime
from ingest import update_index

# --- Configuration ---
VAULT_ROOT = Path("./Vault")
DRAFTS_DIR = VAULT_ROOT / "wiki/drafts"
WIKI_DIR = VAULT_ROOT / "wiki"
REJECTIONS_DIR = VAULT_ROOT / "wiki/rejections"
LOG_FILE = VAULT_ROOT / "wiki/log.md"
INDEX_FILE = VAULT_ROOT / "wiki/index.md"

def append_log(action, message):
    """Enregistre les actions dans le log central."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"- [{timestamp}] **{action.upper()}**: {message}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_entry)

def get_diff(draft_path):
    """Génère un diff entre le draft et la version publiée."""
    wiki_version = WIKI_DIR / draft_path.name
    if not wiki_version.exists():
        return ""
    
    old_content = wiki_version.read_text(encoding='utf-8').splitlines()
    new_content = draft_path.read_text(encoding='utf-8').splitlines()

    diff = difflib.unified_diff(
        old_content, new_content, 
        fromfile='Published', tofile='Draft', 
        lineterm=''
    )
    return "\n".join(list(diff))

def approve_draft(draft_path):
    """Publie le draft et nettoie les fichiers temporaires."""
    target_path = WIKI_DIR / draft_path.name
    content = draft_path.read_text(encoding="utf-8")
    
    # Mise à jour des métadonnées
    content = content.replace("status: draft", "status: published")
    content = content.replace("- draft", "- validated")
    
    WIKI_DIR.mkdir(parents=True, exist_ok=True)
    target_path.write_text(content, encoding="utf-8")
    
    # Nettoyage
    draft_path.unlink()
    
    print(f"\n✅ Approuvé : {draft_path.name} est maintenant officiel.")
    append_log("review", f"Approved and published: {draft_path.stem}")

def reject_draft(draft_path):
    """Rejette le draft, stocke la raison pour le LLM et l'ajoute au log."""
    print(f"\n❌ Rejet du draft : {draft_path.stem}")
    reason = input("Raison du rejet (pour le LLM) : ").strip()
    
    if not reason:
        print("⚠️ Rejet annulé : une raison est requise.")
        return False

    # 1. Enregistrement pour la mémoire du LLM (rejections/)
    REJECTIONS_DIR.mkdir(parents=True, exist_ok=True)
    rejection_path = REJECTIONS_DIR / f"{draft_path.stem}.md"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    with open(rejection_path, "a", encoding="utf-8") as f:
        f.write(f"\n### Rejet du {timestamp}\n- {reason}\n")
    
    # 2. Ajout au log global avec la raison (MODIFICATION ICI)
    append_log("reject", f"{draft_path.stem} | Raison: {reason}")
    
    # 3. Suppression du draft
    draft_path.unlink()
    
    print(f"✅ Rejet consigné. Le feedback sera réinjecté au prochain 'compile'.")
    return True

from datetime import datetime
from pathlib import Path

def update_index():
    index_path = Path(INDEX_FILE)
    wiki_dir = WIKI_DIR 
    
    # Liste noire des fichiers à ignorer
    exclude = {"index.md", "index_temp.md", "log.md"}
    
    # 1. Lister les fichiers .md et extraire leur nom (stem)
    all_concepts = []
    if wiki_dir.exists():
        for f in sorted(wiki_dir.glob("*.md")):
            if f.name not in exclude:
                all_concepts.append(f.stem)

    # 2. Préparation des données
    today = datetime.now().strftime("%Y-%m-%d")
    # On s'assure que c'est trié par ordre alphabétique
    concepts_formatted = "\n".join([f"- [[{c}]]" for c in sorted(all_concepts)])

    # 3. Écriture du fichier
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

    index_path.write_text(index_content, encoding="utf-8")
    
    print(f"📝 Index mis à jour : {index_path} ({len(all_concepts)} concepts)")


def display_draft(draft_path):
    """Affiche le contenu du draft pour examen."""
    content = draft_path.read_text(encoding="utf-8")
    separator = "─" * 60
    print(f"\n{separator}")
    print(f"📄 EXAMEN DU DRAFT : {draft_path.name}")
    print(separator)
    print(content)
    print(f"{separator}")

def run():
    """Boucle principale de revue."""
    while True:
        if not DRAFTS_DIR.exists():
            print("📁 Le dossier des drafts n'existe pas.")
            return

        drafts = sorted(list(DRAFTS_DIR.glob("*.md")))
        
        if not drafts:
            print("\n📭 Aucun draft en attente.")
            return

        print(f"\n📋 LISTE DES DRAFTS ({len(drafts)}) :")
        for i, draft in enumerate(drafts, 1):
            exists = " [Update]" if (WIKI_DIR / draft.name).exists() else " [New]"
            print(f"  {i}. {draft.stem}{exists}")

        choice = input("\nNuméro à réviser (ou 'q') : ").lower()
        if choice == 'q': break
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(drafts):
                selected_draft = drafts[idx]
                display_draft(selected_draft)
                
                diff_text = get_diff(selected_draft)
                if diff_text:
                    print("⚖️ DIFFÉRENCES DÉTECTÉES :")
                    print(diff_text)
                    print("─" * 60)

                action = input(f"\nAction pour '{selected_draft.stem}' -> [A]pprouver, [R]ejeter, [S]uivant : ").lower()
                if action == 'a':
                    approve_draft(selected_draft)
                    update_index()
                elif action == 'r':
                    reject_draft(selected_draft)
            else:
                print("❌ Numéro invalide.")
        except ValueError:
            print("❌ Entrée invalide.")

if __name__ == "__main__":
    run()