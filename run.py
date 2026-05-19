from app import create_app

app = create_app()

if __name__ == "__main__":
    print("╔══════════════════════════════════════════════════════╗")
    print("║   Sistema de Presciencia — DUNE                     ║")
    print("║   'El que controla la especia, controla el universo'║")
    print("╚══════════════════════════════════════════════════════╝")
    print("→ PostgreSQL : VM-2 192.168.100.20:5432")
    print("→ MongoDB    : VM-3 192.168.100.30:27017")
    print("→ API Flask  : http://0.0.0.0:5000/api")
    app.run(debug=True, host="0.0.0.0", port=5000)
