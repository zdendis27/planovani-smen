# Plánování směn v malé nemocnici

Školní projekt z předmětu PV, SPŠE Ječná. Program hledá přípustné rozpisy služeb lékařů podle zadaných pravidel.

**Stav:** rozpracováno. Hotové je načtení situace, pravidla a hledání v jednom procesu.

## Spuštění

Stačí Python 3.9 nebo novější, nic se neinstaluje.

```
py src/main.py situations/vo1.json 10
```

První údaj je soubor se situací, druhý nejvyšší počet vypsaných rozpisů. Na Macu použijte `python3` místo `py`.

## Testy

```
py -m unittest discover test
```
