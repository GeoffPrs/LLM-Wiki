import os
import difflib
from pathlib import Path
from datetime import datetime

# Configuration
VAULT_ROOT = Path("./Vault")
DRAFTS_DIR = VAULT_ROOT / "wiki/drafts"
WIKI_DIR = VAULT_ROOT / "wiki"
LOG_FILE = VAULT_ROOT / "operation_log.md"

def append_log(action, message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"- [{timestamp}] **{action.upper()}**: {message}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_entry)

def get_diff(draft_path):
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
    target_path = WIKI_DIR / draft_path.name
    content = draft_path.read_text(encoding="utf-8")
    
    content = content.replace("status: draft", "status: published")
    content = content.replace("- draft", "- validated")
    
    target_path.write_text(content, encoding="utf-8")
    draft_path.unlink()
    
    print(f"\n✅ Approuvé : {draft_path.name} est maintenant officiel.")
    append_log("review", f"Approved and published: {draft_path.stem}")

def reject_draft(draft_path):
    draft_path.unlink()
    print(f"\n❌ Rejeté : {draft_path.name} a été supprimé.")
    append_log("review", f"Rejected draft: {draft_path.stem}")

def display_draft(draft_path):
    content = draft_path.read_text(encoding="utf-8")
    separator = "─" * 60
    print(f"\n{separator}")
    print(f"📄 EXAMEN DU DRAFT : {draft_path.name}")
    print(separator)
    print(content)
    print(f"{separator}")

def run():
    while True:
        if not DRAFTS_DIR.exists():
            print("📁 Le dossier des drafts n'existe pas encore.")
            return

        drafts = sorted(list(DRAFTS_DIR.glob("*.md")))
        
        if not drafts:
            print("\n📭 Aucun draft en attente de revue.")
            return

        # Affichage de la liste initiale
        print(f"\n📋 LISTE DES DRAFTS EN ATTENTE ({len(drafts)}) :")
        for i, draft in enumerate(drafts, 1):
            # On vérifie si une version publiée existe déjà pour mettre un indicateur
            exists = " [Update]" if (WIKI_DIR / draft.name).exists() else ""
            print(f"  {i}. {draft.stem}{exists}")

        choice = input("\nChoisissez un numéro à réviser (ou 'q' pour quitter) : ").lower()
        
        if choice == 'q':
            print("Fin de la session de revue.")
            break
        
        try:
            idx = int(choice) - 1
            if idx < 0 or idx >= len(drafts):
                print("❌ Numéro invalide.")
                continue
            
            selected_draft = drafts[idx]
            
            # Affichage du contenu
            display_draft(selected_draft)
            
            # Affichage du Diff
            diff_text = get_diff(selected_draft)
            if diff_text:
                print("⚖️ DIFFÉRENCES DÉTECTÉES :")
                print(diff_text)
                print("─" * 60)

            # Actions pour le draft sélectionné
            action = input(f"\nAction pour '{selected_draft.stem}' -> [A]pprouver, [R]ejeter, [S]uivant (retour liste) : ").lower()
            
            if action == 'a':
                approve_draft(selected_draft)
            elif action == 'r':
                reject_draft(selected_draft)
            else:
                print("Retour à la liste...")

        except ValueError:
            print("❌ Veuillez entrer un nombre valide.")

if __name__ == "__main__":
    run()