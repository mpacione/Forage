# Output

The extractor writes Markdown files with YAML frontmatter and a clean body.

## Markdown structure (example)

```markdown
---
url: https://example.com/article
scraped_at: '2024-01-15T10:30:45Z'
extraction_method: newspaper3k
methods_tried: [newspaper3k]
word_count: 1205
extraction_confidence: 0.95
content_type: news_article
status: success
response_time_ms: 432
---

# Article Title

Clean, structured content...
```

## File naming
- Format: {domain}_{timestamp}_{hash}.md
- Default location: ./output/ (configurable)

