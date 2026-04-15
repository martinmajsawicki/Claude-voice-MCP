# Jak działa ten asystent głosowy

Ten asystent to nie osobny chatbot, tylko warstwa głosowa do Claude Code. W praktyce oznacza to, że Claude dalej pracuje na projekcie tak jak zwykle: czyta pliki, analizuje kod, uruchamia komendy i proponuje zmiany. Różnica polega na tym, że zamiast pisać wyłącznie w terminalu, może też mówić na głos i słuchać użytkownika.

Całość działa w kilku prostych krokach. Najpierw uruchamiany jest lokalny proces nagrywający dźwięk z mikrofonu. Ten proces działa w Terminalu na macOS, bo właśnie tam system pozwala udzielić zgody na dostęp do mikrofonu. Następnie Claude dostaje do dyspozycji trzy narzędzia: może coś powiedzieć, może nasłuchiwać odpowiedzi albo może wykonać obie rzeczy w jednym kroku. Gdy użytkownik mówi, system wykrywa moment rozpoczęcia i zakończenia wypowiedzi, zamienia mowę na tekst i przekazuje ją do Claude. Gdy Claude odpowiada, odpowiedź jest odczytywana głosem.

Najważniejsze jest to, że rozpoznawanie mowy odbywa się lokalnie na komputerze, a nie przez zewnętrzny serwis audio. System korzysta z lokalnego modelu Whisper do transkrypcji i z systemowego syntezatora mowy macOS do odpowiedzi głosowych. Dzięki temu rozwiązanie jest szybsze, bardziej prywatne i nie wymaga dodatkowych usług do podstawowego działania.

Asystent nie jest tylko „czytnikiem odpowiedzi”. Potrafi działać w trakcie normalnej pracy nad projektem. Może na przykład przeczytać stan prac, streścić znaleziony problem, potwierdzić zapisanie pliku albo zapytać o zgodę na kolejny krok.

Od strony użytkownika największa korzyść jest prosta: mniej przełączania się między pisaniem, czytaniem i klikaniem. Można rozmawiać z asystentem podczas pracy, dopytać o stan projektu bez odrywania rąk od klawiatury, szybciej wracać do kontekstu i wygodniej przechodzić przez kolejne kroki zadania.

Ten styl pracy szczególnie dobrze sprawdza się wtedy, gdy jestem sam i chcę jednocześnie na coś patrzeć, coś czytać i coś podyktować. Głos nie zawsze przyspiesza każdy etap pracy. Czasem wręcz trochę zwalnia, ale daje większą płynność i wygodę. Tempo można też regulować, dobierając model do sytuacji. Jeśli zależy mi na szybkości, mogę rozmawiać z lżejszym modelem, na przykład Haiku. Jeśli ważniejsza jest jakość odpowiedzi, mogę wybrać cięższy model, na przykład Opus 4.6.

W praktyce to rozwiązanie łączy trzy rzeczy w jednym miejscu:

- głosowe wejście, czyli mówienie do asystenta,
- głosowe wyjście, czyli słyszalne odpowiedzi i status pracy,
- pełny dostęp Claude Code do narzędzi projektowych.

To sprawia, że nie jest to tylko „voice interface”, ale bardziej roboczy partner głosowy do pracy z kodem i plikami.

Oczywiście docelowo najlepszy byłby w pełni lokalny model rozmowny, ale na tym laptopie to jeszcze nie jest najbardziej praktyczna opcja. Na dziś sensowniej działa połączenie lokalnej warstwy głosowej z modelem uruchamianym zdalnie.
