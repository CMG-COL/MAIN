---
catalog_version: "CGOS-CLASS-1.0"
document_id: "a0df0818-dd5f-4c04-b8b5-95a31b747f68"
document_revision: "1"
primary_content: "3.2-CONTEXT"
additional_file_topics: ["8.2-FAILURES", "9.2-EVIDENCE"]
primary_parent: "3-CONTEXT"
topic_codes: ["0.3-QUALITY", "3.2-CONTEXT", "6.3-DECISION", "8.2-FAILURES", "9.2-EVIDENCE"]
file_tags: ["hook", "load-proof", "load_marker"]
document_type: "manual"
document_status: "no status"
status: "DRAFT"
owner_authority: "none"
primary_level: "L2"
description_levels: ["L1", "L2", "L3"]
extent: "whole"
scope_sentence: "Betrieb, Installation und Tests des Stop-Hooks load_proof_guard v0.2 und der Vorschlag, load_marker in drei Kontextseiten sichtbar zu machen."
functional_scope:
  state: "assigned"
  primary: "CTR-5"
  secondary: []
element_scope:
  state: "not_applicable"
  primary: null
  covered: []
  reason: "Ein Hook ist im Katalog kein Elementtyp (nur plugin, scheduled, skill)."
creator:
  state: "known"
  value: "Claude"
  contributors: []
  chat_reference: "https://claude.ai/code/session_014JPHq5HfnZZV7yHvarZ6Qw"
instance_scope:
  state: "assigned"
  values: ["CMG2"]
  reason: "Die Installationsschritte gelten für CMG2; dort ist nichts installiert."
coverage_scan: "complete"
coverage:
  - code: "0.3-QUALITY"
    section_anchor: "4 Testergebnis"
    justification: "Testfälle und Ergebnis"
  - code: "3.2-CONTEXT"
    section_anchor: "1 Zweck"
    justification: "Laden der Kontextseiten in den Chat"
  - code: "6.3-DECISION"
    section_anchor: "5 Vorschlag: Marker in den drei Seiten sichtbar machen"
    justification: "Änderungsvorschlag Alt, Neu, Grund"
  - code: "8.2-FAILURES"
    section_anchor: "2 Verhalten"
    justification: "Verhalten bei fehlender Seite und Fehlern"
  - code: "9.2-EVIDENCE"
    section_anchor: "2 Verhalten"
    justification: "Belege und Log des Ladens"
body_sha256: "c82b0c88ded18ee3ef92d3e2eb8a5deb8a96ee77c581745c83b3af0fa4245c03"
classified_at: "2026-12-29"
classifier: "Claude"
synchronization:
  embedded_metadata: "written"
  matrix: "written"
  airtable: "not synchronized"
  finder: "not_applied"
---

# Ladenachweis-Wächter: Betriebsanleitung und Vorschlag zur Marker-Korrektur

**Stand 29.12.2026: v0.2, Kandidat. Der Hook ist nirgends installiert.** Er läuft erst, wenn Chris ihn freigibt und Kapitel 3 ausgeführt ist. Ein Merge dieses Pull Requests legt nur die Dateien ab und schaltet nichts ein.

## 1 Zweck

Chats melden am Ende oft „A1 About Me nicht gelesen · A2 Brand Voice nicht gelesen · A3 Working with me nicht gelesen“. Diese Meldung hat zwei mögliche Ursachen:

- **Seite nicht gelesen:** Der Inhalt fehlt im Chat. Der Chat muss die Seite lesen.
- **Seite gelesen, Marker fehlt:** Der Inhalt ist da, nur `load_marker` ist nicht sichtbar. Erneutes Lesen kostet Zeit und ist unnötig.

Der Hook prüft jede Antwort beim Stopp. Er unterscheidet die beiden Fälle nach Belegen, nicht nach dem Wortlaut der Meldung.

## 2 Verhalten

| Lage | Was der Hook tut | Eintrag im Log |
| --- | --- | --- |
| Zeile meldet kein Problem | nichts | keiner |
| Seite nicht gelesen | hält die Antwort an, nennt die Dateien und verlangt das Lesen | `block` |
| Seite gelesen, Marker fehlt | hält nicht an, meldet es einmal je Chat | `marker_missing` |
| Zweiter Stopp direkt nach der Aufforderung | hält nicht an, meldet „trotz Aufforderung nicht gelesen“ | `unresolved` |
| Seite wurde im Chat schon 2-mal angefordert | hält nicht mehr an, meldet die Grenze | `block_limit` |
| Datei fehlt auf dem Gerät | hält nicht an, meldet die fehlende Datei | `file_absent` |
| Log nicht schreibbar oder Fehler im Hook | hält nicht an | keiner |

Als Beleg für „gelesen“ zählt einer von zwei Nachweisen:

1. `~/.cgos/logs/instructions_loaded.jsonl` nennt die Datei für diesen Chat. Das vorhandene Skript `log_event.py` schreibt dieses Log.
2. Ein Werkzeug-Ergebnis im Hauptchat enthält Titel und letzte Zeile der Seite. Ergebnisse vor der letzten Komprimierung und aus Subagenten zählen nicht.

Der Hook schreibt nur in `~/.cgos/logs/load_proof.jsonl`. Er ändert keine Seite und keine Einstellung.

## 3 Installation nach der Freigabe

Voraussetzung ist der vorhandene InstructionsLoaded-Hook mit `log_event.py`. Er stand am 11.12.2026 in den Einstellungen von CMG2. Ohne ihn fehlt Nachweis 1, und importierte Seiten gelten fälschlich als nicht gelesen.

1. Kandidat im Register INSTRUCTION RELEASE CANDIDATES eintragen (GI 9.1).
2. `load_proof_guard.py` nach `~/.cgos/hooks/load_proof_guard.py` kopieren.
3. In `~/.claude/settings.json` unter `hooks` diesen Eintrag ergänzen. Ein vorhandener Eintrag `Stop` bleibt stehen, das neue Element kommt in seine Liste.

   ```json
   "Stop": [
     {
       "hooks": [
         {
           "type": "command",
           "command": "python3 \"$HOME/.cgos/hooks/load_proof_guard.py\"",
           "timeout": 10
         }
       ]
     }
   ]
   ```

4. Beide Dateien zurücklesen und mit diesem Stand vergleichen.
5. Neuen Chat öffnen, eine kurze Frage stellen und die letzte Zeile sowie `load_proof.jsonl` prüfen.
6. Ergebnis eintragen. Erst danach gilt der Hook als DEPLOYED.

**Abschalten:** den Eintrag aus `settings.json` nehmen. Das Skript kann liegen bleiben.

## 4 Testergebnis

20 von 20 Tests bestanden am 29.12.2026 mit Python 3.13. Aufruf im Hauptordner des Repositorys:

```bash
python3 -m unittest discover -s cgos-hooks/load-proof-guard/tests
```

| Testfall | Ergebnis |
| --- | --- |
| gelesen | keine Reaktion |
| nicht gelesen | Aufforderung mit Dateinamen |
| Marker fehlt | keine Aufforderung, eine Meldung je Chat |
| wiederholter Stopp | keine Schleife |

Der Vergleich mit v0.1 zeigt den behobenen Fehler. Auf die echte Zeile „GI-23.0 · A1, A2, A3: gelesen, load_marker fehlt in den Dateien“ verlangte v0.1 erneutes Lesen. v0.2 tut das nicht.

**Nicht getestet:**

- ein echter Stopp in Claude Code, weil Claude Code im Testcontainer nicht angemeldet war,
- Python von macOS,
- Cowork.

Nachweis 2 lief nur mit nachgebauten Chat-Einträgen im dokumentierten Format. Das Format des InstructionsLoaded-Ereignisses ist mit Claude Code 2.1.358 gemessen.

## 5 Vorschlag: Marker in den drei Seiten sichtbar machen

**Status: VORSCHLAG. Die drei Seiten sind unverändert.** Sie stehen unter Schutz, nur Chris gibt eine Änderung frei (GI 9.1).

**Ursache:** `load_marker` steht nur im YAML-Kopf. Beim `@import` aus `CLAUDE.md` entfernt Claude Code diesen Kopf. Der Chat bekommt den Inhalt, aber keinen Marker. Ein HTML-Kommentar hilft nicht, weil er ebenfalls entfernt wird.

| Seite | Alt | Neu | Grund |
| --- | --- | --- | --- |
| `ABOUT-ME.md` | `load_marker` nur im YAML-Kopf | zusätzlich unter dem Titel die Textzeile `Load marker: A1` | Text im Dokument bleibt beim Import erhalten |
| `BRAND-VOICE.md` | `load_marker` nur im YAML-Kopf | zusätzlich unter dem Titel die Textzeile `Load marker: A2` | wie oben |
| `WORKING-WITH-ME.md` | `load_marker` nur im YAML-Kopf | zusätzlich unter dem Titel die Textzeile `Load marker: A3` | wie oben |

Der YAML-Schlüssel bleibt stehen, bestehende Leser funktionieren weiter. Die Änderung entsteht als neue Version im Vault. Danach werden die Kopien in `~/.cgos/instructions/` ersetzt und zurückgelesen.

Beide Teile wirken getrennt. Die Marker-Korrektur beseitigt die häufige Falschmeldung. Der Hook sichert den Fall ab, dass eine Seite wirklich fehlt.

## 6 Grenzen

- Der Hook wirkt nur dort, wo Claude Code die Datei `~/.claude/settings.json` liest. Chats auf claude.ai erreicht er nicht.
- Er reagiert auf die Ladenachweis-Zeile. Fehlt die Zeile ganz, bleibt er still.
- Er belegt, dass eine Seite im Chat angekommen ist. Er belegt nicht, dass der Chat sie befolgt.

## 7 Herkunft und Quellen

Das Skript wurde nicht neu erfunden. Grundlage ist v0.1 aus dem Drive-Ordner `Agent_Settings`; die Datei dort ist unverändert.

| Quelle | Lesetiefe |
| --- | --- |
| Skript v0.1 (Drive `1QE18eKmaXS2QIghlVEu5ByVR-zcUO9vz`) | vollständig |
| Konzept v0.1 (Drive `1xN4dK90xsXGOkiS4ETsdEdIrY8PJxlO5`) | vollständig |
| About Me, Brand Voice, Working with me | vollständig |
| MDHEADS-Chatregeln v1, Status DRAFT | vollständig |
| Werteliste CGOS-CLASS-1.0 (Airtable) | vollständig |
| Claude-Code-Dokumentation zu Hooks und Import (über Context7) | Auszüge |
| Chats vom Dezember 2026 mit echten Ladenachweis-Zeilen | Auszüge |

Genutzt wurden die Skills `plugin-dev:hook-development` und `cg-modelrouter` sowie die Konnektoren Google Drive, Airtable und Context7.

<!-- CGOS_CLASSIFICATION_MATRIX_START -->
## Klassifikationsmatrix

- [x] 0-PURPOSE
  - [ ] 0.1-PURPOSE
  - [ ] 0.2-USECASE
  - [x] 0.3-QUALITY
- [ ] 1-ARCH
  - [ ] 1.1-TAXONOMY
  - [ ] 1.2-LAYERS
  - [ ] 1.3-DEPENDS
  - [ ] 1.4-STACK
  - [ ] 1.5-INSTANCE
- [ ] 2-USER
  - [ ] 2.1-DOMAINS
  - [ ] 2.2-DOMAINOP
  - [ ] 2.3-USERFLOW
- [x] 3-CONTEXT
  - [ ] 3.1-RECORDS
  - [x] 3.2-CONTEXT
  - [ ] 3.3-MEMORY
  - [ ] 3.4-KNOWLEDG
- [ ] 4-FILES
  - [ ] 4.1-STORAGE
  - [ ] 4.2-NAMING
  - [ ] 4.3-VERSIONS
- [ ] 5-CONTROL
  - [ ] 5.1-PRIVACY
  - [ ] 5.2-IDENTITY
  - [ ] 5.3-ACCESS
  - [ ] 5.4-GATES
- [x] 6-BUILD
  - [ ] 6.1-BUILD
  - [ ] 6.2-PACKAGES
  - [x] 6.3-DECISION
- [ ] 7-AGENTS
  - [ ] 7.1-AGENTS
  - [ ] 7.2-TOOLS
  - [ ] 7.3-HANDOFF
  - [ ] 7.4-MODELS
  - [ ] 7.5-SUPERVIS
- [x] 8-OPERATE
  - [ ] 8.1-ROUTINES
  - [x] 8.2-FAILURES
  - [ ] 8.3-RECOVERY
- [x] 9-ASSURE
  - [ ] 9.1-STATUS
  - [x] 9.2-EVIDENCE
  - [ ] 9.3-FINDINGS
  - [ ] 9.4-DRIFT
<!-- CGOS_CLASSIFICATION_MATRIX_END -->
