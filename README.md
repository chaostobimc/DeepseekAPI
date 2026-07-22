# DeepseekAPI

Ein schlankes, selbst gehostetes **OpenAI-kompatibles API-Gateway** für DeepSeek. Es stellt genau eine leicht nutzbare Chat-API bereit, schützt sie mit eigenen lokalen API-Keys und kann zwei Backends verwenden:

1. **`deepseek` (empfohlen):** leitet Anfragen an die offizielle DeepSeek-API weiter. Stabil, schnell und für Produktion geeignet; hierfür ist ein DeepSeek-API-Key nötig.
2. **`g4f`:** Adapter für [`xtekky/deepseek4free`](https://github.com/xtekky/deepseek4free) bzw. das Paket `g4f`. Das erlaubt dessen verfügbare Provider und den Websuche-Modus. Es ist ein inoffizielles Backend: Provider können ausfallen, sich ändern oder Limits haben. Es gibt keine Garantie für Verfügbarkeit, Datenschutz oder gewerbliche Nutzung. Vor dem Einsatz unbedingt die Bedingungen des jeweiligen Providers prüfen.

> Dieses Projekt ist **kein** DeepSeek-Server und enthält kein Modell. Es ist ein Gateway: Der Schlüssel, den `generate-api-key.sh` erstellt, sichert *diese* API. Für das offizielle Backend wird zusätzlich `DEEPSEEK_API_KEY` auf dem Server benötigt und niemals an API-Clients ausgegeben.

## Funktionen

- Kompatibler Endpunkt: `POST /v1/chat/completions` (funktioniert mit OpenAI-SDKs, `curl`, Python, JavaScript usw.)
- Drei eindeutige Antwortmodi: `fast`, `think`, `web_search`
- Streaming über Server-Sent Events (`stream: true`)
- Lokale Bearer-Keys, deren **gesalzene SHA-256-Hashes** gespeichert werden
- Linux-Skript zur Key-Erzeugung, Docker und Docker Compose
- `/health` ohne Anmeldung für Load-Balancer; alle `/v1/*`-Endpunkte benötigen standardmäßig einen Key

## Voraussetzungen

- Linux (getesteter Weg), Python **3.10+** und `pip`, oder Docker mit Compose
- Für `BACKEND=deepseek`: ein API-Key von DeepSeek
- Für `BACKEND=g4f`: Internetzugang und das optionale Paket `g4f` (wird über `requirements.txt` installiert)

## Schnellstart unter Linux (Python)

```bash
git clone <URL-DIESES-REPOSITORIES> DeepseekAPI
cd DeepseekAPI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Nur für das offizielle, empfohlene DeepSeek-Backend:
export DEEPSEEK_API_KEY='dein-deepseek-server-key'
export BACKEND=deepseek

# Einen Client-Key erzeugen (nur einmal sichtbar):
chmod +x generate-api-key.sh
a=$(./generate-api-key.sh --name mein-client)
printf 'Client-Key: %s\n' "$a"

uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Die API ist nun unter `http://127.0.0.1:8000` erreichbar. Für Zugriff aus dem Netzwerk `--host 0.0.0.0` verwenden und eine Firewall/Reverse Proxy konfigurieren. Der erzeugte Schlüssel wird nur beim Erzeugen ausgegeben. Die Datei `data/api_keys.json` enthält absichtlich **nicht** den Klartext und ist in `.gitignore`.

### Key-Verwaltung

```bash
./generate-api-key.sh                    # Name „default“
./generate-api-key.sh --name produktiv   # nur ein Label zur Zuordnung
```

Jeder Aufruf fügt einen neuen Schlüssel zu `data/api_keys.json` hinzu. Zum Widerrufen den passenden Eintrag anhand von `name`/`created_at` aus dieser Datei entfernen und den Server neu starten. Die Datei muss vertraulich bleiben und hat auf Linux die Rechte `0600`. Einen verlorenen Klartext-Key kann man nicht wiederherstellen: neu erzeugen und den alten widerrufen.

## Docker / Compose

1. Umgebung anlegen (nicht committen):

   ```bash
   cat > .env <<'EOF'
   BACKEND=deepseek
   DEEPSEEK_API_KEY=dein-deepseek-server-key
   EOF
   ```

2. Image und Dienst starten:

   ```bash
   docker compose up -d --build
   ```

3. Einen Gateway-Key im laufenden Container erzeugen:

   ```bash
   docker compose exec deepseek-api ./generate-api-key.sh --name produktiv
   ```

   Den ausgegebenen Wert kopieren. `./data` ist als Volume eingebunden und überlebt ein Neuerstellen des Containers. Der Dienst lauscht auf Port `8000`; für öffentliche Systeme einen TLS-Reverse-Proxy davorschalten.

## Konfiguration

Alle Werte werden beim Prozessstart aus Umgebungsvariablen gelesen.

| Variable | Standard | Bedeutung |
|---|---|---|
| `BACKEND` | `deepseek` | `deepseek` für die offizielle API oder `g4f` für deepseek4free/g4f |
| `DEEPSEEK_API_KEY` | leer | Server-Schlüssel für offizielle DeepSeek-Anfragen; bei `deepseek` zwingend |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com/v1` | Basis-URL eines OpenAI-kompatiblen DeepSeek-Endpunkts, ohne abschließenden Slash |
| `API_KEYS_FILE` | `./data/api_keys.json` | Speicherort der Hashes lokaler Client-Keys |
| `REQUEST_TIMEOUT` | `120` | Timeout zum Upstream in Sekunden |
| `ALLOW_NO_AUTH` | `false` | Nur für lokale Tests: auf `true` setzen, um `/v1/*` ohne Key freizugeben. **Nie öffentlich verwenden.** |

Für g4f:

```bash
source .venv/bin/activate
export BACKEND=g4f
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`g4f` ist bereits als Abhängigkeit deklariert. Falls es bewusst ohne optionale Pakete installiert wurde: `pip install 'g4f>=0.5'`. Bei einem g4f-Fehler liefert das Gateway HTTP 502 mit einer gekürzten Fehlermeldung; einen anderen verfügbaren g4f-Provider/Modellnamen versuchen oder auf `deepseek` wechseln.

## API-Referenz

### Authentifizierung

Sende bei **jeder** `/v1`-Anfrage den durch das Skript erzeugten Key:

```http
Authorization: Bearer sk-dsapi-...
Content-Type: application/json
```

Fehlende oder falsche Keys liefern `401`. Der DeepSeek-Server-Key gehört nie in diesen Header.

### Status und Modelle

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/v1/models -H "Authorization: Bearer $a"
```

`/health` antwortet z. B. mit `{"status":"ok","backend":"deepseek"}`. `/v1/models` nennt die bekannten DeepSeek-Modell-IDs; beim g4f-Backend hängt die tatsächliche Verfügbarkeit vom gewählten Provider ab.

### Chat Completion

`POST /v1/chat/completions`

Pflichtfeld ist `messages`, eine Liste im OpenAI-Format. Die üblichen Felder `model`, `temperature`, `max_tokens`, `top_p`, `stop` und `stream` werden weitergegeben. Zusätzliche provider-spezifische Felder können unter `extra_body` übergeben werden.

| Feld | Typ / Standard | Wirkung |
|---|---|---|
| `model` | String, `deepseek-chat` | Modellname. Im `think`-Modus wird er absichtlich durch `deepseek-reasoner` ersetzt. |
| `messages` | Liste, Pflicht | Nachrichten wie `{"role":"user","content":"..."}` |
| `mode` | `fast` | `fast`, `think` oder `web_search` |
| `web_search` | Boolean, optional | Abwärtskompatibler Schalter; `true` hat Vorrang und entspricht `mode: "web_search"` |
| `stream` | Boolean, `false` | `true` sendet SSE-Chunks statt eines einzelnen JSON-Objekts |
| `extra_body` | Objekt, `{}` | Zusätzliche, backend-spezifische Optionen zum Upstream |

#### Moduswahl genau erklärt

- **`fast`**: Standard. Nutzt das gewählte Chat-Modell ohne erweitertes Reasoning. Beste Wahl für kurze, schnelle Antworten.
- **`think`**: Nur beim offiziellen Backend. Erzwingt `deepseek-reasoner`, damit das Reasoning-Modell genutzt wird. Dies kann langsamer sein und mehr Tokens verbrauchen. Bei g4f bleibt die Modellauswahl Provider-abhängig.
- **`web_search`**: Nur mit `BACKEND=g4f`. Übergibt `web_search: true` an g4f. Ob Quellen/Suche tatsächlich verfügbar sind, bestimmt der dort ausgewählte Provider. Beim offiziellen Backend gibt die API absichtlich `400` zurück statt stillschweigend eine ungesuchte Antwort zu liefern.

#### Einfache `curl`-Anfrage

```bash
curl -sS http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer $a" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "deepseek-chat",
    "mode": "fast",
    "messages": [{"role": "user", "content": "Erkläre Rekursion in zwei Sätzen."}],
    "temperature": 0.2
  }'
```

Die Antwort entspricht dem OpenAI-Schema; der Text steht in `choices[0].message.content`.

#### Reasoning und Websuche

```bash
# Reasoning (BACKEND=deepseek)
curl http://127.0.0.1:8000/v1/chat/completions \
 -H "Authorization: Bearer $a" -H 'Content-Type: application/json' \
 -d '{"mode":"think","messages":[{"role":"user","content":"Löse 17*23 und erkläre den Rechenweg."}]}'

# Websuche (Server muss BACKEND=g4f haben)
curl http://127.0.0.1:8000/v1/chat/completions \
 -H "Authorization: Bearer $a" -H 'Content-Type: application/json' \
 -d '{"mode":"web_search","messages":[{"role":"user","content":"Was sind aktuelle Nachrichten zu Python? Nenne Quellen."}]}'
```

#### Streaming

```bash
curl -N http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer $a" -H 'Content-Type: application/json' \
  -d '{"stream":true,"messages":[{"role":"user","content":"Schreibe ein Haiku über Linux."}]}'
```

Die Antwort besteht aus `data: ...`-SSE-Ereignissen und endet mit `data: [DONE]`. Bei der offiziellen API werden deren OpenAI-kompatible SSE-Zeilen durchgereicht.

## SDK-Beispiele

### Python (OpenAI SDK)

```bash
pip install openai
```

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key="sk-dsapi-DEIN-KEY")
answer = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "Hallo!"}],
    extra_body={"mode": "fast"},
)
print(answer.choices[0].message.content)
```

`mode` ist eine Erweiterung dieses Gateways; deshalb gehört es im offiziellen OpenAI-Python-SDK in `extra_body`.

### JavaScript / Node.js

```bash
npm install openai
```

```js
import OpenAI from "openai";
const client = new OpenAI({ baseURL: "http://127.0.0.1:8000/v1", apiKey: process.env.DEEPSEEK_GATEWAY_KEY });
const response = await client.chat.completions.create({
  model: "deepseek-chat",
  messages: [{ role: "user", content: "Hallo!" }],
  // SDK-spezifische zusätzliche Request-Felder:
  extra_body: { mode: "fast" }
});
console.log(response.choices[0].message.content);
```

## Betrieb und Sicherheit

- `data/api_keys.json`, `.env`, Logs mit Keys und `DEEPSEEK_API_KEY` niemals committen oder in Client-Code ausliefern.
- Ohne HTTPS nur auf `127.0.0.1` betreiben. Für Internetzugang: Caddy, Nginx oder Traefik mit TLS, Rate Limiting und Firewall verwenden.
- Jeder Gateway-Key hat aktuell denselben Serverzugriff. Für Nutzerquoten, Audit-Logs oder Rollen sollte ein API-Gateway davor geschaltet werden.
- Es gibt keine persistente Unterhaltung: bei jeder Anfrage den benötigten Verlauf in `messages` mitsenden.
- Upstream-Fehler werden als `502`, fehlende Serverkonfiguration als `503`, ungültige Modus/Backend-Kombinationen als `400` gemeldet.

## Entwicklung / Prüfung

```bash
python3 -m compileall app
./generate-api-key.sh --name smoke-test
# Server in einem Terminal starten, dann:
curl http://127.0.0.1:8000/health
```

Die lokale API-Authentifizierung und die HTTP-Weiterleitung sind absichtlich klein gehalten, damit der Ablauf nachvollziehbar bleibt. Beiträge sollten die OpenAI-Kompatibilität von `/v1/chat/completions` erhalten.
