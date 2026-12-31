# Plánování směn v malé nemocnici

Školní projekt z předmětu PV, SPŠE Ječná. Program hledá přípustné rozpisy služeb lékařů podle zadaných pravidel.

**Stav:** rozpracováno. Hotové je hledání ve více procesech, jeho ovládání, log, webová stránka a šťastná náhoda.

## Spuštění

Stačí Python 3.9 nebo novější, nic se neinstaluje.

- **Windows:** dvojklik na `start.bat`, nebo příkaz `py src/main.py`
- **Mac:** `python3 src/main.py`

V prohlížeči se otevře stránka `http://127.0.0.1:8765/`. Je dostupná jen z tohoto počítače. Druhé spuštění jen otevře stránku už běžící aplikace.

## Ovládání

1. V části **Situation** načtěte uloženou situaci, nebo vyplňte vlastní lékaře, pravidla a přání.
2. V části **Search** vyberte, co hledat: všechny rozpisy, daný počet, nebo co nejvíc za daný čas.
3. Stiskněte **Start**. Stav výpočtu a činnost procesů se obnovují každou sekundu.

| Tlačítko | Co udělá |
|---|---|
| Pause, Resume | pozastaví a obnoví výpočet |
| Restart | ukončí výpočet a začne znovu s tím, co je ve formuláři |
| Save | uloží situaci do složky `situations` |
| Show log | ukáže posledních 10 běhů a jak skončily |
| Quit application | ukončí výpočet i celý program |

Spočítají se všechny rozpisy, k prohlížení se jich ukládá nejvýš 10 000. Přání žádný rozpis nevyřadí, jen řadí ty uložené.

## Šťastná náhoda

Tlačítko **Lucky day** u zobrazeného rozpisu dá náhodnému lékaři volno a najde za něj náhradu. Kliknutím na jméno v tabulce lze lékaře vybrat ručně.

- Mění se jen jedna služba a výsledek vždy splňuje všechna pravidla.
- Nejdřív se nabídne ten, u koho je nejméně služeb proti přáním a kdo má nejméně služeb. Ostatní možnosti lze zvolit tlačítkem.
- U každého, kdo zaskočit nemůže, je vypsané pravidlo, které mu brání.
- Změna je jen na obrazovce, uložené rozpisy zůstávají stejné.

## Log

Log každého běhu je ve složce `data/logs`, jeden soubor na běh.

## Testy

```
py -m unittest discover test
```
