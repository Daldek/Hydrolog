/**
 * Texts of a series file read in the browser (series-file.js): what keeps Hydrolog from
 * reading it, as its `input_file` reader would refuse it, with the data row a problem is in.
 */

export const seriesFile = {
  encoding: "Plik nie jest tekstem UTF-8: zapisz go jako UTF-8 (z BOM albo bez).",
  empty: "Plik jest pusty.",
  json: "Nieprawidłowy JSON: {message}",
  fieldLimit: "Komórka pliku CSV ma ponad {limit} znaków: czy cudzysłów nie jest niezamknięty?",
  noHeader: "Pierwszy wiersz pliku ma wartości zamiast nazw kolumn; dodaj wiersz z nazwami, bo te wartości przepadłyby.",
  thousands: "Kolumna „{column}” ma w liczbach i przecinki, i kropki, więc {value} w wierszu danych {row} może być zapisem z separatorem tysięcy. Zapisz liczby bez niego.",
  duplicateColumns: "Powtórzone nazwy kolumn: {columns}; nadaj kolumnom różne nazwy.",
  raggedRow: "Wiersz danych {row} ma {cells} komórek, a nagłówek {expected}.",
  emptyList: "Lista JSON jest pusta.",
  listShape: "Nieobsługiwana zawartość listy JSON: oczekiwano listy rekordów (obiektów) albo listy liczb.",
  shape:
    "Nieobsługiwana budowa pliku JSON: oczekiwano listy rekordów, obiektu kolumn równej długości, listy liczb albo szeregu hydrolog-series/1 (samego albo w przekazaniu nogat-handoff/1).",
  raggedColumns: "Kolumny pliku JSON mają różne długości.",
  handoffPayload: "Przekazanie niesie {carried}, a nie szereg stacji (hydrolog-series/1); sieć otwiera „Sieć i trasowanie”.",
  noSchema: "dane bez schematu",
  series: {
    shape: "Szereg musi być obiektem JSON.",
    step: "Pole „step” szeregu ma wartość {value}, a powinno „day” albo „year”.",
    unknown: "Szereg o kroku „{step}” ma nieznane pola: {fields}.",
    missing: "Szeregowi o kroku „{step}” brakuje pól: {fields}.",
    text: "Pole „{field}” szeregu musi być tekstem.",
    name: "Pole „name” szeregu musi być niepustym tekstem.",
    variable: "Zmienna szeregu {value} nie jest nazwą (litera, potem litery, cyfry lub _).",
    choice: "Pole „{field}” szeregu ma wartość {value}, a powinno jedną z: {choices}.",
    list: "Pole „{field}” szeregu musi być niepustą listą.",
    item: "Pole „{field}” szeregu: element {index} to {value}.",
    lengths: "Szereg ma {keys} {field} i {values} wartości: powinno być tyle samo.",
    duplicate: "Zmienna szeregu „{variable}” nazywa się jak jego kolumna „{key}”.",
  },
  required: "Plik ma kilka kolumn ({available}): wybierz kolumnę wartości.",
  missingColumn: "Plik nie ma kolumny „{column}”; jego kolumny: {available}.",
  ambiguousColumn: "Nazwa „{column}” pasuje do kilku kolumn: {matches}; wybierz pełną nazwę.",
  badNumber: "Wiersz danych {row}, kolumna „{column}”: {value} nie jest liczbą.",
  badDate: "Wiersz danych {row}, kolumna „{column}”: {value} nie jest datą RRRR-MM-DD.",
  datesNotIncreasing: "Wiersz danych {row}: data {value} nie jest późniejsza od {previous}; daty szeregu muszą ściśle rosnąć.",
  badYear: "Wiersz danych {row}, kolumna „{column}”: {value} nie jest rokiem (liczbą całkowitą).",
  yearsNotIncreasing: "Wiersz danych {row}: rok {value} nie jest późniejszy od {previous}; lata muszą ściśle rosnąć.",
  conflict: "Kolumna lat dotyczy wartości bez dat: szereg dobowy bierze lata z kolumny dat.",
  noRows: "Plik nie ma wierszy danych.",
  allMissing: "Wszystkie {count} wartości szeregu są puste: nie ma czego liczyć.",
};
