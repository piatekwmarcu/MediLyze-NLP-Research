# MediLyze — badanie główne, raport techniczny

Badanie zapisano w komplecie: **36 plików, 2160 przebiegów przypadków i 3564 odpowiedzi dla par leków**.
Nie wystąpił żaden błąd techniczny.

| Model | Warunek | Odpowiedzi | Ucięcia | Czas/parę | Pamięć | Śr. długość | Identyczne 3/3 | Odrzucone przez kontrolę |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gemma-3-1B-IT-LoRA-v2 | C0 | 297 | 224 | 3622 ms | 1179 MB | 1496 | 9/99 | 0 |
| Gemma-3-1B-IT-LoRA-v2 | C1 | 297 | 133 | 2738 ms | 1178 MB | 1267 | 10/99 | 0 |
| Gemma-3-1B-IT-LoRA-v2 | C2 | 297 | 0 | 1113 ms | 1178 MB | 433 | 68/99 | 0 |
| Gemma-3-1B-IT-LoRA-v2 | C3 | 297 | 0 | 1114 ms | 1179 MB | 433 | 68/99 | 0 |
| Llama-3.2-1B-Instruct-LoRA-v1 | C0 | 297 | 250 | 4227 ms | 1031 MB | 1354 | 7/99 | 0 |
| Llama-3.2-1B-Instruct-LoRA-v1 | C1 | 297 | 146 | 3273 ms | 1030 MB | 1067 | 12/99 | 0 |
| Llama-3.2-1B-Instruct-LoRA-v1 | C2 | 297 | 1 | 1311 ms | 1032 MB | 428 | 72/99 | 0 |
| Llama-3.2-1B-Instruct-LoRA-v1 | C3 | 297 | 1 | 1309 ms | 1026 MB | 428 | 72/99 | 0 |
| Qwen3-1.7B-LoRA-v4 | C0 | 297 | 297 | 6585 ms | 1242 MB | 1705 | 38/99 | 0 |
| Qwen3-1.7B-LoRA-v4 | C1 | 297 | 243 | 6192 ms | 1183 MB | 1596 | 8/99 | 0 |
| Qwen3-1.7B-LoRA-v4 | C2 | 297 | 2 | 2433 ms | 1211 MB | 591 | 30/99 | 0 |
| Qwen3-1.7B-LoRA-v4 | C3 | 297 | 2 | 2431 ms | 1242 MB | 591 | 30/99 | 0 |

## Wstępny wniosek

Warunki C0 i C1 często osiągają limit długości. C2 i C3 zdecydowanie częściej kończą odpowiedź prawidłowo, co wskazuje na znaczenie ustrukturyzowanego grafu wiedzy. Brak odrzuceń w C3 oznacza, że w tym zbiorze modele po dostrojeniu nie wywołały reguł bezpieczeństwa; skuteczność zabezpieczeń trzeba sprawdzić osobnym testem celowo niebezpiecznych odpowiedzi.

Fragmenty ChPL nadal mają status wstępny do czasu późniejszej kontroli lekarza.
