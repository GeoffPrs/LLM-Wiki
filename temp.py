import requests

def get_wikipedia_content(page_title, lang="fr"):
    url = f"https://{lang}.wikipedia.org/w/api.php"
    
    # CRITIQUE : Wikipedia demande un User-Agent pour identifier votre application
    headers = {
        'User-Agent': 'CIB-Insight-Bot/1.0 (votre@email.com)' 
    }
    
    params = {
        "action": "query",
        "format": "json",
        "titles": page_title,
        "prop": "extracts",
        "explaintext": True,
    }
    
    try:
        response = requests.get(url, params=params, headers=headers)
        # Vérifie si la requête HTTP a réussi (200 OK)
        response.raise_for_status() 
        
        data = response.json()
        
        # Extraction sécurisée
        pages = data.get("query", {}).get("pages", {})
        page_id = next(iter(pages))
        
        if page_id == "-1":
            print(f"⚠️ Page non trouvée pour : {page_title}")
            return None
            
        return pages[page_id].get("extract", "")

    except requests.exceptions.RequestException as e:
        print(f"❌ Erreur de connexion : {e}")
        return None
    except ValueError:
        print(f"❌ Erreur de décodage JSON. Réponse reçue : {response.text[:100]}")
        return None

# Test sur vos entreprises cibles
companies = ["Orange_(entreprise)", "Bouygues"]
for company in companies:
    print(f"Récupération de {company}...")
    content = get_wikipedia_content(company)
    if content:
        # On nettoie le nom du fichier pour éviter les problèmes de caractères
        filename = company.replace("(", "").replace(")", "").replace("/", "_")
        with open(f"./Vault/raw/{filename}.txt", "w", encoding="utf-8") as f:
            f.write(content)
        print(f"✅ Sauvegardé : {filename}.txt")