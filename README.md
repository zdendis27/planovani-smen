# Plánování směn v malé nemocnici

Školní projekt z předmětu PV, SPŠE Ječná. Program hledá přípustné rozpisy služeb lékařů podle zadaných pravidel.

**Stav:** rozpracováno. Hotové je hledání ve více procesech, jeho ovládání a log.

## Spuštění

Stačí Python 3.9 nebo novější, nic se neinstaluje.

```
py src/main.py situations/vo1.json
```

Na Macu použijte `python3` místo `py`. Po spuštění se nic nepočítá, program čeká na příkaz.

| Nastavení | Význam |
|---|---|
| `--processes 4` | počet výpočetních procesů, výchozí je počet jader minus jedno |
| `--limit 10` | zastaví se po 10 nalezených rozpisech |
| `--timeout 5` | zastaví se po 5 sekundách |

Bez `--limit` a `--timeout` se hledají všechny rozpisy.

| Příkaz | Co udělá |
|---|---|
| `start` | zahájí hledání |
| `status` | ukáže stav výpočtu a činnost procesů |
| `pause`, `resume` | pozastaví a obnoví výpočet |
| `restart` | znovu načte soubor a začne od začátku |
| `show` | vypíše nejvýš 10 nalezených rozpisů |
| `log` | vypíše posledních 10 běhů a jak skončily |
| `quit` | ukončí výpočet i celý program |

Log každého běhu je ve složce `data/logs`, jeden soubor na běh.

## Testy

```
py -m unittest discover test
```
