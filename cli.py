import sys
from ingest import run as run_ingest
from compile import run as run_compile
from review import run as run_review
from query import run as run_query

def main():
    if len(sys.argv) < 2:
        print("Usage: wiki [command]")
        print("Commandes disponibles: ingest")
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "ingest":
        print("🚀 Lancement de l'ingestion des fichiers raw...")
        run_ingest()
    elif command == "compile":
        run_compile()
    elif command == "review":
        run_review()
    elif command == "query":
        run_query()
    else:
        print(f"❌ Commande inconnue : {command}")

if __name__ == "__main__":
    main()