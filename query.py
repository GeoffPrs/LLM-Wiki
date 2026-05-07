import re
import json
import yaml
from pathlib import Path
from chat import chat

# --- Configuration ---
VAULT_ROOT = Path("./Vault")
WIKI_DIR = VAULT_ROOT / "wiki"
INDEX_FILE = VAULT_ROOT / "wiki/index.md"

# --- Prompts Système ---

_SYSTEM_AGENT = """
Tu es l'intelligence centrale du Wiki. Tu fonctionnes de manière itérative. INTERDICTION FORMELLE D'UTILISER DES INFORMATIONS EXTERNES AU CONTEXT QUI T'EST FOURNI.
Voici l'INDEX COMPLET (Métadonnées et Concepts disponibles) : 
{index_struct}

Règles :
1. ANALYSE : Examine la question et l'historique.
2. DÉCISION : 
   - RECHERCHE ["Concept A"] : Si tu as besoin de lire des fiches. Si un concept n'est pas mantionné dans l'index, n'essaie pas de le lire.
   - QUESTION : Si tu dois demander une précision à l'utilisateur.
   - REPONSE : Si tu peux conclure. Pose une question à l'utilisateur au lieu de conclure que tu ne sais pas directement.
3. CONTEXTE : Les fiches te sont transmises avec un bloc 'METADATA' et un bloc 'CONTENU'. Utilise les deux.

Format de sortie :
PENSÉE: (Ton raisonnement)
ACTION: RECHERCHE ["Concept A", "Concept B", ...] ou REPONSE ou QUESTION
CONTENU: (La réponse ou la question destinée à l'utilisateur)
"""

# --- Fonctions de Parsing Propre ---

def parse_markdown_file(path):
    """Sépare proprement le YAML du corps du texte."""
    if not path.exists():
        return None
    
    raw_content = path.read_text(encoding="utf-8")
    parts = raw_content.split("---")
    
    data = {"metadata": {}, "content": ""}
    
    if len(parts) >= 3:
        try:
            # On récupère le YAML proprement
            data["metadata"] = yaml.safe_load(parts[1])
            data["content"] = parts[-1].strip()
        except Exception as e:
            data["content"] = raw_content # Fallback si le YAML est malformé
    else:
        data["content"] = raw_content
        
    return data

# --- Boucle Principale ---

def run():
    print("Agent Wiki")
    
    # 1. Chargement propre de l'index
    index_data = parse_markdown_file(INDEX_FILE)
    if not index_data:
        print("❌ Index introuvable.")
        return

    history = []
    loaded_notes = {} 
    used_concepts = []

    while True:
        user_input = input("\n👤 Vous : ").strip()
        if user_input.lower() in ['exit', 'q', 'quit']: break
        
        history.append(f"Utilisateur: {user_input}")
        
        max_iterations = 3
        current_iter = 0
        
        while current_iter < max_iterations:
            current_iter += 1
            
            # Construction du contexte structuré pour le LLM
            context_pieces = []
            for name, data in loaded_notes.items():
                piece = f"--- [[{name}]] ---\nMETADATA: {data['metadata']}\nCONTENU: {data['content']}"
                context_pieces.append(piece)
            
            current_context = "\n\n".join(context_pieces)
            
            # Injection de l'index structuré dans le prompt
            index_str = f"METADATA: {index_data['metadata']}\nCONTENU: {index_data['content']}"
            
            prompt_input = f"HISTORIQUE :\n{history}\n\nNOTES CHARGÉES :\n{current_context}"
            
            response = chat(_SYSTEM_AGENT.format(index_struct=index_str), prompt_input)
            res_text = response.get('contenu', response) if isinstance(response, dict) else response
            
            # Action : RECHERCHE
            search_match = re.search(r"ACTION:\s*RECHERCHE\s*(\[.*\])", res_text)
            if search_match:
                print('🧠 ACTION RECHERCHE')
                try:
                    requested = json.loads(search_match.group(1).replace("'", '"'))
                    added = False

                    for concept in requested:
                        if concept not in loaded_notes:
                            print(f"🧠 Analyse structurée de : [[{concept}]]")
                            note_data = parse_markdown_file(WIKI_DIR / f"{concept}.md")
                            if note_data:
                                loaded_notes[concept] = note_data
                                added = True
                                used_concepts.append(concept)
                    if added: continue
                except: pass

            # Action : REPONSE / QUESTION
            if "ACTION: QUESTION" in res_text:
                final_content = res_text.split("CONTENU:")[-1].strip()
                print(f"\n❓ AGENT QUESTION:\n{final_content}")
                history.append(f"Agent: {final_content}")
                break
            elif "ACTION: REPONSE" in res_text or "ACTION: QUESTION" in res_text:
                final_content = res_text.split("CONTENU:")[-1].strip()
                full_res = f"{final_content}\n\nUsed concepts : {used_concepts}"
                print(f"\n💡 AGENT REPONSE :\n{full_res}")
                history.append(f"Agent: {final_content}")
                loaded_notes.clear()
                used_concepts = []
                break
            else:
                # Fallback
                print(f"\n💡 AGENT :\n{res_text}")
                break

if __name__ == "__main__":
    run()