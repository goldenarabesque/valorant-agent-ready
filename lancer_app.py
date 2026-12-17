"""Point d'entrée utilisé pour construire l'exécutable (PyInstaller)."""

from agent_ready.app import main

if __name__ == "__main__":
    raise SystemExit(main())
