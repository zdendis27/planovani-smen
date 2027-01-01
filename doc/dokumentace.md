# Plánování směn v malé nemocnici: dokumentace

| | |
|---|---|
| **Projekt** | I. Plánování směn v malé nemocnici |
| **Autor** | Zdeněk Vacek, C4a |
| **Kontakt** | zdenekvacek007@gmail.com |
| **Datum** | 1. 1. 2027 |
| **Škola** | Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30 |
| **Předmět** | PV |
| **Použití AI** | AI byla použita na úpravu, generování, upgrade a zkrášlení metod. Byla použita k psaní dokumentace, pochopení problémů, analýze a vysvětlení, také při rozhodování. Model: Claude Opus 5.6 (Anthropic) v nástroji Claude Code. |
| **Repozitář** | <https://github.com/zdendis27/planovani-smen> |

Jde o **školní projekt**. Není určený pro plánování služeb ve skutečné nemocnici.

## Obsah

1. [Požadavky](#1-požadavky)
2. [Architektura](#2-architektura)
3. [Jak se hledají rozpisy](#3-jak-se-hledají-rozpisy)
4. [Chování za běhu](#4-chování-za-běhu)
5. [Rozhraní a závislosti](#5-rozhraní-a-závislosti)
6. [Konfigurace a formát dat](#6-konfigurace-a-formát-dat)
7. [Instalace, spuštění a použití](#7-instalace-spuštění-a-použití)
8. [Chybové stavy](#8-chybové-stavy)
9. [Testování a splnění požadavků](#9-testování-a-splnění-požadavků)
10. [Verze a známá omezení](#10-verze-a-známá-omezení)
11. [Právní a licenční informace](#11-právní-a-licenční-informace)

## 1. Požadavky

Aplikace hledá přípustné rozpisy služeb lékařů. Služba je denní nebo noční. Rozpis je přípustný, když neporušuje žádné zadané pravidlo.

```mermaid
flowchart LR
    U([Uživatel])
    U --- A[Zadat nebo načíst situaci]
    U --- B[Spustit hledání ve zvoleném režimu]
    U --- C[Sledovat stav a činnost procesů]
    U --- D[Pozastavit, obnovit, restartovat, ukončit]
    U --- E[Prohlížet rozpisy]
    U --- F[Najít náhradu za lékaře]
    U --- G[Prohlédnout log minulých běhů]
```

| Č. | Požadavek |
|---|---|
| P1 | Výpočet běží skutečně paralelně a žádná práce se nedělá dvakrát. |
| P2 | Lékaři, kvalifikace, období, obsazení a pravidla se zadávají bez změny kódu. |
| P3 | Tři režimy: všechny rozpisy, nejvýš N rozpisů, hledání po omezenou dobu. |
| P4 | Po spuštění se nic nepočítá, čeká se na pokyn uživatele. |
| P5 | Během výpočtu funguje stav, pauza, pokračování, restart a ukončení. |
| P6 | Uživatel vidí, co dělají jednotlivé procesy. |
| P7 | Průběh lze zpětně dohledat i po pádu programu nebo počítače. |
| P8 | Program běží na školním PC bez vývojového prostředí. |
| P9 | Aplikace umí něco navíc: šťastnou náhodu. |

## 2. Architektura

Stránka v prohlížeči jen zobrazuje data a posílá příkazy. Hlavní proces výpočet řídí, samotné hledání dělají pracovní procesy.

```mermaid
flowchart TB
    subgraph Prohlížeč
        WEB["Stránka<br>index.html, style.css, app.js"]
    end
    subgraph Hlavní proces
        SRV["WebServer<br>server.py"]
        APP["Application<br>application.py"]
        COO["Coordinator ve vlastním vlákně<br>coordinator.py"]
        LOG["RunLog<br>log.py"]
        REP["Náhrada<br>replacement.py"]
    end
    subgraph Pracovní procesy
        W1["Worker 1<br>worker.py"]
        WN["Worker N<br>worker.py"]
    end
    SIT[("situations/*.json")]
    LOGS[("data/logs/*.jsonl")]

    WEB <-->|"HTTP a JSON, jen 127.0.0.1"| SRV
    SRV --> APP
    SRV <--> SIT
    APP --> COO
    APP --> REP
    COO --> LOG --> LOGS
    COO -->|"fronta úkolů, události stop a pause"| W1
    COO -->|"fronta úkolů, události stop a pause"| WN
    W1 -->|"fronta zpráv"| COO
    WN -->|"fronta zpráv"| COO
```

| Soubor | Odpovědnost |
|---|---|
| `src/main.py` | spustí server a otevře prohlížeč |
| `src/server.py` | převádí požadavky HTTP na volání aplikace |
| `src/application.py` | start, pauza, pokračování, restart, ukončení; hlídá, že běží nejvýš jeden výpočet |
| `src/coordinator.py` | jeden běh: rozdělí práci, spustí procesy, sbírá výsledky, hlídá limit a čas |
| `src/worker.py` | hledání rozpisů v pracovním procesu |
| `src/rules.py` | pravidla, jedna funkce pro každý typ |
| `src/config.py` | načtení a kontrola situace |
| `src/replacement.py` | šťastná náhoda |
| `src/log.py` | zápis a čtení logu |
| `src/web/` | stránka |

```mermaid
classDiagram
    class WebServer {
        +app
        +situation_folder
        +situation_path(name)
    }
    class Handler {
        +do_GET()
        +do_POST()
    }
    class Application {
        +start()
        +pause()
        +resume()
        +restart()
        +quit()
        +status()
        +schedule(index)
        +replacement()
        +history()
    }
    class Coordinator {
        +state
        +found
        +schedules
        +run()
        +pause()
        +resume()
        +stop()
        +status()
    }
    class RunLog {
        +write(event)
        +close()
    }
    class Worker {
        +run()
        +checkpoint()
        +send_batch()
    }
    WebServer ..> Handler : vytváří pro každý požadavek
    WebServer --> Application
    Application --> "0..1" Coordinator : aktuální běh
    Application --> "0..1" RunLog
    Coordinator ..> "1..32" Worker : spouští v procesech
```

### Použité vzory

- **Producent a konzument:** koordinátor plní frontu úkolů a procesy z ní berou. U fronty zpráv je to naopak.
- **Skupina pracovníků:** pevný počet procesů si postupně bere úkoly, takže rychlejší proces udělá víc práce.
- **Strategie:** každý typ pravidla má vlastní funkci se stejnými parametry, vybírá se ze slovníku `RULE_FUNCTIONS`. Nové pravidlo znamená novou funkci a popis jeho polí v `config.py`; aby šlo zadat i ve formuláři, je třeba doplnit i `app.js`.
- **Fasáda:** server zná jen třídu `Application`, o procesech a frontách neví.

### Proč procesy, a ne vlákna

V běžném Pythonu (CPython) dovolí zámek GIL počítat v jednom procesu vždy jen jednomu vláknu. Vlákna by se u tohoto výpočtu jen střídala. Každý proces má vlastní interpret, takže procesy počítají opravdu současně. Vlákna se používají jen tam, kde se hlavně čeká: pro webové požadavky a pro koordinátora.

### Synchronizace

| Prostředek | K čemu slouží | Co by se stalo bez něj |
|---|---|---|
| fronta úkolů, bez omezení délky | rozdává práci, na konci má pro každý proces značku `None` | dva procesy by mohly vzít stejný úkol |
| fronta zpráv, nejvýš 100 zpráv | výsledky a stav od procesů | při rychlém hledání by rostla spotřeba paměti |
| `stop_event` | oznámí procesům konec | po limitu nebo restartu by počítaly dál |
| `pause_event` | oznámí procesům pauzu | výpočet by nešel pozastavit |
| `Lock` v koordinátorovi | chrání stav, který mění koordinátor a čte web | stránka by mohla dostat napůl změněný stav |
| `Lock` v aplikaci | dva příkazy nespustí dva výpočty naráz | rychlé dvojité kliknutí by spustilo dva běhy |
| `Lock` v logu | události zapisují různá vlákna | řádky logu by se mohly promíchat |

Omezená je jen fronta zpráv. Kdyby byly omezené obě, mohl by koordinátor čekat na místo ve frontě úkolů a procesy zároveň na místo ve frontě zpráv. Nikdo by nepokračoval (deadlock).

## 3. Jak se hledají rozpisy

1. Služby jsou seřazené: den 1 denní, den 1 noční, den 2 denní a tak dále.
2. Pro další službu se zkoušejí všechny **kombinace** lékařů. Na pořadí nezáleží, takže dvojice Adam a Eva nevznikne podruhé jako Eva a Adam.
3. Po každém obsazení se zkontrolují pravidla. Při porušení se celá větev přeskočí a zkusí se další kombinace (**backtracking**).
4. Když jsou obsazené všechny služby, rozpis je hotový.

**Kontrola předem.** Nejdřív se ověří, zda jde každý den obsadit alespoň sám o sobě. Pokud ne, výpočet hned skončí a oznámí datum. Bez této kontroly by se u ukázky R5X stále dokola zkoušely dny před neobsaditelným pátkem.

**Rozdělení práce.** Úkol je začátek rozpisu. Koordinátor vezme prázdný rozpis a nahrazuje vždy nejkratší začátek všemi jeho přípustnými pokračováními, dokud nemá aspoň 8 úkolů na každý proces (malá situace jich může mít méně).

- Začátky se navzájem liší, proto žádný rozpis nevznikne ve dvou úkolech.
- Začátek je vždy nahrazen všemi pokračováními, proto žádný rozpis nechybí.

**Posílání výsledků.** Rozpisy se posílají po dávkách: při 500 kusech, nebo každých asi 0,1 s. Počítají se všechny, v paměti zůstává nejvýš 10 000.

**Limit.** Počet hlídá jen koordinátor. Z poslední dávky započítá jen tolik rozpisů, kolik do limitu chybí, výsledek je proto přesně N.

## 4. Chování za běhu

### Stavy výpočtu

```mermaid
stateDiagram-v2
    [*] --> ready
    ready --> running : Start
    running --> paused : Pause
    paused --> running : Resume
    running --> ended : konec hledání
    paused --> ended : Restart nebo Quit
    ended --> running : Start nebo Restart
```

`ended` na obrázku zastupuje jeden z těchto konečných stavů:

| Stav | Kdy nastane | Je počet úplný? |
|---|---|---|
| `complete` | vše je prohledáno | ano, nula znamená, že rozpis neexistuje |
| `limit reached` | nalezeno N rozpisů | ne, může jich být víc |
| `timeout` | vypršel čas | ne |
| `stopped by user` | Restart nebo Quit během výpočtu | ne |
| `error` | chyba, například pád pracovního procesu | ne |

### Spuštění a hledání

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant P as Stránka
    participant S as WebServer
    participant A as Application
    participant C as Coordinator
    participant W as Pracovní procesy
    U->>P: Start
    P->>S: POST /start
    S->>S: kontrola situace
    S->>A: start()
    A->>C: nové vlákno, run()
    S-->>P: 200
    C->>C: kontrola dní, rozdělení na úkoly
    C->>W: fronta úkolů, spuštění procesů
    loop dokud jsou úkoly
        W->>C: start, found, done
    end
    loop každou sekundu
        P->>S: GET /status
        S-->>P: stav, počet, činnost procesů
    end
    W->>C: end
    C->>C: stav complete, ukončení procesů
```

### Pauza a restart z pauzy

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant A as Application
    participant C as Coordinator
    participant W as Pracovní procesy
    U->>A: Pause
    A->>C: pause()
    C->>W: pause_event.set()
    Note over W: do asi 0,1 s přestanou počítat
    Note over C: čas se zastaví
    U->>A: Restart
    A->>A: kontrola nového nastavení
    A->>C: stop()
    C->>W: stop_event.set()
    W-->>C: procesy skončí
    Note over C: kdo neskončí do 2 s, je ukončen násilně
    A->>A: nový Coordinator a nový log
```

- Pauza se nezapočítává do časového limitu.
- Při restartu se nejdřív zkontroluje nové zadání. Chybné zadání běžící výpočet nezastaví.
- Každý běh má nové fronty a události, takže v něm nezůstane nic z předchozího.
- Po časovém limitu skončí výpočet, aplikace běží dál.

### Hledání v jednom pracovním procesu

```mermaid
flowchart TD
    A([Začátek]) --> B[Vzít úkol z fronty]
    B --> C{Je to None?}
    C -->|ano| Z([Poslat end a skončit])
    C -->|ne| D[Zkusit další kombinaci lékařů]
    D --> E{Zbývá nějaká?}
    E -->|ne, a nelze se vrátit| B
    E -->|ne, ale lze se vrátit| F[Vrátit se o službu zpět]
    F --> D
    E -->|ano| G{Platí všechna pravidla?}
    G -->|ne| D
    G -->|ano| H{Je rozpis celý?}
    H -->|ne| I[Přejít na další službu]
    I --> D
    H -->|ano| J[Přidat rozpis do dávky]
    J --> D
```

### Šťastná náhoda

Program vylosuje jednu službu v zobrazeném rozpisu, jejímu lékaři dá volno a hledá náhradu. Lékaře lze vybrat i kliknutím na jméno.

1. Za lékaře se postupně dosadí každý, kdo v dané službě ještě není.
2. Celý změněný rozpis se znovu zkontroluje podle všech pravidel.
3. Vyhovující se seřadí: nejdřív podle počtu služeb proti přáním, pak podle počtu služeb.
4. U ostatních se ukáže první pravidlo, které by porušili.

Změna je jen na obrazovce, uložené rozpisy zůstávají stejné.

## 5. Rozhraní a závislosti

### Síť

```mermaid
flowchart LR
    subgraph PC["Jeden počítač"]
        B["Prohlížeč"] <-->|"HTTP, TCP 127.0.0.1:8765"| S["Aplikace"]
    end
    X["Ostatní počítače"] -.-x|"nelze se připojit"| PC
```

| Údaj | Hodnota |
|---|---|
| Adresa | `127.0.0.1` (jen tento počítač) |
| Port | TCP 8765, konstanta `PORT` v `src/main.py` |
| Protokol | HTTP, data v JSON, kódování UTF-8 |
| Internet | není potřeba |

Obsazený port zároveň brání spuštění druhé aplikace.

### Adresy serveru

| Metoda a adresa | Vstup | Výsledek |
|---|---|---|
| `GET /` | | stránka |
| `GET /status` | | stav, počty, čas, činnost procesů |
| `GET /schedule?index=0` | pořadí uloženého rozpisu od 0 | rozpis po službách |
| `GET /situations` | | názvy uložených situací |
| `GET /situation?name=vo1` | název | obsah situace |
| `GET /history` | | posledních 10 běhů |
| `POST /start`, `POST /restart` | `situation`, `processes`, `limit`, `timeout` | `null` |
| `POST /pause`, `POST /resume` | `{}` | `null` |
| `POST /save` | `name`, `situation` | `null` |
| `POST /replacement` | `schedule`, `slot`, `doctor` | vhodní lékaři a důvody u ostatních |
| `POST /quit` | `{}` | `null`, aplikace skončí |

`limit` a `timeout` mohou být `null`, pak se neuplatní. Úspěch má kód 200, chybné zadání 400 a neznámá adresa 404. Chyba má tvar `{"error": "text"}`. Požadavky `POST` musí mít hlavičku `Content-Type: application/json`. Cizí webová stránka ji bez svolení serveru poslat nemůže, a proto nemůže aplikaci ovládat.

### Závislosti

| Závislost | Verze | Poznámka |
|---|---|---|
| Python | 3.9 nebo novější | jen standardní knihovna, vyvíjeno na 3.9.6 |
| Webový prohlížeč | současná verze | se zapnutým JavaScriptem |

Projekt nepoužívá žádné knihovny třetích stran, externí služby, databázi ani zvláštní hardware.

## 6. Konfigurace a formát dat

### Nastavení hledání

| Položka | Přípustné hodnoty | Význam |
|---|---|---|
| Find | all / limited number / time limit | režim hledání |
| Number of schedules | celé číslo od 1 | kolik různých rozpisů stačí najít |
| Seconds | číslo větší než 0 | nejdelší doba hledání bez pauz |
| Processes | celé číslo 1 až 32, výchozí 4 | počet pracovních procesů; víc než počet jader obvykle nepomůže |

### Soubor situace

Situace je soubor JSON ve složce `situations`. Slouží k importu i exportu, stejná data vytváří formulář tlačítkem **Save**. Název souboru smí obsahovat jen písmena bez diakritiky, číslice, `_` a `-`.

```json
{
  "title": "Ukázka",
  "doctors": {"Adam": ["surgery"], "Eva": [], "Ivan": []},
  "start": "2027-01-04",
  "day_count": 7,
  "staffing": {
    "weekday": {"day": 1, "night": 1},
    "weekend": {"day": 1, "night": 1}
  },
  "rules": [
    {"type": "ban", "who": "Eva", "weekdays": ["sat", "sun"]},
    {"type": "count", "who": "everyone", "max": 1, "period": "day"}
  ],
  "wishes": [{"who": "Ivan", "shift": "night"}]
}
```

| Položka | Povinná | Hodnota |
|---|---|---|
| `title` | ne | název pro uživatele |
| `doctors` | ano | aspoň jeden lékař a seznam jeho kvalifikací, seznam může být prázdný; jméno nesmí být `everyone` |
| `start` | ano | první den, `RRRR-MM-DD` |
| `day_count` | ano | počet dní, 1 až 100 |
| `staffing` | ano | počet lékařů ve službě, celé číslo od 0, pro všední den a víkend, denní a noční |
| `rules` | ano | seznam pravidel, může být prázdný |
| `wishes` | ne | seznam přání |

### Pravidla

Platí jen pravidla, která jsou zadaná. Ani „nejvýš jedna služba denně“ neplatí automaticky.

| `type` | Povinná pole | Nepovinná pole | Význam |
|---|---|---|---|
| `ban` | `who` | časová | lékař v dané době neslouží |
| `count` | `who`, `period` a aspoň jedno z `min`, `max` | `shift` | počet služeb za období |
| `qualification` | `qualification`, `min` | časová | aspoň tolik lékařů s kvalifikací ve službě |
| `pair` | `who`, `with`, `relation` | časová | `never`: nikdy s nikým ze seznamu; `only`: jen s aspoň jedním ze seznamu |
| `sequence` | `who`, `after`, `forbidden` | | po směně `after` nesmí být další den směna `forbidden` |
| `days_in_row` | `who`, `max` | | nejvýš tolik dní služby po sobě |

| Pole | Hodnoty |
|---|---|
| `who` | jméno lékaře; u `count`, `sequence` a `days_in_row` také `everyone` |
| `period` | `day`, `week`, `total` |
| `shift`, `after`, `forbidden` | `day`, `night` |
| časová pole | `weekdays` (seznam z `mon` až `sun`), `from`, `to`, `except` (seznam dat), `shift` |

- Nevyplněné časové pole znamená bez omezení.
- **Týden** je sedm dní počítaných od prvního dne období, ne od pondělí.
- **Přání** má pole `who` a časová pole a říká, kdy by lékař sloužit chtěl. Žádný rozpis nevyřadí, jen řadí uložené rozpisy podle počtu služeb proti přáním.

### Log

Každý běh má vlastní soubor v `data/logs`, pojmenovaný podle času spuštění. Každý řádek je jedna událost v JSON:

```json
{"time": "2026-12-31T18:20:05.123", "event": "task started", "process": 2, "task": 7}
```

| Událost | Co obsahuje |
|---|---|
| `run started` | celou situaci a nastavení |
| `work split` | čísla úkolů a jejich začátky |
| `process started`, `process ended` | číslo procesu, při startu i systémové PID |
| `task started`, `task done` | číslo procesu a úkolu |
| `progress` | počet rozpisů a hotových úkolů, asi každých 5 s |
| `paused`, `resumed` | pauza a pokračování |
| `run ended` | konečný stav, počet rozpisů, případná chyba |

Každá událost se hned vynuceně zapíše na disk (`fsync`), aby zůstala i po výpadku. Chybí-li `run ended`, stránka označí běh jako `not ended properly` a ukáže nedokončené úkoly procesů. Výpočet po pádu nepokračuje, je třeba ho spustit znovu.

Když log nejde zapsat, například na plný disk, výpočet běží dál a stránka zobrazí upozornění. Do konce běhu se pak už nic nezapisuje.

## 7. Instalace, spuštění a použití

1. Nainstalujte Python 3.9 nebo novější.
2. Stáhněte repozitář a celý ho rozbalte.
3. Na Windows dvakrát klikněte na `start.bat`. Na Macu spusťte `python3 src/main.py`.
4. Otevře se stránka `http://127.0.0.1:8765/`. Načtěte nebo vyplňte situaci a stiskněte **Start**.
5. Program ukončíte tlačítkem **Quit application**.

Popis všech tlačítek je v [README](../README.md).

## 8. Chybové stavy

| Hlášení nebo projev | Příčina | Řešení |
|---|---|---|
| `The application is already running, or port 8765 is used…` | aplikace už běží, nebo port používá jiný program | použít otevřenou stránku; jinak ukončit druhý program nebo změnit `PORT` v `src/main.py` |
| `The search is already running.` | Start během výpočtu | použít Restart |
| `Unknown doctor '…'` | pravidlo uvádí lékaře, který v seznamu není | opravit jméno |
| `No doctor has the qualification '…'` | kvalifikaci nikdo nemá | doplnit ji lékaři, nebo zrušit pravidlo |
| `Min is greater than max.` | minimum je větší než maximum | opravit čísla |
| `Rule '…' is missing…`, `…has unknown fields…` | chybí povinné pole nebo je tam navíc neznámé | upravit podle části 6 |
| `Number of processes can be at most 32.` | příliš mnoho procesů | zadat 1 až 32 |
| výsledek 0 a datum | uvedený den nelze obsadit | uvolnit pravidla nebo snížit počet lékařů ve službě |
| `Process … ended unexpectedly.` | pracovní proces byl ukončen zvenku nebo spadl | spustit znovu; úkol procesu je v logu |
| `The log cannot be written…` | plný disk nebo chybí právo k zápisu | výpočet běží dál bez logu; uvolnit místo, další běh se zase zapíše |
| `No space left on device` při ukládání situace | plný disk | uvolnit místo a uložit znovu, původní soubor zůstal beze změny |
| `not ended properly` v historii | spadl celý program nebo počítač, nebo log nešlo dopsat | spustit znovu |
| okno `start.bat` píše, že nezná `python` | Python není nainstalovaný nebo není v `PATH` | nainstalovat Python a zaškrtnout přidání do `PATH` |

Po chybě pracovního procesu se výsledek nikdy neoznačí jako úplný.

## 9. Testování a splnění požadavků

### Automatické testy

```
py -m unittest discover test
```

Dne 1. 1. 2027 prošlo všech **73 testů** za 16 s (macOS, Apple M4, Python 3.9.6).

| Soubor | Co ověřuje |
|---|---|
| `test_config.py` | načtení ukázek, odmítnutí chybných situací |
| `test_rules.py` | každý typ pravidla, splnění i porušení |
| `test_worker.py` | hledání a srovnání s vyzkoušením úplně všech možností |
| `test_coordinator.py` | rozdělení práce, limit, čas, pauza, pád procesu |
| `test_application.py` | start, restart, ukončení z pauzy, log po zabití programu, plný disk |
| `test_server.py` | celý běh přes HTTP, chybné vstupy, druhá aplikace |
| `test_replacement.py` | náhrada nikdy neporuší pravidlo |

### Ukázky ze zadání

| Situace | Výsledek | Ověření |
|---|---|---|
| VO1 | 4 rozpisy | ručně: každý den 2 možnosti, 2 × 2 = 4 |
| VT2 | 4 066 278 rozpisů | shoda s nezávislým výpočtem; 37 s s 9 procesy |
| VU3 | nalezeno 10 různých rozpisů | znovu zkontrolována všechna pravidla |
| O4V | rozpis nalezen | znovu zkontrolována všechna pravidla |
| R5X | rozpis neexistuje | v pátek 8. 1. 2027 zbývají 2 lékaři na 4 místa |

### Zrychlení

Počet rozpisů VT2 nalezených za 6 s (Apple M4, 10 jader):

| Procesy | Nalezeno | Zrychlení |
|---|---|---|
| 1 | 180 565 | 1× |
| 2 | 319 815 | 1,8× |
| 4 | 532 773 | 3,0× |
| 9 | 669 087 | 3,7× |

Zrychlení neroste přímo s počtem procesů: část času zabere jejich spuštění, výsledky sbírá jediný koordinátor a jádra procesoru nejsou stejně rychlá.

### Ruční zkoušky

- V prohlížeči: načtení všech ukázek, zadání VT2 od začátku přes formulář, start, pauza, pokračování, restart, historie, šťastná náhoda a ukončení.
- Po ukončení tlačítkem, klávesami Ctrl+C, z pauzy i po násilném ukončení hlavního procesu nezůstal běžet žádný pracovní proces.
- **Windows 11** (1. 1. 2027): autor aplikaci ručně vyzkoušel, fungovala podle očekávání.

### Zhodnocení požadavků

| Č. | Stav | Čím je doloženo |
|---|---|---|
| P1 | splněno | měření zrychlení; stejný výsledek s různým počtem procesů, žádný rozpis dvakrát |
| P2 | splněno | všech pět ukázek je zadáno jen daty |
| P3 | splněno | testy limitu a časového limitu |
| P4 | splněno | test, že před startem nic neběží |
| P5 | splněno | testy pauzy, restartu a ukončení, zkouška v prohlížeči |
| P6 | splněno | seznam procesů na stránce |
| P7 | splněno | test čtení logu po zabití hlavního procesu; výpadek počítače zkoušen nebyl |
| P8 | částečně ověřeno | zkouška na Windows 11; na školním PC zatím nevyzkoušeno |
| P9 | splněno | `test_replacement.py` |

## 10. Verze a známá omezení

| Datum | Verze |
|---|---|
| 26. 12. 2026 | Část 1: pravidla a inicializace |
| 28. 12. 2026 | Část 2: procesy, limit a timeout |
| 30. 12. 2026 | Část 3: pauza, restart, ukončení a log |
| 31. 12. 2026 | Část 4: webová stránka s formulářem a tabulkou směn |
| 31. 12. 2026 | Část 5: šťastná náhoda a hledání náhrady |
| 1. 1. 2027 | Část 6: dokumentace |

Podrobná historie je v repozitáři Git.

**Známá omezení**

- Spor pravidel, který se projeví až za více dní, se předem nepozná. Hledání pak může trvat velmi dlouho, pomůže časový limit.
- Podle přání se řadí jen uložené rozpisy (nejvýš 10 000). První zobrazený proto nemusí být nejlepší ze všech.
- Po pádu se výpočet neobnoví, zůstane jen log.
- Nezohledňuje se, kdo sloužil před prvním dnem období.
- Kdyby někdo zvenku ukončil pracovní proces přesně při zápisu zprávy, mohl by se výpočet zaseknout.
- V úzkém okně je potřeba tabulku rozpisu posouvat do strany.
- Aplikace neposuzuje, zda jsou pravidla v souladu se zákoníkem práce nebo etická. Za zadání odpovídá uživatel.

## 11. Právní a licenční informace

- Projekt vznikl jako školní práce. Není k němu připojena žádná veřejná licence, pro další šíření je proto potřeba souhlas autora.
- Projekt neobsahuje knihovny ani obrázky třetích stran. Python je dostupný pod licencí PSF.
- Ukázkové situace vycházejí ze zadání projektu, jména lékařů jsou smyšlená.
- Situace a logy obsahují jména lékařů a údaje o jejich dostupnosti. Ukládají se jen v tomto počítači a nikam se neodesílají. Při použití skutečných jmen by šlo o osobní údaje podle GDPR.
- Program je bez záruky a není určený pro skutečný provoz nemocnice.
