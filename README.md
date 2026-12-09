# ROVD analiza

Aplikacija za analizu podataka ROVD iz InfluxDB baze. Svrha joj je olakšati pregled i praćenje podataka na jednom mjestu. Analiziraju se četiri vrste podataka: prekidi konzole, zaroni, PID parametri i automatsko upravljanje.

Aplikacija iz InfluxDB-a samo čita i nikad ne mijenja zapisane podatke.

## Struktura

| Datoteka / mapa | Namjena |
|---|---|
| `pozadina.py` | pozadinska analiza svih zapisa u dijelovima; rezultate sprema u `analiza.db` |
| `server.py` | Flask API za sučelje (status, pokretanje analize, rupe, zaroni, detaljni podaci) |
| `config.py` | učitavanje postavki iz `config.toml` |
| `config.toml` | sve postavke: InfluxDB, razdoblje, pragovi |
| `frontend/` | React sučelje (TailAdmin predložak) |

## Što treba instalirati

- Python 3.11+ (zbog `tomllib`) i Flask
- Node 22, za sučelje
- Docker s pokrenutim InfluxDB 2.x kontejnerom koji sadrži podatke ROVD

## Postavke (`config.toml`)

Prije prvog pokretanja prilagoditi:

- `container` i `bucket`: ime Docker kontejnera s InfluxDB-om i bucket s podacima
- `start` i `stop`: razdoblje koje se analizira
- po potrebi pragove (npr. dubina za početak zarona) i veličinu komada obrade

Upiti se šalju naredbom `docker exec <container> influx query`, pa token nije potreban u aplikaciji.

## Pokretanje

U jednom terminalu pokrenuti server:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install flask
python3 server.py
```

U drugom terminalu pokrenuti sučelje:

```bash
cd frontend
npm install
npm run dev
```

Zatim otvoriti `http://localhost:5173`.

## Prvo pokretanje

Na stranici **Pregled** kliknuti **Ažuriraj podatke**. Pozadinska analiza sama napravi `analiza.db` i obrađuje podatke u dijelovima. Dok traje, stranice prikazuju „Podaci nedostupni – izračun u tijeku”, a na stranici Pregled vidi se napredak.

## Trajanje i opterećenje baze

- Analiza dohvaća podatke u komadima (zadano 1 h, može 6 h ili 1 dan) s kratkom pauzom između upita, kako ne bi opterećivala InfluxDB.
- Na podacima od približno 100 dana prva obrada trajala je do 16 minuta, ovisno o veličini komada. Veći komad je brži, ali jače opterećuje bazu.
- Rezultati se spremaju u `analiza.db`. Kod sljedećeg pokretanja obrađuju se samo novi podaci, a pregled u sučelju ne šalje upite InfluxDB-u, osim za detaljne grafove.
- Za analizu drugog bucketa promijeniti naziv baze rezultata (`database` u `config.toml`) ili pokrenuti `python3 pozadina.py --reset`.
