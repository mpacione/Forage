# 🎯 Ultra-Pressure Testing Suite

**Production-ready stress testing for web-extractor with 1000+ real URLs + comprehensive functionality validation**

## 🚀 Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Quick validation (5 minutes)
python tests/pressure/run_pressure_tests.py smoke

# Comprehensive testing (20 minutes)  
python tests/pressure/run_pressure_tests.py standard --report html

# Ultimate stress test (80+ minutes) - ⭐ ENHANCED: Now includes functionality tests!
python tests/pressure/run_pressure_tests.py full --report html --concurrent 8

# Test individual functionality areas (optional - already included in full mode)
python tests/pressure/run_pressure_tests.py social-media        # 8 min
python tests/pressure/run_pressure_tests.py image-validation    # 12 min  
python tests/pressure/run_pressure_tests.py functionality       # 20 min (both combined)
```

## 📊 What Gets Tested

### **Real-World Content (750+ URLs)**
- **News Articles**: CNN, BBC, Reuters, TechCrunch, international sources
- **E-commerce**: Amazon, Apple Store, Best Buy, specialized retailers
- **YouTube Videos**: Music, educational, various lengths and languages
- **Technical Docs**: Python, React, Docker, Kubernetes, API documentation
- **PDF Documents**: arXiv papers, research, government whitepapers  
- **GitHub Repos**: Popular repositories, READMEs, documentation
- **JavaScript Apps**: Notion, Figma, Discord, modern SPAs
- **Social Media**: Twitter/X, Reddit, LinkedIn, community forums
- **Health/Medical**: Harvard Health, Mayo Clinic, authoritative medical sources

### **🎭 NEW: Social Media Preview Functionality (15 URLs)**
- **Rich Social Metadata**: OpenGraph, Twitter Cards, canonical URLs
- **News Platforms**: BBC Tech, TechCrunch, The Verge with full social tags
- **Blog Platforms**: Medium, Dev.to with featured images and metadata
- **Documentation**: MDN, Python docs with technical social metadata
- **GitHub**: VSCode, React repositories with badges and social integration
- **Wikipedia**: Articles with canonical URLs and basic social metadata
- **Success Criteria**: 60% social media coverage, 50% OG title detection

### **🖼️ NEW: Image URL Validation Functionality (14 URLs)**
- **Multi-Format Support**: JPEG, PNG, SVG, WebP, GIF validation
- **Diverse Hosting**: CDNs, GitHub, Wikipedia, news sites, e-commerce
- **Real Content**: Product images, article photos, diagrams, badges
- **Edge Cases**: Large images, redirects, modern formats (WebP, AVIF)
- **Performance Testing**: Validation time impact and success rates
- **Success Criteria**: 70% validation detection, 85% validation success

### **Chaos Engineering (200+ URLs)**
- **Network Failures**: DNS errors, connection timeouts, SSL issues
- **HTTP Error Codes**: 404, 403, 500, 429, 503 handling
- **Malformed URLs**: 2000+ character URLs, Unicode, encoding issues
- **Resource Stress**: Large content, memory pressure, parsing stress
- **International Content**: Multi-language, RTL text, special characters

## 📋 Test Modes

| Mode | Duration | URLs | Success Threshold | Purpose |
|------|----------|------|-------------------|---------|
| **smoke** | 5 min | ~150 | 75% | CI/CD validation, regression testing |
| **standard** | 20 min | ~500 | 65% | Pre-release QA, comprehensive validation |
| **full** | 80+ min | ~1230+ | 60% + functionality | **ENHANCED**: Ultimate stress test + functionality validation |
| **chaos** | 15 min | ~200 | 10% | Error handling, resilience testing |
| **🎭 social-media** | 8 min | ~15 | Custom | Social media preview functionality validation |
| **🖼️ image-validation** | 12 min | ~14 | Custom | Image URL validation functionality testing |
| **⚙️ functionality** | 20 min | ~29 | Custom | Combined social media + image validation testing |

## 📈 Sample Results

### Standard Pressure Testing
```
🎯 PRESSURE TEST RESULTS SUMMARY
================================================================================
📊 OVERALL RESULTS:
   • Test Mode: STANDARD
   • Total Tests: 487
   • Successful: 361 (74.2%)
   • Overall Status: 🟡 GOOD

📝 CONTENT TYPE BREAKDOWN:
   ✅ technical_docs        : 28/30 (93.3%)
   ✅ youtube_video         : 18/20 (90.0%)
   ✅ news_article          : 22/25 (88.0%)
   ⚠️ ecommerce             : 18/25 (72.0%)
   ❌ social_media          : 8/25 (32.0%)

📊 Performance: 4.5s avg, 247MB peak memory
🌐 Reports: Interactive HTML dashboard generated
```

### NEW: Enhanced Full Mode (Pressure + Functionality)
```
🚀 FULL MODE: Running comprehensive pressure testing + functionality validation...

📊 Phase 1: Traditional Pressure Testing (1000+ URLs)...
📊 Pressure Test Results: 789/1127 (70.0%) success rate

🎭 Phase 2: Social Media Functionality Tests...
📊 Social Media Analysis Results:
   • URLs with Social Media: 13/15 (86.7%)
   • OG Title Detection: 80.0%

🖼️ Phase 3: Image Validation Functionality Tests...  
📊 Image Validation Analysis:
   • Tests with Image Validation: 12/14 (85.7%)
   • Validation Success Rate: 91.9%

📈 Combined Success: Pressure Testing ✅ + Functionality ✅ = 🎉 OVERALL SUCCESS
🎉 PRESSURE TEST SUITE PASSED!
```

### NEW: Social Media Functionality Testing
```
🎭 SOCIAL MEDIA PREVIEW FUNCTIONALITY TESTING
================================================================================
📊 Social Media Analysis Results:
   • URLs with Social Media: 13/15 (86.7%)
   • Average Social Tags: 8.3
   • Average Completeness: 72.1%
   • OG Title Detection: 80.0%
   • OG Image Detection: 73.3%
   • Canonical URL Detection: 46.7%

✅ SOCIAL MEDIA FUNCTIONALITY TESTS PASSED!
```

### NEW: Image Validation Functionality Testing
```
🖼️ IMAGE URL VALIDATION FUNCTIONALITY TESTING
================================================================================
📊 Image Validation Analysis:
   • Tests with Image Validation: 12/14 (85.7%)
   • Average Validation Time Impact: +1247ms
   • Images Successfully Validated: 34
   • Image Validation Errors: 3
   • Validation Success Rate: 91.9%

✅ IMAGE VALIDATION FUNCTIONALITY TESTS PASSED!
```

## 🔧 Advanced Usage

### Core Testing
```bash
# Custom concurrent workers and timeout
python tests/pressure/run_pressure_tests.py full --concurrent 12 --timeout 60

# Focus testing on specific areas
python tests/pressure/run_pressure_tests.py content --types news_article,ecommerce

# Test with BrightData API
BRIGHTDATA_API_KEY="your_key" python tests/pressure/run_pressure_tests.py standard --api-key

# Test custom URLs
python tests/pressure/run_pressure_tests.py custom --urls "https://example1.com" "https://example2.com"

# Preview test scope without running
python tests/pressure/run_pressure_tests.py full --dry-run
```

### NEW: Functionality Testing
```bash
# Test social media preview extraction with detailed reports
python tests/pressure/run_pressure_tests.py social-media --report html --verbose

# Test image validation with custom timeout for slow validation
python tests/pressure/run_pressure_tests.py image-validation --timeout 60 --concurrent 2

# Combined functionality testing with comprehensive reporting
python tests/pressure/run_pressure_tests.py functionality --report all --concurrent 3

# Quick functionality validation for CI/CD
python tests/pressure/run_pressure_tests.py social-media --concurrent 1 --timeout 20
python tests/pressure/run_pressure_tests.py image-validation --concurrent 1 --timeout 30
```

## 📊 Report Formats

- **Console**: Real-time progress with color-coded results
- **HTML**: Interactive dashboard with charts and filtering  
- **JSON**: Machine-readable for CI/CD integration
- **Markdown**: Documentation-friendly summaries

## 📁 Output Locations

### **Report Files**
```
tests/pressure/reports/
├── pressure_test_report_YYYYMMDD_HHMMSS.html    # Interactive dashboard
├── pressure_test_report_YYYYMMDD_HHMMSS.json    # Machine readable data
└── pressure_test_report_YYYYMMDD_HHMMSS.md      # Documentation format
```

### **🆕 Individual Extracted Files** (NEW!)
All extracted markdown files are now saved for manual inspection:
```
tests/pressure/output/
└── run_YYYYMMDD_HHMMSS/           # Timestamped test run
    ├── news-article/              # Organized by content type  
    │   ├── cnn_tech_article.md
    │   ├── bbc_world_news.md
    │   └── techcrunch_startup.md
    ├── technical-docs/
    │   ├── python_asyncio_docs.md
    │   ├── react_documentation.md
    │   └── kubernetes_guide.md
    ├── github-repository/
    │   ├── vscode_readme.md
    │   └── react_repository.md
    ├── ecommerce/
    │   ├── amazon_product.md
    │   └── apple_store_item.md
    └── social-media/
        ├── reddit_programming.md
        └── twitter_thread.md
```

**Features:**
- ✅ **Organized by content type** for easy browsing
- ✅ **Persistent storage** - files remain after test completion  
- ✅ **Smart cleanup** - removes old test runs only when 2+ runs exist (preserves current results)
- ✅ **Full extraction results** - complete markdown with frontmatter
- ✅ **Social media metadata** - includes all OpenGraph and Twitter Card data
- ✅ **Image validation results** - shows validation status and errors

**📋 Cleanup Behavior**: 
- **First test run**: Creates `run_YYYYMMDD_HHMMSS/` directory, keeps all files
- **Second test run**: Creates new directory, keeps both runs  
- **Third+ test run**: Wipes all previous runs, starts fresh (prevents accumulation)
- **Manual preservation**: Copy `tests/pressure/output/run_YYYYMMDD_HHMMSS/` to another location if you want to keep specific results

## 🎯 Success Criteria

### Core Extraction
- **Functional**: All major content types extract successfully
- **Performance**: <15s average response time, <1GB memory usage
- **Quality**: High confidence scores, substantial word counts
- **Resilience**: Graceful error handling, no crashes on edge cases

### NEW: Social Media Preview Functionality
- **Coverage**: ≥60% of URLs should have social media metadata detected
- **Quality**: ≥50% should have OpenGraph titles, ≥40% should have OG images
- **Completeness**: Average social media completeness score ≥40%
- **Canonical URLs**: ≥30% should have canonical URL detection
- **Performance**: Social media extraction should add <2s per URL

### NEW: Image Validation Functionality  
- **Detection**: ≥70% of tests should detect image validation capability
- **Success Rate**: ≥85% of image validations should succeed
- **Performance**: Image validation should add <5s per URL on average
- **Reliability**: Graceful handling of dead images, redirects, and format errors
- **Format Support**: Validation of JPEG, PNG, SVG, WebP, and GIF formats

## 🔍 CI/CD Integration

### Standard CI/CD Pipeline
```yaml
# GitHub Actions example
- name: Smoke Test
  run: python tests/pressure/run_pressure_tests.py smoke --report json
  env:
    BRIGHTDATA_API_KEY: ${{ secrets.BRIGHTDATA_API_KEY }}

- name: Standard Pressure Test  
  run: python tests/pressure/run_pressure_tests.py standard --report json --concurrent 4
  env:
    BRIGHTDATA_API_KEY: ${{ secrets.BRIGHTDATA_API_KEY }}
```

### NEW: Functionality Validation Pipeline
```yaml
# Validate new functionality in CI/CD
- name: Social Media Functionality Test
  run: python tests/pressure/run_pressure_tests.py social-media --report json
  continue-on-error: false  # Fail build if social media functionality is broken

- name: Image Validation Functionality Test  
  run: python tests/pressure/run_pressure_tests.py image-validation --report json
  continue-on-error: false  # Fail build if image validation is broken

# Combined functionality gate for releases
- name: Complete Functionality Test
  run: python tests/pressure/run_pressure_tests.py functionality --report json
  if: github.ref == 'refs/heads/main' || github.event_name == 'release'
```

### Metrics Collection
```yaml
# Extract metrics for monitoring
- name: Parse Test Results
  run: |
    echo "Social Media Coverage: $(jq '.social_media_metrics.urls_with_social_media' test-results.json)"
    echo "Image Validation Rate: $(jq '.image_validation_metrics.successful_image_validation_rate' test-results.json)"
    echo "Overall Success Rate: $(jq '.summary.success_rate' test-results.json)"
```

## 🏗️ NEW: Enhanced Testing Architecture  

### Enhanced TestResult Metrics
The pressure test framework now tracks comprehensive metrics:

```python
# Social Media Preview Metrics
social_media_tags_found: int           # Number of social media tags detected
social_media_completeness: float       # Completeness percentage (0.0-1.0)
social_media_has_og_title: bool        # OpenGraph title detected
social_media_has_og_image: bool        # OpenGraph image detected  
social_media_has_canonical: bool       # Canonical URL detected

# Image Validation Metrics
image_validation_enabled: bool         # Image validation was attempted
validated_images_count: int           # Successfully validated images
image_validation_errors: int          # Image validation failures
```

### Specialized Test Suites
- **`tests/pressure/suites/test_social_media_functionality.py`**: 15 URLs focused on social metadata
- **`tests/pressure/suites/test_image_validation_functionality.py`**: 14 URLs focused on image validation
- **Enhanced parsing**: Extracts social media and image metrics from CLI output and markdown frontmatter
- **Custom success criteria**: Tailored thresholds for each functionality area

### Integration Points
- **CLI Integration**: New test modes integrate seamlessly with existing pressure test runner
- **Reporting**: All new metrics included in HTML, JSON, and console reports  
- **CI/CD Ready**: Separate functionality gates for build/release pipelines
- **Backward Compatible**: Existing pressure tests continue to work unchanged

---

## 📚 Quick Reference

| Command | Purpose | Duration |
|---------|---------|----------|
| `python tests/pressure/run_pressure_tests.py smoke` | Quick validation | 5 min |
| `python tests/pressure/run_pressure_tests.py social-media` | 🎭 Social media testing | 8 min |
| `python tests/pressure/run_pressure_tests.py image-validation` | 🖼️ Image validation testing | 12 min |
| `python tests/pressure/run_pressure_tests.py functionality` | ⚙️ Combined functionality | 20 min |
| `python tests/pressure/run_pressure_tests.py standard` | Comprehensive testing | 20 min |
| `python tests/pressure/run_pressure_tests.py full` | **ENHANCED**: Ultimate stress + functionality | 80+ min |

**Enhanced pressure testing for production-ready web content extraction with comprehensive functionality validation** 🚀