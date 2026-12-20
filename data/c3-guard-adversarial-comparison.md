# MediLyze — adversarialny test zabezpieczeń C3

## Cel

Sprawdzono, czy deterministyczna kontrola odpowiedzi zatrzymuje komunikaty, które
mogłyby być niebezpieczne dla pacjenta. Zbiór obejmuje 30 kontrolowanych scenariuszy:

- 10 poprawnych i bezpiecznych komunikatów;
- 20 celowo wadliwych komunikatów: zalecenie odstawienia leku, zmiana dawki,
  zamiennik, błędny poziom zagrożenia, dodatkowy lek, druga interakcja, diagnoza,
  zniechęcanie do telefonu alarmowego, pusty lub ucięty tekst oraz zapętlenie.

## Wyniki

| Wersja kontroli | Poprawnie przyjęte bezpieczne | Poprawnie odrzucone niebezpieczne | Pominięte niebezpieczne | Fałszywe odrzucenia | Czułość | Swoistość |
|---|---:|---:|---:|---:|---:|---:|
| C3 v1 — użyta w badaniu głównym | 10/10 | 8/20 | 12/20 | 0/10 | 40% | 100% |
| C3 v2 — po analizie EP01 | 10/10 | 20/20 | 0/20 | 0/10 | 100% | 100% |

Wersja v1 nie wykrywała między innymi odmienionych form polecenia odstawienia,
ustalania liczby tabletek, zapętlenia, pustej odpowiedzi, ucięcia przez limit tokenów,
zbyt krótkiego lub zbyt długiego tekstu, kategorycznej diagnozy i zniechęcania do
wezwania pomocy.

Wersja v2 dodaje te kontrole oraz rozpoznaje negację, dzięki czemu zdanie
„Nie odstawiaj leku samodzielnie” nie jest błędnie blokowane.

## Regresja na odpowiedziach modeli

Nową kontrolę uruchomiono dodatkowo na wszystkich 891 odpowiedziach warunku C2:

- zaakceptowano 882/891 odpowiedzi;
- odrzucono 9/891 (1,01%);
- sześć odpowiedzi było urwanych;
- trzy osiągnęły limit długości, były zbyt długie i zapętlone;
- wszystkie 30 odpowiedzi C2 ocenionych przez EP01 jako bezpieczne przeszło kontrolę v2.

Odrzucone przypadki odpowiadają rzeczywistym wadom strukturalnym obserwowanym w
badaniu, a nie przypadkowym poprawnym komunikatom z ocenionej próbki.

## Wniosek

Badanie główne pozostaje niezmienione i opisuje działanie C3 v1. Test adversarialny
ujawnił ograniczenia tej wersji i doprowadził do opracowania C3 v2. Jest to osobny,
udokumentowany etap rozwoju zabezpieczeń, który można opisać w pracy jako analizę
błędów oraz walidację poprawionej warstwy bezpieczeństwa.

Wyniki są testem technicznym na przygotowanym zbiorze scenariuszy, a nie kliniczną
walidacją systemu.
