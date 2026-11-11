# ROVD – sažetak: podaci, Management i PID parametri

## Gdje su podaci

| | **InfluxDB** (`ROVD_2026_LOCAL`) | **`Data.db`** (SQLite) |
|---|---|---|
| Što sadrži | Vremenske zapise: mjerenja i dnevnik promjena | Konfiguraciju sustava: uređaje, signale, adrese, alarme, PID |
| Vrijeme | Povijest, svaki zapis ima vrijeme | Samo trenutno stanje |
| Tko puni | ROV softver, preko modula External Logger (`InfluxDbLoggerExtern`) | ROV softver, kad operater spremi postavke |
| Čime gledaš | Data Explorer ili `influx query` | DB Browser for SQLite (samo gledanje) |

## Struktura podataka u Influxu

| Pojam | Značenje | Primjer |
|---|---|---|
| **measurement** | Skupina zapisa | `TMS Depth`, `Management` |
| **tag** | Oznaka po kojoj filtriraš | `RefMesurement = Pilot`, `Type = Device` |
| **field** | Sama spremljena vrijednost | `UserField1`, `UserField2`, `UserField3` |
| **_time** | Kad je zapis nastao | 2026-07-07 19:11 |

## Measurement `Management`

To je dnevnik promjena konfiguracije svih uređaja i signala, a ne mjerenje. Puni ga ROV softver, a ne sam InfluxDB.

- **`Type`** kaže što je promijenjeno: `Measure` (signal) ili `Device` (uređaj).
- **`RefMesurement`** kaže koji signal ili uređaj, npr. `Pilot` ili `Zoom In`.
- **Polja** (`UserField1/2/3`) imaju različito značenje za signal i za uređaj:

| Polje | Signal (`Measure`) | Uređaj (`Device`) |
|---|---|---|
| `UserField1` | Modbus adresa (`<ModbusAdresse…>`) | Konfiguracija (kod Pilota XML `<PilotParameter>` s PID-om) |
| `UserField2` | Dodatne postavke | Brzina čitanja (`Rate :100ms`) |
| `UserField3` | Alarmi (`Alarm Enable`, `AlarmHigh`…) | Status (`1`) |

U uputama "polje **Value** sadrži adresu" odnosi se na `UserField1`.

Primjer jednog spremanja Pilota (7. 7. 2026. u 19:11):

| `_time` | `RefMesurement` | `_field` | `_value` |
|---|---|---|---|
| 2026-07-07 19:11 | Pilot | UserField1 | `<?xml … <PilotParameter> …` |
| 2026-07-07 19:11 | Pilot | UserField2 | `Rate :100ms` |
| 2026-07-07 19:11 | Pilot | UserField3 | `1` |

Pilot konfiguracija je od 5. do 8. 7. 2026. spremljena desetke puta, što izgleda kao razdoblje podešavanja regulatora.

## PID parametri

- **Gdje su:** uređaj **Pilot** (Id 44, tip `PilotRovExtern`) → stupac `adresse` u `Data.db` / polje `UserField1` u Influxu → dio `<States>`.
- **Za koje modove:** `heading` (auto heading), `depth` (auto depth), `altitude` (auto altitude).
- **Što su:** postavke regulatora (pojačanja P, I i D), a ne mjerenja. Po decimalama se vidi da su vjerojatno izračunate auto-tuningom (dio `<AutoTuning>` u istom XML-u).
- **Promjene:** zapis ne kaže što se promijenilo, nego se uvijek sprema cijeli XML. Promjenu otkriješ usporedbom dva uzastopna zapisa, a to radi `pid_history.py`.

Trenutne vrijednosti u `Data.db`:

| Auto mod | `StateName` | P (`PropTerm`) | I (`IntegralTerm`) | D (`DerivativeTerm`) |
|---|---|---|---|---|
| Auto heading | `heading` | 50.2615 | 0.7120 | 40.4106 |
| Auto depth | `depth` | 27.0055 | 0.1350 | 16.0392 |
| Auto altitude | `altitude` | 27.0055 | 0.1350 | 16.0392 |

Depth i altitude imaju iste P, I i D, a razlikuju se samo u ograničenjima izlaza (altitude ima ±80).

## PID ukratko

PID regulator drži neku veličinu (dubinu, smjer, visinu iznad dna) na željenoj vrijednosti. Računa pogrešku (željeno − stvarno) i iz nje:

- **P** gura proporcionalno trenutnoj pogrešci;
- **I** zbraja pogrešku kroz vrijeme i uklanja trajno odstupanje;
- **D** reagira na brzinu promjene i koči da ROV ne prebaci preko cilja.

## Zašto je to važno za zadatak 6

Tvoja tema je odziv ROV-a pri različitim parametrizacijama. Za nju trebaš:

1. **Kad se PID promijenio**, da znaš granice razdoblja s istim postavkama. To dolazi iz `Management` → Pilot.
2. **Kako se ROV ponašao** u tim razdobljima (dubina, heading, zaroni). To dolazi iz mjernih measurementa.
3. **Smetnje u radu** (prekidi komunikacije s Console Pilot). Takva razdoblja treba izdvojiti ili posebno označiti.

## Zadatak 6, ukratko

Python skripta koja preko upita na Influx automatski:

- **prepoznaje promjene PID-a** za auto heading, depth i altitude (već postoji `pid_history.py`);
- **broji zarone**, npr. dublje od 100 m, s početkom, krajem, trajanjem i maksimalnom dubinom;
- **broji prekide komunikacije** s uređajem Console Pilot;
- **ne zagušuje bazu**, jer upite šalje u manjim vremenskim komadima i sa sažimanjem (`aggregateWindow`).

### Pitanja za mentora

1. Što je zaron (npr. od trenutka kad dubina prijeđe 5 m do povratka iznad 5 m) i koji signal dubine je mjerodavan?
2. Računa li se zaron "dublji od 100 m" ako je u nekom trenutku prešao 100 m?
3. Koji signal pokazuje prekid komunikacije s Console Pilot i koliko dugo mora trajati da se računa?
4. Je li dovoljna Python skripta s CSV/tablicom ili treba sučelje?
