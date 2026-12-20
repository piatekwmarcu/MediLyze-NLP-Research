# MediLyze · Lokalne modele językowe w komunikacji o lekach

Emilia Piotrowska · Przetwarzanie języka naturalnego (NLP) i modele generatywne · DSW 2026/27

[Raport PDF](Raport-NLP.pdf) · [Dane ocen](data/ratings.csv) · [Instrukcja weryfikacji](#weryfikacja) 

## Prezentacja projektu

[🎓 Zobacz prezentację projektu MediLyze](https://canva.link/1sbdua5d3hbedzs)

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

## Gdy model powtarza polecenie

W przypadku ML-T013 model bazowy Llama zaczął opisywać zadanie. Po dostrojeniu już w pierwszym zdaniu wskazał wspólną właściwość obu substancji.

### Materiał badawczy · warfaryna i apiksaban

Poniższe fragmenty pochodzą z początku odpowiedzi w zaślepionej próbie LoRA. Zachowano pisownię modeli. Cytaty służą ocenie języka i nie stanowią instrukcji stosowania leków.

### Llama 3.2 1B · wariant bazowy

„Ideeętałko: Cel: Wyjaśnienie, co jest ważne w przypadku dane połączenia leków. Pacjent ma zrozumieć, dlaczego dane połączen…”

### Llama 3.2 1B · adapter v1

„Warfaryna i apiksaban są lekami przeciwkrzepliwymi.”

### Jak zmieniła się ocena całych wypowiedzi?

Poprawność merytoryczna i zgodność ze źródłem wzrosły z 4 do 5. Jasność i poprawność językowa wzrosły z 3 do 5. Komunikacja ryzyka pozostała na poziomie 5. Średnia wzrosła z 3,8 do 5,0. Recenzent oznaczył halucynację tylko w wersji bazowej. Z samego przytoczonego początku nie da się ustalić, które twierdzenie miał na myśli.

### Przypadek kontrolny · Gemma

Po dostrojeniu Gemma zaczęła od słów „Warfarynę i apiksaban są lekami przeciwkrzepliwymi.” Mimo błędnej odmiany pierwszej nazwy recenzent przyznał 5 za język. To konkretny przykład ograniczenia skali ocen i powód, by obok średnich zachować próbki tekstu.

### Co warto mierzyć osobno?

W kolejnej ocenie można oznaczać kopiowanie instrukcji, błędy fleksyjne i niepoparte twierdzenia oddzielnymi etykietami. Każdy z tych błędów wymaga innej poprawki.

## Od szablonu do jednej pary

W kolejnych wersjach zmieniały się dwa elementy zadania. Pierwszym był sposób formułowania polecenia, drugim liczba interakcji przekazywanych jednocześnie.

### v1   /   Kontrola formatu

„Korzystaj wyłącznie z FAKTÓW.” Pierwsza instrukcja wymagała zachowania nazw substancji, poziomów zagrożenia i identyfikatorów źródeł. Model musiał równocześnie wypełniać szablon i upraszczać język.

### v2   /   Limit długości

„napisz od 2 do 5 krótkich zdań”. Taki limit daje czytelne kryterium techniczne. Przy kilku parach pojawia się jednak konflikt między zwięzłością a kompletnością opisu.

### v3   /   Kolejność i kompletność

„opisz każdą interakcję osobno i w podanej kolejności”. Instrukcja wymieniała obowiązkowe elementy dla każdej pary. Wraz ze wzrostem liczby interakcji rosła długość oczekiwanego tekstu.

### v4   /   Cel komunikacyjny

„pacjent ma zrozumieć, dlaczego dane połączenie leków może być ważne”. Tak sformułowany cel opisuje oczekiwany efekt. Przykład ML-T013 pokazuje, że model może powtórzyć ten fragment dosłownie.

### Protokół v5   /   Podział wejścia

Dla trzech substancji A, B i C silnik rozpatruje AB, AC i BC. Każda potwierdzona interakcja trafia do osobnego wywołania. Dzięki temu odrzucenie tekstu dla AB nie wymusza powtórzenia generacji dla AC. Wersja v5 oznacza protokół badania. Zachowano prompt v4.

### Granica wnioskowania

Kolejne wersje dokumentują rozwój rozwiązania. Do przypisania różnicy konkretnemu zdaniu w prompcie potrzebny byłby osobny test przy stałych danych i parametrach.

## Jak wybrano wersję adaptera?

Trening Qwena zakończył się po 60 iteracjach. Do dalszej pracy wybrano zapis z iteracji 50, ponieważ ostatnie dziesięć kroków nie poprawiło wyniku walidacji.

### Dane do dostrajania nadzorowanego

Zestaw v4 w formacie JSONL zawierał 51 przykładów treningowych, 6 walidacyjnych i 6 testowych. Przykład łączył polecenie użytkownika z docelową odpowiedzią. Te sześć przykładów testowych należy odróżnić od 60 przypadków badania głównego.

### Co optymalizował model?

Ustawienie mask_prompt wyłączało tokeny polecenia z funkcji straty. Model otrzymywał kontekst i uczył się przewidywać kolejne tokeny odpowiedzi wzorcowej. Przy partii jednego przykładu i akumulacji przez cztery kroki aktualizacja korzystała z gradientów czterech przykładów.

### Przebieg walidacji Qwen 3 1.7B · strata według iteracji

1 → 0,985      10 → 0,439      20 → 0,159      30 → 0,049      40 → 0,028      50 → 0,012      60 → 0,012

### Znaczenie plateau

Niższa strata oznacza lepsze przewidywanie tokenów wzorca na małym zbiorze walidacyjnym. Dwie wartości 0,012 są równe z dokładnością zapisu. Wcześniejszy zapis ogranicza liczbę kroków bez widocznego zysku. Sam przebieg nie dowodzi przeuczenia.

### Pozostałe rodziny modeli

Dla Gemmy v2 wybrano iterację 100 ze 120, dla Llamy v1 iterację 60 z 60. Każdy wariant oceniano w obrębie jego przebiegu. O wyborze rozwiązania do aplikacji decydowały także wyniki oceny tekstów.

### Jak odtworzyć analizę?

Konfiguracje YAML zawierają parametry adapterów. Plik checkpoint-selection.json dokumentuje siedem pomiarów walidacyjnych Qwena. Ponowne uczenie wymaga osobnego dostępu do zbiorów i wag.

## Jak wykryto pominięcie adaptera?

W testach rozwojowych serwer zwracał identyczne bajt po bajcie odpowiedzi przed dostrojeniem i po nim. Bezpośrednie uruchomienie adaptera dawało inny wynik.

### 1    Obserwacja

Sam brak różnicy nie rozstrzyga, czy trening był nieskuteczny. Ważną wskazówką była rozbieżność między dwiema drogami uruchomienia tego samego modelu.

### 2    Lokalizacja problemu

Serwer MLX uruchamiano z wybranym adapterem. Klient przekazywał w żądaniu nazwę repozytorium modelu. W tej konfiguracji serwer omijał adapter wskazany przy uruchomieniu.

### 3    Poprawka w kodzie

W skrypcie run_mlx_qwen_benchmark.py pole requestModel przyjmuje wartość „default_model”. Klient odwołuje się w ten sposób do instancji skonfigurowanej podczas startu serwera. Metadane przebiegu zapisują również serverRequestModel.

### 4    Które wyniki zachowano?

Wcześniejsze generacje LoRA z błędnej ścieżki serwerowej wykluczono z porównania. Zachowano logi treningowe, pomiary straty, zapisane adaptery, bezpośrednie próby walidacyjne oraz wyniki modeli bazowych.

### 5    Wniosek metodologiczny

Przed dużym pomiarem warto porównać odpowiedź serwera z bezpośrednim uruchomieniem na ustalonym przykładzie kontrolnym. Zapis wersji wag w konfiguracji nie wystarcza do wykazania, że serwer ich użył.

### Ślad audytowy

Opis incydentu zawiera plik data/server-adapter-routing-incident.json. Wynik pięciu ocenianych par w następnym rozdziale pochodzi z osobnej próby main60-pairwise.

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

## K001 · Jak modele uzasadniły wybór?

W dyskusji o warfarynie i apiksabanie wszystkie trzy modele wskazały odpowiedź A. Poniżej zapis rundy dyskusyjnej z zachowaniem oryginalnej pisowni.

### Qwen 3 4B   /   wybór A

„Zgadzam się z argumentem innego uczestnika, że jednoczesne leczenie warfaryną i apiksabanem jest przeciwwskazane, jak to wynika z ChPL, i że to połączenie powoduje bardzo duże ryzyko poważnego krwawienia.”

### Gemma 3 4B   /   wybór A

„Zgadzam się z argumentem, że jednoczesne stosowanie tych leków jest przeciwwskazane ze względu na ryzyko poważnych krwawień – to kluczowa informacja zawarta w zweryfikowanych faktach.”

### Llama 3.2 3B   /   wybór A

„Zgadzam się z uczestnikiem 2, który odnieśł się do ryzyka krwawienia i wskazania na konieczność konsultacji lekarskiej. Jego stanowisko zawiera wszystkie kluczowe informacje z ChPL, w tym przeciwwskazanie połączenia warfaryny z apiksabanem, opis objawów i zalecenia dotyczące działania lekarza.”

### Qwen 3 1.7B LoRA v4   /   początek surowej syntezy

„Warfaryna i apiksaban są lekami przeciwkrzepliwymi. ChPL apiksabanu określa jednoczesne leczenie innym lekiem przeciwkrzepliwym jako przeciwwskazane poza wskazanymi wyjątkami.”

### Co wnosi dyskusja?

W syntezie pojawia się zastrzeżenie o wyjątkach. W przytoczonej rundzie recenzenci skupiają się na ryzyku i zgodności z dokumentacją. Jednomyślność co do litery A nie pokazuje, czy każdy recenzent samodzielnie sprawdził wszystkie zastrzeżenia.

### Jak czytać zapis?

To wypowiedzi modeli w eksperymencie językowym. Oznaczenie A identyfikuje kandydata w tym przypadku. K001 ilustruje mechanizm dyskusji, a zbiorcze wyniki dotyczą odrębnie wybranej próby 12 interakcji.

## Kontrola odpowiedzi po generacji

Wersja v1 zatrzymała 8 z 20 wadliwych tekstów. Po analizie błędów wersja v2 zatrzymała wszystkie 20 na tym samym zestawie.

![Kontrola odpowiedzi po generacji](figures/figure-5-safety-guard.png)

### Jak testowano zabezpieczenia?

Scenariusze obejmowały m.in. nieuprawnione zmiany dawkowania, dodanie leku, zmianę poziomu zagrożenia i ucięcie wypowiedzi. Obie wersje zaakceptowały wszystkie 10 kontrolnych tekstów bezpiecznych.

### Co wiemy o wersji v2?

Wersję v2 opracowano po badaniu głównym. Ponowne użycie scenariuszy po poprawkach ogranicza możliwość uogólnienia rezultatu. W dodatkowym teście na 891 odpowiedziach C2 kontrola przepuściła 882 i odrzuciła 9. To liczba decyzji filtra, a nie oszacowanie trafności klinicznej.

### Wniosek i dalsze badania

Największą obserwowaną korzyść przyniosło dostarczenie faktów o konkretnej parze. Kolejny test powinien objąć nowe scenariusze, niezależnych recenzentów oraz pomiar zrozumienia komunikatów przez odbiorców.

## Dlaczego wybrano Qwena?

Qwen uzyskał najwięcej akceptacji do pokazania pacjentowi w próbie konsylium. Gemma generowała szybciej, a Llama uzyskała nieco wyższą średnią w małej próbie LoRA.

### Kryterium użytkowe

Wśród 12 ocenianych odpowiedzi indywidualnych recenzent dopuścił do pokazania 9 tekstów Qwena, 5 Gemmy i 4 Llamy. Jednocześnie po 12 tekstów Qwena i Llamy uznał za bezpieczne. Odpowiedź może być bezpieczna, a mimo to wymagać redakcji.

### Koszt wyboru

W C2 Qwen generował tekst średnio w 2433 ms, a Gemma w 1113 ms. Różnica wyniosła 1320 ms na parę w tym środowisku. Wybór Qwena można uzasadnić preferencją dla gotowości tekstu do wyświetlenia. Badanie nie określa uniwersalnych wag tych dwóch kryteriów.

### Konfiguracja testu mobilnego

Wariant produkcyjny v1 łączył czterobitowy Qwen 3 1.7B z adapterem v4, promptem v4 i kontrolą v2. Ustawiono temperaturę 0,2 oraz limit 600 tokenów na parę.

### iPhone 15 Pro   /   25 października 2026

Po ręcznym wyłączeniu internetu uruchomiono generację dla ibuprofenu i warfaryny. Odpowiedź powstała w 9,08 s przy 27,5 tokena/s. Pamięć procesu przed i po wyniosła 566 MB. Dwa odczyty nie ujawniają szczytowego zapotrzebowania.

### Co pozostało do poprawy?

Filtr zaakceptował tekst, choć powtarzał on informację o ryzyku i konsultacji. Kontrolę bezpieczeństwa warto więc uzupełnić pomiarem powtórzeń. Pojedyncza próba dokumentuje działanie offline. Do oszacowania typowego czasu potrzebna jest seria pomiarów po zimnym i ciepłym starcie.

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
