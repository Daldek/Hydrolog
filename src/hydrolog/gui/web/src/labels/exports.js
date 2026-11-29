/**
 * Texts of the export panel (plan D14) and of the call shown under a result: CSV and JSON
 * written in the browser, PNG of the chart shown, the Markdown report, the command line,
 * Python and MCP.
 */

export const exportLabels = {
  title: "Eksport",
  csv: { format: "CSV", label: "Tabela", title: "Tabela wyniku jako CSV (przecinek, kropka dziesiętna, UTF-8)" },
  json: { format: "JSON", label: "Wynik", title: "Dokument wyniku hydrolog-result/1, jak go zwrócił Hydrolog" },
  png: { format: "PNG", label: "Wykres", title: "Wykres widoczny na ekranie jako obraz PNG" },
  report: { format: "MD", label: "Raport", title: "Raport obliczeniowy w Markdown (report generate)" },
  print: { format: "PDF", label: "Raport do druku", title: "Widok do druku na A4: wykresy, dane, wyniki, uwagi i wywołanie; PDF przez „Zapisz jako PDF” przeglądarki" },
  saved: "Zapisano {name}",
  pngFailed: "Nie udało się zapisać wykresu: {message}",
  call: {
    title: "Wywołanie",
    interfaces: "Interfejs",
    cli: "CLI",
    python: "Python",
    mcp: "MCP",
    copy: "Kopiuj wywołanie",
    pending: "Wywołanie pojawi się dla poprawnego formularza",
    failed: "Nie udało się ułożyć wywołania: {message}",
    tool: "narzędzie: {tool}",
  },
};
