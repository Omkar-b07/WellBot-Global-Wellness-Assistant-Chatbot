# WellBot : Global Wellness Assistant Chatbot

**V2.0** · Privacy-Focused Multilingual Wellness Assistant

![Python 3.13 for Flask, Rasa 3.6, React 19 and SQLite](docs/portfolio/stack.svg)

WellBot helps people ask wellness questions in English, Hindi and Hinglish. If someone asks about flu symptoms and follows up with “And its prevention?”, WellBot can carry the topic forward, change the kind of information it looks for and check whether the answer has been independently reviewed.

**Try it offline.** Extract the repository and open `frontend/public/tour/index.html` in a browser. The interactive tour replays nine recorded predictions. It needs no account, model or installation. **Live chat with your own questions requires [separately authorized private assets](docs/RIGHTS.md).**

[Demo](#interactive-demo) · [Architecture](#architecture) · [Results](#benchmark-results) · [Setup](#installation-and-setup) · [Privacy](#privacy-and-security) · [Credits](#team-and-acknowledgements)

![WellBot landing page on desktop](docs/portfolio/landing.png)

[Mobile landing page](docs/portfolio/mobile-home.png) · [Mobile replay](docs/portfolio/recruiter-mobile.png) · [Dark theme](docs/portfolio/recruiter-dark.png)

## Interactive demo

Choose a language and select **Next turn** twice. Compare the model’s prediction with the topic and category chosen by the application. Each recording follows the same three steps.

| Language | Ask about symptoms | Change the category | Change the topic |
|---|---|---|---|
| English | What are the signs of flu? | And its prevention? | What about a cold? |
| Hindi | फ्लू के लक्षण क्या हैं? | इससे कैसे बचें? | और जुकाम के लिए? |
| Hinglish | Flu ke symptoms batao | Isse kaise bachu? | Aur cold ke liye? |

The second question keeps *flu* and switches to *prevention*. The third keeps *prevention* and switches to *cold*. On the final Hindi turn, Rasa predicted `general_query`. The action still resolved the new subject using the previous turn.

![English follow-up with the recorded intent, confidence and resolved topic](docs/portfolio/recruiter-desktop.png)

The tour uses synthetic prompts, recorded model labels, rounded confidence scores, extracted text and the action server’s lookup decisions. A displayed 100% confidence can reflect rounding and does not guarantee correctness. The staff controls and review notices are simulations. The tour accepts no free text and contains no catalog answers, database rows or medical advice.

## Key features

- Ask in three language styles and choose English or Hindi replies independently.
- Continue a conversation, switch topics or start over. Ambiguous requests, unsupported topics and answers awaiting review receive different responses.
- Manage bilingual drafts, sources and revisions. A different staff member must review a version before it can be served.
- Keep conversation history optional. Users can export their data, clear conversations or delete their account.

## Architecture

The recording runs entirely in the browser. The live application runs the model and knowledge lookup on infrastructure controlled by the operator.

```mermaid
flowchart TB
  subgraph Demo["Offline tour"]
    Files["Local assets and recorded predictions"] --> Replay["Browser replay"]
  end
  subgraph Live["Private live application"]
    UI["React client"] -->|Authenticated request| API["Flask API"]
    API -->|Question and session context| NLP["Rasa DIET model"]
    NLP <--> State["In-memory tracker"]
    NLP --> Actions["Python actions"]
    Actions -.-> Index["Optional local vector index"]
    Actions -->|Topic and category| Catalog[("SQLite catalog")]
    Staff["Editor and independent reviewer"] -->|Versioned decisions| Catalog
    Catalog --> Gate["Review checks in actions and Flask"]
    Gate -->|Approved answer or status| UI
    API --> Records[("Accounts, event metadata and optional history")]
  end
```

| Layer | Technology and responsibility |
|---|---|
| Interface | React, Vite and Chart.js for chat, account controls and staff reporting |
| API and storage | Python, Flask, SQLAlchemy, Alembic and SQLite for access control, migrations and versioned knowledge |
| Language processing | Rasa, DIET and Rasa SDK actions for intent recognition, entity extraction and dialogue |
| Operations and tests | Docker Compose, Nginx, pytest, Node’s test runner and GitHub Actions |

### How a question becomes a reply

1. Flask checks the signed-in user and validates the request. It sends normalized text, a reply preference and an opaque session and conversation identifier to local Rasa.
2. The custom-trained V3 model predicts an intent and extracts spans such as “flu”. Python actions normalize spelling and aliases, then decide whether a recent topic or category still applies.
3. The action looks up the topic and category in SQLite. An optional local index can help retrieve candidates. If its encoder is missing, the primary Rasa route remains available.
4. The action checks review status. Flask checks the returned text and reviewer independence before releasing an answer. A successful match alone cannot authorize publication.

## Benchmark results

These historical measurements come from a private Docker preview with synthetic questions. Both runs used the same V3 model and scoring rules. The changes were in dialogue routing. The public fixtures and recorded tour cannot reproduce these results.

| Outcome | Earlier routing | Revised routing |
|---|---:|---:|
| Correct turns in four-turn conversations | 142/160 | **146/160** |
| Correct follow-ups | 103/120 | **107/120** |
| Conversations with every turn correct | 28/40 | **31/40** |
| Category switches | 34/45 | 38/45 |
| Topic switches | 26/28 | 26/28 |
| Expected clarifications | 23/24 | 23/24 |
| Correct catalog selections | 102/118 | 106/118 |
| Familiar questions used during development | 91/100 | 96/100 |
| Earlier frozen evaluation | 77/100 | 77/100 |

A separate set of 20 three-turn dialogues scored **57/60 turns, 37/40 follow-ups and 17/20 complete conversations**. Fourteen turns still failed in the four-turn set, including replies to clarifying questions and follow-ups with too little evidence. These scores measure routing and response selection. They cannot establish clinical accuracy or equal performance across languages.

<details>
<summary>Evaluation design and limitations</summary>

Each pass made 380 local requests. Two earlier sets each contained 90 single questions and ten pairs, with the setup turn excluded from each pair’s score. The 40 four-turn conversations included three concurrent accounts sharing a thread label and two expiry checks with 302-second waits. Topic and category subsets overlap.

Scoring required the exact localized preview answer and expected catalog key, or the expected type of system response. A normal-mode review notice cannot establish which answer would have been returned. Neither run selected an incorrect row on the four-turn set. Two wrong selections persisted on the earlier frozen set.

The developer-authored three-turn set was fixed before the routing change and evaluated once afterward. Scores were 18/18 English, 17/18 Hindi, 13/15 Hinglish and 9/9 mixed. These small internal samples cannot establish generalization or raw classifier F1. Original inputs and captures remain private.

</details>

### Response time

| Routing | Successful requests | Median | p95 | Requests/s |
|---|---:|---:|---:|---:|
| Earlier | 240/240 | 77.98 ms | 127.79 ms | 23.21 |
| Revised | 240/240 | 81.75 ms | 150.41 ms | 21.49 |

Latency rose and throughput fell in this comparison. Two earlier concurrent runs recorded failures near the 20-second inference deadline. The cause remains unconfirmed. These measurements do not establish production reliability.

<details>
<summary>Load test conditions</summary>

One Windows host ran Docker with 12 reported CPUs and about 3.7 GiB of memory. Two synchronized clients used a warm model service. The action worker reloaded between versions. Each version received 16 warm-up calls and three rounds of 80 measured calls, with a new thread per sequence and 60 each of symptom lookup, prevention, unsupported switch and reset.

Timing covered the HTTP POST through JSON decoding. Setup, warm-up, profile changes and idle waits were excluded. Median and nearest-rank p95 pooled successful requests. Measured round durations totaled 10.34 and 11.17 seconds. There were no retries, errors or timeouts in these matched runs. Inference, gateway and client deadlines were 20, 35 and 38 seconds. The short, fixed-order comparison cannot isolate the cause of timing differences.

</details>

## Installation and setup

Use Windows CMD from the extracted repository root. Choose the tour for a quick walkthrough or the developer setup to build and test the source.

### Run the recording

Keep all ten tour files together. With JavaScript enabled, open the recording directly.

```cmd
start "" "frontend\public\tour\index.html"
```

<details>
<summary>Optional local HTTP, Flask and Docker hosts</summary>

Choose one command at a time. Python’s static server needs only Python. Flask needs the developer environment below. Docker Desktop needs the pinned Nginx image locally or registry access during setup.

```cmd
python -m http.server 5050 --bind 127.0.0.1 --directory frontend/public/tour
```

```cmd
.venv\Scripts\python.exe -m flask --app backend/web_api/demo.py run --host 127.0.0.1 --port 5050 --no-reload --no-debugger
```

```cmd
docker compose -f compose.demo.yml up --build
```

Open `http://127.0.0.1:5050/` and stop with Ctrl+C. Flask also serves `/demo` and a health check. None of these hosts enable accounts or chat.

</details>

### Build and test the source

Use Python 3.13 for Flask, Node.js 22 and npm. Initial installation needs package registry access or a populated cache. Keep the legacy Rasa environment separate.

```cmd
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\web_api\requirements-dev.txt
npm.cmd --prefix frontend ci --no-audit --no-fund --ignore-scripts
.venv\Scripts\python.exe ops\test_public.py
node --test frontend/tests/*.test.js
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run build:demo
```

Install the frontend packages before running the Python tests. The [fixture runner](ops/test_public.py) copies Chart.js and an Inter font into a temporary test project alongside eight synthetic catalog entries, sample aliases and English and Hindi examples. Direct pytest execution bypasses that setup. The builds produce `frontend/dist` and `frontend/dist-demo`. Neither is required for the direct recording.

<details>
<summary>Try the account interface with an empty SQLite database</summary>

In a fresh disposable checkout, use a clean shell without database or application overrides. After building React, run the following commands.

```cmd
.venv\Scripts\python.exe -m flask --app backend/web_api/app.py db upgrade
.venv\Scripts\python.exe -m flask --app backend/web_api/app.py run --host 127.0.0.1 --port 5000 --no-reload --no-debugger
```

Open `http://127.0.0.1:5000/`. Use a synthetic account to explore registration, sign-in and profiles. The migration creates empty tables in `backend/web_api/project.db`. Missing CSV imports stop without adding rows. Without the workers and a populated catalog, `/ready` returns 503 and live chat is unavailable.

Flask serves the React build when present and otherwise uses fallback templates. The Vite development server proxies API traffic to Flask on loopback port 5000.

</details>

### Private live installation

The [full Compose configuration](docker-compose.yml) cannot build from this source edition alone. Authorized maintainers need the matching V3 archive, canonical aliases, bilingual catalog and private dashboard inputs listed in the [asset register](docs/RIGHTS.md). The optional encoder and index are separate. Never substitute test fixtures for live inputs.

<details>
<summary>Configuration and operator safeguards</summary>

Use a separate private checkout and verify the model against an independently trusted digest. The initialization job creates SQLite, keys and catalog data. Use new isolated volumes for testing. Back up and review migrations before connecting any existing database. Rasa mounts the trusted archive and uses a private tracker. Local and container endpoints use different hostnames.

| Setting | Purpose |
|---|---|
| `WELLBOT_DEMO_PORT` / `WELLBOT_PORT` | Loopback ports for the recording and private stack, defaulting to 5050 and 8088 |
| `WELLBOT_PREVIEW` | Off by default. Private development previews label unreviewed results and require synthetic input |
| `WELLBOT_SEMANTIC` / `WELLBOT_MEASURE_STARTUP` | Optional local retrieval and startup measurement, both off by default |
| `DATABASE_URL` / `WELLBOT_DB_PATH` | Web and action access to the same SQLite file |
| `WELLBOT_KEY_DIR` | Private key storage outside version control |

The [example environment](.env.example) contains switches only. Use `flask --app app create-admin` from the web service directory with its environment active. Create separate reviewer credentials. Never share accounts or expose the development preview publicly.

</details>

## Privacy and security

- **Recording.** Playback and theme choices stay in page memory. Local Chrome checks observed no outside page requests. Browser caches, extensions, screenshots and hosting logs can still retain information. Serve the tour on a separate origin without injected analytics.
- **Live processing.** The application uses local inference and retrieval, without external AI, embedding or translation APIs. The tracker scopes context to the login and conversation, expires it after five idle minutes and requests a purge on logout.
- **Stored data.** Accounts retain email, password hashes, preferences and access roles. Event identifiers, language, timing, outcomes and feedback ratings may be linked to an account. New usage events omit question text by default. Imported observation IDs are separate from account identities.
- **Optional history.** Users can choose 7 or 30 days of question and reply storage, subject to cleanup. Exports, backups, staff actions and historical records may outlast deletion. SQLite and JSON exports lack application-level encryption.
- **Operations.** Keep services on loopback, protect keys and preserve CSRF, rate limits, access checks and independent review. Setup uses package registries and the gateway may have outbound access. Offline tests cannot guarantee zero transfer, secure erasure or compliance. Read the [security guidance](docs/SECURITY.md) before operating an instance.

## Known limitations and future scope

All 91 original knowledge entries still require independent review. Normal operation withholds them. Use synthetic questions and accounts until rights, content and the operating environment have been reviewed. WellBot cannot diagnose conditions or replace professional care.

Priorities for future work are qualified bilingual content review, more independent tests of ambiguous follow-ups and mixed-language conversations, and repeatable load testing that isolates the source of timeouts.

## Team and acknowledgements

The Infosys Springboard internship team provided the official project title. Team A built the original Flask and Rasa chatbot, knowledge lookup, accounts, feedback, staff tools and Docker setup.

- **Mentor** — Dr. K. Santhiya
- **Team members** — Omkar Bondge, Kakarlapudi Deepika, Shaili Boddula and Nirmal Kumar

For V2.0, I extended the team’s work with a React interface, conversational routing, scoped context, opt-in history, independent content review and multilingual evaluation. V2.0 is a personal extension. No Infosys endorsement is implied.

The supplied [MIT license](LICENSE) names Omkar Bondge, 2025. Preserve the [third-party notices](frontend/public/tour/NOTICES.txt) with the tour. The [rights register](docs/RIGHTS.md) covers separate permissions for team contributions, screenshots, recordings, data and models.
