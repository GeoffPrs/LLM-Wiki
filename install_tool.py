import os
import sys
import platform
import subprocess
from pathlib import Path

def install():
    project_dir = Path(__file__).parent.absolute()
    cli_script = project_dir / "cli.py"
    
    if not cli_script.exists():
        print(f"❌ Erreur: cli.py non trouvé dans {project_dir}")
        return

    system = platform.system()
    
    if system == "Windows":
        # Création d'un fichier .bat dans le dossier Windows pour accès global
        # Note: Nécessite parfois de lancer le script en Administrateur
        bat_content = f'@echo off\npython "{cli_script}" %*'
        try:
            # On essaie d'écrire dans un dossier souvent déjà dans le PATH
            # Sinon, crée-le localement et on te dira comment l'ajouter
            bat_path = project_dir / "wiki.bat"
            bat_path.write_text(bat_content)
            print(f"✅ Fichier 'wiki.bat' créé dans {project_dir}")
            print(f"\n👉 AJOUTE CE DOSSIER À TON PATH WINDOWS :")
            print(f"   {project_dir}")
        except Exception as e:
            print(f"❌ Erreur lors de la création du .bat : {e}")

    else:
        # Pour Mac et Linux (Zsh ou Bash)
        shell_rc = Path.home() / ".zshrc" if Path.home().joinpath(".zshrc").exists() else Path.home() / ".bashrc"
        alias_command = f'\nalias wiki="python3 {cli_script}"\n'
        
        try:
            with open(shell_rc, "a") as f:
                f.write(alias_command)
            print(f"✅ Alias ajouté à {shell_rc}")
            print(f"👉 Tape 'source {shell_rc}' ou redémarre ton terminal.")
        except Exception as e:
            print(f"❌ Erreur lors de l'ajout de l'alias : {e}")

if __name__ == "__main__":
    install()