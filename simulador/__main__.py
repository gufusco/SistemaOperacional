import sys
from simulador.cli import main

# Evita caracteres quebrados (acentos) em consoles que não usam UTF-8.
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

sys.exit(main())
