# Performance and Validation

This project emphasizes speed, reliability, and correctness with measurable results and repeatable validation.

## Summary metrics
- Response time: 85%+ faster on average (13s+ → 0.8–2s)
- DNS pre-validation: instant failure (~3s) on non-existent domains
- Classification accuracy: ~90% on representative sets
- Quality checks: zero-word extractions rejected; content-type thresholds enforced
- Social/ecommerce reliability: enhanced fallbacks and error handling

## Testing strategy
- See docs/Testing.md for quick and comprehensive runners
- See tests/pressure/README.md for 1000+ URL pressure suite

## Production validation (overview)
Validated across technical docs, GitHub repos, YouTube transcripts, academic PDFs, e‑commerce, social media, and JS-heavy SPAs (via Playwright). Key scenarios include:
- Archive recovery for blocked/archived URLs
- Bot detection with quality‑based escalation (optional premium)
- Robust handling of request/timeout errors

## Recent TDD-driven improvements
- Configurable timeouts (global/extractor/premium)
- Parallel extractor execution with intelligent fallbacks
- Improved quality validation: eliminate silent successes with empty content
- Social: rate limiting and UA rotation
- E‑commerce: 403/429 handling and CAPTCHA recognition

For detailed historical result tables, see repository history or open an issue if you need a specific benchmark replicated.

