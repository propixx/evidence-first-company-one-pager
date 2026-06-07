# Short Write-Up

## Design choice

I built an evidence-first, non-generative baseline because the highest-risk failure
in a company one-pager is a fluent but unsupported claim. The system therefore
collects a deliberately small fact set and treats citations as required data, not
presentation metadata.

Identity resolution uses a supplied website first, then ranked Wikidata results,
then a DDGS search fallback. Ambiguous names stop and ask for the official URL.
After resolution, the pipeline retrieves structured Wikidata fields, a Wikipedia
summary, up to five relevant official-site pages, and recent news links.

## Evidence model

Each `Fact` stores its source IDs, confidence, verification status, category, and
any conflicting values. Each `SourceRecord` stores the URL, title, source class,
retrieval timestamp, publisher, and excerpt. A fact without a retained source is
dropped before profile generation.

Confidence is deterministic: regulator `0.95`, official `0.90`, Wikidata `0.80`,
Wikipedia `0.70`, and search/news snippets `0.40`. Agreement across independent
domains adds `0.05`. Conflicts are not silently averaged or overwritten; the
strongest source group wins display priority and all alternatives remain visible.

## Accuracy and unverifiable information

Extraction is intentionally conservative. Structured facts come from Wikidata.
Official-site extraction is limited to page descriptions, paragraph excerpts, and
offering page titles. Recent news is presented as linked headlines, not interpreted
as business facts.

Required fields that cannot be sourced are shown as:

> Not verifiable from available sources.

Coverage measures only six core fields: overview, founding date, headquarters,
industry, leadership, and website. It is an evidence completeness score, not a
claim that the company profile is objectively complete.

## Reproducibility

The network adapters are separated from the reconciliation core. Normal tests use
a checked-in fixture and require no internet. The suite also checks that every fact
has a known source, the PDF stays on one A4 page, and every source selected for the
PDF has a clickable URI annotation.

## Why no LLM

An LLM could improve prose and extraction coverage, but it would add cost,
non-determinism, and another path for unsupported synthesis. This version provides
a transparent baseline whose outputs are easy to audit. A future LLM could be added
only as a constrained extractor that returns source spans; the existing evidence
and citation gates would remain authoritative.

