# Evidence-First Company One-Pager

A deterministic Python application that turns a company name and optional official
website into a cited one-page PDF, Markdown brief, and machine-readable evidence
file. It uses no LLM, no paid API, and never fills unsupported fields by inference.

## Why this approach

The assignment emphasizes sourcing, citations, accuracy, and honest uncertainty.
This implementation makes those constraints structural:

- every rendered fact must contain at least one retained `SourceRecord`;
- source quality determines confidence instead of model self-assessment;
- disagreeing values are surfaced as conflicts;
- missing values are rendered as `Not verifiable from available sources.`;
- the core pipeline is fixture-testable without network access.

## Architecture

```mermaid
flowchart LR
    A["Company name + optional URL"] --> B["Identity resolver"]
    B --> C["Wikidata"]
    B --> D["Wikipedia summary"]
    B --> E["Official-site crawler (max 5 pages)"]
    B --> F["DDGS recent news"]
    C --> G["Evidence records"]
    D --> G
    E --> G
    F --> G
    G --> H["Deduplicate + reconcile"]
    H --> I["Confidence + conflicts + coverage"]
    I --> J["One-page PDF"]
    I --> K["Markdown"]
    I --> L["JSON evidence ledger"]
```

The public entry point is:

```python
from evidence_onepager import generate_company_profile

profile = generate_company_profile("Microsoft", "https://www.microsoft.com/")
```

Core types are `CompanyProfile`, `Fact`, and `SourceRecord`.

## Setup

Python 3.11 or newer is required.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Run the Streamlit app:

```powershell
streamlit run app.py
```

Or use the CLI:

```powershell
evidence-onepager "Microsoft" --website https://www.microsoft.com/ --output-dir generated
```

## Outputs

- `PDF`: a compact A4 one-pager with clickable citation links.
- `Markdown`: the complete readable profile, including unsupported fields.
- `JSON`: every fact, source URL, excerpt, retrieval time, confidence, and status.

An offline, reproducible example is under `sample/`. Regenerate it with:

```powershell
python scripts/generate_sample.py
```

## Confidence policy

| Source class | Base confidence |
|---|---:|
| Regulator or filing | 0.95 |
| Official company site | 0.90 |
| Wikidata | 0.80 |
| Wikipedia | 0.70 |
| Search/news snippet | 0.40 |

Independent sources that agree add `0.05`, capped at `1.00`. When values disagree,
the value backed by the strongest source group is selected for display and the
alternative is retained in `conflict_values`.

## Tests

```powershell
pytest
```

The suite covers identity matching, URL safety, confidence calculation, source
deduplication, conflict detection, missing fields, offline integration, citation
invariants, PDF page count, and PDF link annotations.

For a network-dependent smoke check:

```powershell
evidence-onepager "Microsoft" --website https://www.microsoft.com/ --output-dir generated/live
```

## Safety and failure behavior

- Only public HTTP(S) targets are accepted; loopback and private IP literals are rejected.
- HTML downloads are capped at 2 MB with a 10-second timeout.
- The official-site crawler remains on the supplied domain and visits at most five relevant pages.
- Blocked pages, timeouts, absent fields, and unavailable search results become warnings.
- Ambiguous names stop with a request for the official URL.

See [WRITEUP.md](WRITEUP.md) for design reasoning and [LIMITATIONS.md](LIMITATIONS.md)
for explicit tradeoffs.

