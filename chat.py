import requests
import json

# Configuration du serveur
LM_STUDIO_URL = "http://172.21.32.1:1234/v1/chat/completions"
MODEL_ID = "qwen/qwen3.5-9b"  # Selon ton Readme

def chat(system_prompt, user_prompt):
    """
    Envoie une requête au serveur LM Studio et renvoie le contenu JSON de la réponse.
    """
    
    # Construction du payload selon la spec OpenAI utilisée par LM Studio
    payload = {
        "model": MODEL_ID,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0, 
        "stream": False    
    }

    try:
        # Envoi de la requête POST
        response = requests.post(LM_STUDIO_URL, json=payload, timeout=60)
        
        # Vérification des erreurs HTTP (404, 500, etc.)
        response.raise_for_status()
        
        # Extraction du texte de la réponse
        resultat = response.json()
        contenu_brut = resultat["choices"][0]["message"]["content"]
        
        # Tentative de conversion du contenu en JSON (si le modèle a bien suivi le format)
        try:
            return json.loads(contenu_brut)
        except json.JSONDecodeError:
            # Si le modèle renvoie du texte au lieu de JSON, on renvoie le texte brut
            return {"erreur": "Le modèle n'a pas renvoyé de JSON valide", "contenu": contenu_brut}

    except requests.exceptions.RequestException as e:
        return {"erreur": f"Impossible de contacter le serveur : {str(e)}"}
