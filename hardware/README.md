# Źródła sprzętowe

Katalog zawiera pliki projektowe płytki, na której działa ten sterownik. Nie są one
budowane ani importowane przez kod Pythona — służą do weryfikacji pinów, napięć i
połączeń opisanych w [../docs/HARDWARE.md](../docs/HARDWARE.md).

## `adafruit-mcp2221-pcb/`

Kopia oficjalnego repozytorium PCB firmy Adafruit dla płytki **Adafruit 4471**.

| | |
|---|---|
| Źródło | https://github.com/adafruit/Adafruit-MCP2221-PCB |
| Commit | `53e780f92007ff5cd0de8680872af6d316c64847` (2019-12-20) |
| Format | EagleCAD — schemat `.sch` i płytka `.brd` |
| Autor | Limor Fried / Ladyada, Adafruit Industries |
| Licencja | Creative Commons Attribution/Share-Alike 3.0 — patrz `adafruit-mcp2221-pcb/license.txt` |

Pliki są zwendorowane, a nie podpięte jako submoduł, aby projekt pozostał kompletny
przy pobraniu jednego repozytorium. Oryginalny opis producenta zachowano w
`adafruit-mcp2221-pcb/README.upstream.md`; jego treść musi towarzyszyć każdej dalszej
redystrybucji tych plików, zgodnie z warunkami CC BY-SA.

Aktualizacja do nowszej wersji upstream:

```bash
git clone --depth 1 https://github.com/adafruit/Adafruit-MCP2221-PCB /tmp/mcp2221-pcb
rsync -a --delete --exclude .git /tmp/mcp2221-pcb/ hardware/adafruit-mcp2221-pcb/
mv hardware/adafruit-mcp2221-pcb/README.md hardware/adafruit-mcp2221-pcb/README.upstream.md
```

Po aktualizacji zaktualizuj commit podany w tabeli powyżej.

## `fritzing/`

Część Fritzing dla tej samej płytki (`.fzp` oraz widoki SVG: breadboard, ikona, PCB,
schemat). Pochodzi z biblioteki części Adafruit i przydaje się do rysowania połączeń
w dokumentacji.

## Uwaga licencyjna

Kod tego projektu jest objęty licencją Apache-2.0 ([../LICENSE](../LICENSE)). Materiały
w katalogu `hardware/` mają własne warunki producenta i licencja Apache-2.0 ich nie
obejmuje.
