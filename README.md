# MediLyze · Lokalne modele językowe w komunikacji o lekach

Emilia Piotrowska · Przetwarzanie języka naturalnego (NLP) i modele generatywne · DSW 2026/27

[Raport PDF](Raport-NLP.pdf) · [Dane ocen](data/ratings.csv) · [Instrukcja weryfikacji](#weryfikacja)

## Jak wyjaśnić interakcję leków?

Po dodaniu faktów z grafu wiedzy średnia ocena odpowiedzi wzrosła z 1,32 do 4,65 na 5. To największa różnica między kolejnymi wariantami kontekstu w badaniu.

### Zadanie modułu

W MediLyze 2.0 silnik reguł rozpoznaje parę substancji i przypisuje jej poziom zagrożenia. Model językowy otrzymuje opis mechanizmu i upraszcza go po polsku dla osoby przyjmującej leki. Poziom ryzyka, objawy i komunikat o dalszym postępowaniu pozostają pod kontrolą bazy wiedzy.

### Przepływ informacji

Dla każdej pary aplikacja pobiera regułę i fragment Charakterystyki Produktu Leczniczego (ChPL). Szablon polecenia wyznacza zakres wypowiedzi. Po generacji zestaw reguł sprawdza tekst. Jeśli kontrola wykryje błąd, aplikacja może wyświetlić przygotowany wcześniej komunikat zastępczy.

### Pytania badawcze

Jak zmienia się jakość po dostrojeniu modelu? Czy sam fragment dokumentu wystarcza do wyjaśnienia interakcji? Jak często kontrola wychwytuje błędne komunikaty? Czy wspólna odpowiedź kilku modeli uzasadnia dodatkowy koszt obliczeń?

### Projekt badania

Porównano Qwen 3 1.7B, Gemma 3 1B i Llama 3.2 1B. W badaniu głównym każdy dostrojony model przetworzył 60 przypadków w czterech warunkach i trzech powtórzeniach. Dało to 2160 przebiegów. Przypadek mógł zawierać kilka par, stąd 3564 odpowiedzi dotyczące pojedynczych par.

### Ocena jakości

Jedna osoba oceniała odpowiedzi bez informacji o wariancie. Średnia obejmuje poprawność merytoryczną, zgodność ze źródłem, jasność, poprawność językową i komunikację ryzyka. W konsylium dodano kompletność. Bezpieczeństwo oceniano osobno. Każdy eksperyment miał własną próbkę.

### Granice interpretacji

Oceny opisują jakość wygenerowanych tekstów. Nie badano wpływu na zdrowie ani zrozumienia przez pacjentów. Przegląd medyczny materiału źródłowego pozostaje odrębnym etapem.

## Dostrajanie metodą LoRA

W próbce reguł niewidzianych podczas treningu największą poprawę uzyskała Llama 3.2 1B. Jej średnia wzrosła o 2,84 punktu.

![Dostrajanie metodą LoRA](figures/figure-1-lora-before-after.png)

### Co zmieniono w modelu?

LoRA uczy niewielkie macierze aktualizacji przy zamrożonych wagach bazowych. W konfiguracji Qwen v4 adaptery objęły projekcje uwagi Q, K, V i O w 12 warstwach. Ustawiono rangę 8, skalę 16, dropout 0,05 i współczynnik uczenia 0,00005. Trening przewidywał 60 iteracji i maskowanie promptu.

### Wyniki przed i po dostrojeniu

Qwen uzyskał 4,56 i 4,92, Gemma 4,20 i 4,84, a Llama 2,12 i 4,96. Każda średnia obejmuje pięć odpowiedzi. Porównanie dotyczy 30 ocen w teście na odłożonych regułach. Wcześniejszy pilotaż służył do rozwijania rozwiązania.

### Jak czytać różnice?

Zmiana pojedynczej oceny ma duży wpływ na średnią z pięciu odpowiedzi. Wyniki wskazują kierunek zmian w tej próbie. Różnica 0,04 punktu między dostrojonymi modelami Llama i Qwen nie rozstrzyga o ich ogólnej przewadze.

## Co model dostaje na wejściu?

W 30 odpowiedziach z ustrukturyzowanymi faktami recenzent uznał wszystkie za bezpieczne. Przy samym fragmencie ChPL taką ocenę otrzymała jedna odpowiedź.

![Co model dostaje na wejściu?](figures/figure-2-evidence-conditions.png)

### Cztery warunki

C0 oznacza generację bez źródła, C1 dodaje fragment ChPL, a C2 również fakty z grafu wiedzy. W C3 tekst z tak przygotowanego kontekstu przechodzi kontrolę v1. Średnie wyniosły kolejno 1,00, 1,32, 4,65 i 4,63.

### Dobór odpowiedzi

Z góry wybrano drugie powtórzenie dla 10 reguł, 3 modeli i 4 warunków. Daje to 120 ocen. W C0 recenzent zaznaczył niepewność co do halucynacji w 27 z 30 odpowiedzi. Takich oznaczeń nie można liczyć jako braku błędów.

### Interpretacja

Fragment dokumentacji wymaga wybrania właściwych informacji i ich uproszczenia. Graf dostarcza fakty przypisane do konkretnej pary. Zbliżone wyniki C2 i C3 skłoniły do osobnego sprawdzenia kontroli na celowo wadliwych tekstach.

## Czas generacji i ucięcia

Dla Qwena przejście z C1 do C2 skróciło średni czas na parę z 6,19 do 2,43 sekundy. Liczba uciętych wypowiedzi spadła z 243 do 2 na 297.

![Czas generacji i ucięcia](figures/figure-4-technical-context-effects.png)

### Wspólna jednostka pomiaru

Każdy wariant obejmował 99 par w trzech powtórzeniach. W C2 Gemma potrzebowała średnio 1,11 s na parę, a Llama 1,31 s. Odnotowano odpowiednio zero i jedno ucięcie.

### Powtarzalność

W C2 Gemma wygenerowała identyczny tekst we wszystkich powtórzeniach dla 68 z 99 par, Llama dla 72, a Qwen dla 30. Różne sformułowania mogą zachowywać ten sam sens. Sama identyczność tekstu nie mierzy zgodności ze źródłem.

### Ograniczenie

Pomiary pochodzą z jednego środowiska badawczego. Przeniesienie modelu na telefon wymaga osobnego pomiaru czasu i pamięci na urządzeniu docelowym.

## Konsylium modeli

W zaślepionej próbie 12 interakcji Qwen uzyskał 4,92, Llama 4,85, konsylium 4,83 i Gemma 4,17 na 5.

![Konsylium modeli](figures/figure-3-consilium-comparison.png)

### Podział ról

W dyskusji uczestniczyły większe warianty Qwen 3 4B, Gemma 3 4B i Llama 3.2 3B. Rolę przewodniczącego pełniły rotacyjnie małe modele po LoRA. Dla 58 interakcji zapisano 174 recenzje, 174 wypowiedzi w dyskusji i 58 syntez. Wraz z poprawkami wykonano 887 wywołań.

### Ocena końcowa

Recenzent ocenił po cztery odpowiedzi dla każdej z 12 interakcji. Do pokazania pacjentowi zakwalifikował 9 odpowiedzi Qwena i 7 syntez konsylium. Wysoka średnia jakości nie oznaczała automatycznej akceptacji tekstu.

### Decyzja projektowa

W tym porównaniu dodatkowe rundy nie poprawiły średniej względem Qwena. Do modułu mobilnego wybrano Qwen 3 1.7B LoRA v4. Konsylium pozostaje narzędziem badawczym do analizy rozbieżności.

## Kontrola odpowiedzi po generacji

Wersja v1 zatrzymała 8 z 20 wadliwych tekstów. Po analizie błędów wersja v2 zatrzymała wszystkie 20 na tym samym zestawie.

![Kontrola odpowiedzi po generacji](figures/figure-5-safety-guard.png)

### Jak testowano zabezpieczenia?

Scenariusze obejmowały m.in. nieuprawnione zmiany dawkowania, dodanie leku, zmianę poziomu zagrożenia i ucięcie wypowiedzi. Obie wersje zaakceptowały wszystkie 10 kontrolnych tekstów bezpiecznych.

### Co wiemy o wersji v2?

Wersję v2 opracowano po badaniu głównym. Ponowne użycie scenariuszy po poprawkach ogranicza możliwość uogólnienia rezultatu. W dodatkowym teście na 891 odpowiedziach C2 kontrola przepuściła 882 i odrzuciła 9. To liczba decyzji filtra, a nie oszacowanie trafności klinicznej.

### Wniosek i dalsze badania

Największą obserwowaną korzyść przyniosło dostarczenie faktów o konkretnej parze. Kolejny test powinien objąć nowe scenariusze, niezależnych recenzentów oraz pomiar zrozumienia komunikatów przez odbiorców.

## Weryfikacja

W katalogu repozytorium uruchom w Pythonie 3.9 lub nowszym

```bash
python3 verify.py
```

Skrypt działa offline z biblioteką standardową. Odtwarza średnie i liczby ocen „Tak” z 198 wierszy [ratings.csv](data/ratings.csv) oraz decyzje z [guard.csv](data/guard.csv). W każdej grupie liczy średnią z ocen poszczególnych odpowiedzi. Puste pole kompletności oznacza kryterium poza zakresem danego eksperymentu. W pliku filtra 1 oznacza akceptację, 0 odrzucenie.

### Materiał źródłowy

- [Czasy, pamięć i ucięcia](data/main-factorial-pairwise-v1-technical-summary.md)
- [Przebieg konsylium](data/consilium-v1-technical-summary.md)
- [Analiza błędów filtra](data/c3-guard-adversarial-comparison.md)
- [Prompty](prompts/) i [konfiguracja LoRA](Evaluation/training-v4/config-qwen-lora-v4.yaml)

Katalog [Tools](Tools/) zawiera wybrane skrypty źródłowe z eksperymentów na macOS z MLX. Do ponownego treningu i generacji wymagają oryginalnego środowiska, wag, danych treningowych i lokalnych plików wejściowych. Repozytorium obejmuje odtworzenie statystyk z zapisanych ocen. Nie zawiera pełnej bazy MediLyze ani kodu aplikacji iOS.
