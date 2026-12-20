# MediLyze — pełne konsylium v1: raport techniczny

## Kompletność

- Recenzje: 174/174.
- Wypowiedzi dyskusyjne: 174/174.
- Syntezy przewodniczących: 58/58.
- Łączna liczba wywołań generacyjnych z poprawami: 887.
- Integralność zamrożonych plików: 16 sprawdzonych, 0 niezgodności.

## Wyniki według etapu

| Etap | Model | Rekordy | Poprawy | Fallbacki / ucięcia | Śr. czas [s] | Maks. pamięć [MB] |
|---|---:|---:|---:|---:|---:|---:|
| critique | qwen | 58 | 2 | 0 | 4.76 | 2458.53 |
| critique | gemma | 58 | 0 | 0 | 4.39 | 3241.55 |
| critique | llama | 58 | 9 | 0 | 4.24 | 2133.97 |
| discussion | qwen | 58 | 53 | 1 | 2.01 | 2457.73 |
| discussion | gemma | 58 | 0 | 0 | 1.59 | 3234.36 |
| discussion | llama | 58 | 54 | 9 | 1.68 | 2087.02 |
| chair | qwen | 20 | 2 | 0 | 2.53 | 1239.00 |
| chair | gemma | 19 | 12 | 6 | 1.99 | 1608.45 |
| chair | llama | 19 | 1 | 1 | 1.77 | 1032.12 |

## Zabezpieczenia końcowe

- qwen: 20/20 zaakceptowanych, 0 fallbacków; powody: brak.
- gemma: 13/19 zaakceptowanych, 6 fallbacków; powody: {'consilium_repetition': 2, 'repetition': 1, 'consilium_meta_preamble': 2, 'truncated_answer': 1, 'too_short': 2}.
- llama: 18/19 zaakceptowanych, 1 fallbacków; powody: {'consilium_repetition': 1}.

## Interpretacja

Badanie zakończyło się technicznie i zachowało zamrożoną metodologię. Fallback nie jest błędem wykonania: jest mierzonym wynikiem odrzucenia tekstu przez zabezpieczenie. Raport nie stanowi oceny poprawności klinicznej ani jakości języka. Następnym etapem jest zaślepiona ocena porównawcza odpowiedzi indywidualnych i konsensusu.
