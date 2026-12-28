# Plánování směn v malé nemocnici

Školní projekt z předmětu PV, SPŠE Ječná. Program hledá přípustné rozpisy služeb lékařů podle zadaných pravidel.

**Stav:** rozpracováno. Hotové je načtení situace, pravidla a hledání ve více procesech.

## Spuštění

Stačí Python 3.9 nebo novější, nic se neinstaluje.

```
py src/main.py situations/vo1.json
```

Na Macu použijte `python3` místo `py`. Vypíše se nejvýš 10 rozpisů a souhrn výpočtu.

| Nastavení | Význam |
|---|---|
| `--processes 4` | počet výpočetních procesů, výchozí je počet jader minus jedno |
| `--limit 10` | zastaví se po 10 nalezených rozpisech |
| `--timeout 5` | zastaví se po 5 sekundách |

Bez `--limit` a `--timeout` se hledají všechny rozpisy.

## Testy

```
py -m unittest discover test
```
