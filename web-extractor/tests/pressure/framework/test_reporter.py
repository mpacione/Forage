"""Test reporter for generating comprehensive pressure test reports."""

import json
import time
from typing import Dict, List, Any, Optional
from pathlib import Path
from dataclasses import asdict
import statistics

from .test_config import PressureTestConfig, ReportFormat


class PressureTestReporter:
    """Generates comprehensive reports from pressure test results."""
    
    def __init__(self, config: PressureTestConfig):
        self.config = config
    
    async def generate_reports(self, results: List[Any], summary: Dict[str, Any]) -> None:
        """Generate all configured report formats."""
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        
        for report_format in self.config.report_formats:
            if report_format == ReportFormat.CONSOLE:
                await self._generate_console_report(results, summary)
            elif report_format == ReportFormat.JSON:
                await self._generate_json_report(results, summary, timestamp)
            elif report_format == ReportFormat.HTML:
                await self._generate_html_report(results, summary, timestamp)
            elif report_format == ReportFormat.MARKDOWN:
                await self._generate_markdown_report(results, summary, timestamp)
    
    async def _generate_console_report(self, results: List[Any], summary: Dict[str, Any]) -> None:
        """Generate colorful console report."""
        print("\n" + "="*80)
        print("🎯 PRESSURE TEST RESULTS SUMMARY")
        print("="*80)
        
        # Overall statistics
        overall = summary["summary"]
        print(f"\n📊 OVERALL RESULTS:")
        print(f"   • Test Mode: {overall['test_mode'].upper()}")
        print(f"   • Total Tests: {overall['total_tests']}")
        print(f"   • Successful: {overall['successful_tests']} ({overall['success_rate']:.1%})")
        print(f"   • Failed: {overall['failed_tests']}")
        print(f"   • Total Time: {overall['total_execution_time_seconds']:.1f}s")
        print(f"   • Average Time: {overall['average_test_time_ms']:.0f}ms per test")
        
        # Success rate indicator
        success_rate = overall['success_rate']
        if success_rate >= 0.90:
            indicator = "🟢 EXCELLENT"
        elif success_rate >= 0.75:
            indicator = "🟡 GOOD" 
        elif success_rate >= 0.50:
            indicator = "🟠 CONCERNING"
        else:
            indicator = "🔴 CRITICAL"
        print(f"   • Overall Status: {indicator}")
        
        # Quality metrics
        quality = summary["quality_metrics"]
        print(f"\n📈 QUALITY METRICS:")
        print(f"   • Average Word Count: {quality['average_word_count']:.0f}")
        print(f"   • Average Confidence: {quality['average_confidence']:.1%}")
        print(f"   • Met Word Threshold: {quality['urls_meeting_word_threshold']}/{overall['total_tests']}")
        print(f"   • Met Confidence Threshold: {quality['urls_meeting_confidence_threshold']}/{overall['total_tests']}")
        
        # Performance metrics
        perf = summary["performance_metrics"]
        print(f"\n⚡ PERFORMANCE METRICS:")
        print(f"   • Peak Memory Usage: {perf['peak_memory_usage_mb']:.1f} MB")
        print(f"   • Average CPU Usage: {perf['average_cpu_usage_percent']:.1f}%")
        if perf['system_peak_memory_mb'] > 0:
            print(f"   • System Peak Memory: {perf['system_peak_memory_mb']:.1f} MB")
        if perf['system_avg_cpu_percent'] > 0:
            print(f"   • System Average CPU: {perf['system_avg_cpu_percent']:.1f}%")
        
        # Content type breakdown
        print(f"\n📝 CONTENT TYPE BREAKDOWN:")
        content_types = summary["content_type_breakdown"]
        for content_type, stats in sorted(content_types.items(), key=lambda x: x[1]['success_rate'], reverse=True):
            rate = stats['success_rate']
            icon = "✅" if rate >= 0.8 else "⚠️" if rate >= 0.5 else "❌"
            print(f"   {icon} {content_type.ljust(20)}: {stats['successful']}/{stats['total']} ({rate:.1%})")
        
        # Difficulty breakdown
        print(f"\n🎯 DIFFICULTY BREAKDOWN:")
        difficulties = summary["difficulty_breakdown"]
        for difficulty, stats in sorted(difficulties.items()):
            rate = stats['success_rate']
            icon = "✅" if rate >= 0.7 else "⚠️" if rate >= 0.4 else "❌"
            print(f"   {icon} {difficulty.ljust(10)}: {stats['successful']}/{stats['total']} ({rate:.1%})")
        
        # Top errors
        if summary["error_analysis"]:
            print(f"\n🚨 TOP ERROR TYPES:")
            for error, count in list(summary["error_analysis"].items())[:5]:
                print(f"   • ({count}x) {error}")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        if success_rate < 0.75:
            print("   ⚠️  Success rate below 75% - investigate failing content types")
        if quality['average_confidence'] < 0.60:
            print("   ⚠️  Average confidence below 60% - check extraction quality")
        if perf['peak_memory_usage_mb'] > 500:
            print("   ⚠️  High memory usage detected - monitor for memory leaks")
        if len(summary["error_analysis"]) > 10:
            print("   ⚠️  Many different error types - review error handling")
        
        print("\n" + "="*80)
    
    async def _generate_json_report(self, results: List[Any], summary: Dict[str, Any], timestamp: str) -> None:
        """Generate detailed JSON report."""
        report_path = self.config.report_output_dir / f"pressure_test_results_{timestamp}.json"
        
        # Convert results to serializable format
        serializable_results = []
        for result in results:
            result_dict = asdict(result)
            # Convert Path objects to strings
            if result_dict.get('file_path'):
                result_dict['file_path'] = str(result_dict['file_path'])
            # Convert URLTestCase to dict
            if 'url_case' in result_dict and hasattr(result_dict['url_case'], '__dataclass_fields__'):
                result_dict['url_case'] = asdict(result_dict['url_case'])
            # Convert enum content_type to string value
            if 'url_case' in result_dict and 'content_type' in result_dict['url_case']:
                if hasattr(result_dict['url_case']['content_type'], 'value'):
                    result_dict['url_case']['content_type'] = result_dict['url_case']['content_type'].value
            serializable_results.append(result_dict)
        
        report_data = {
            "metadata": {
                "generated_at": timestamp,
                "test_mode": self.config.test_mode.value,
                "test_config": asdict(self.config),
            },
            "summary": summary,
            "detailed_results": serializable_results,
        }
        
        # Clean up non-serializable objects in config
        if 'test_config' in report_data['metadata']:
            config_dict = report_data['metadata']['test_config']
            for key, value in config_dict.items():
                if isinstance(value, Path):
                    config_dict[key] = str(value)
                elif isinstance(value, set):
                    config_dict[key] = list(value)
        
        with open(report_path, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)
        
        print(f"📄 JSON report saved: {report_path}")
    
    async def _generate_html_report(self, results: List[Any], summary: Dict[str, Any], timestamp: str) -> None:
        """Generate interactive HTML report."""
        report_path = self.config.report_output_dir / f"pressure_test_report_{timestamp}.html"
        
        # Calculate additional statistics
        success_results = [r for r in results if r.success]
        failed_results = [r for r in results if not r.success]
        
        execution_times = [r.execution_time_ms for r in results if r.execution_time_ms > 0]
        time_percentiles = {}
        if execution_times:
            time_percentiles = {
                "p50": statistics.median(execution_times),
                "p90": statistics.quantiles(execution_times, n=10)[8] if len(execution_times) > 10 else max(execution_times),
                "p99": statistics.quantiles(execution_times, n=100)[98] if len(execution_times) > 100 else max(execution_times),
            }
        
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Pressure Test Report - {timestamp}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        h1, h2, h3 {{ color: #333; }}
        .summary-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin: 20px 0; }}
        .summary-card {{ background: #f8f9fa; padding: 20px; border-radius: 8px; border-left: 4px solid #007bff; }}
        .summary-card.success {{ border-left-color: #28a745; }}
        .summary-card.warning {{ border-left-color: #ffc107; }}
        .summary-card.danger {{ border-left-color: #dc3545; }}
        .metric {{ font-size: 2em; font-weight: bold; color: #007bff; }}
        .metric.success {{ color: #28a745; }}
        .metric.warning {{ color: #ffc107; }}
        .metric.danger {{ color: #dc3545; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background-color: #f8f9fa; font-weight: 600; }}
        tr:hover {{ background-color: #f8f9fa; }}
        .status-success {{ color: #28a745; font-weight: bold; }}
        .status-failure {{ color: #dc3545; font-weight: bold; }}
        .progress-bar {{ background: #e9ecef; border-radius: 4px; height: 8px; overflow: hidden; }}
        .progress-fill {{ height: 100%; background: #28a745; transition: width 0.3s ease; }}
        .error-list {{ background: #f8f9fa; padding: 15px; border-radius: 4px; margin: 10px 0; }}
        .chart-container {{ margin: 20px 0; padding: 20px; background: #f8f9fa; border-radius: 8px; }}
        .filter-controls {{ margin: 20px 0; padding: 15px; background: #e9ecef; border-radius: 4px; }}
        .filter-controls input, .filter-controls select {{ margin: 0 10px; padding: 5px; }}
        .hidden {{ display: none; }}
    </style>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
</head>
<body>
    <div class="container">
        <h1>🎯 Pressure Test Report</h1>
        <p><strong>Generated:</strong> {timestamp} | <strong>Test Mode:</strong> {summary['summary']['test_mode'].upper()}</p>
        
        <div class="summary-grid">
            <div class="summary-card {'success' if summary['summary']['success_rate'] >= 0.8 else 'warning' if summary['summary']['success_rate'] >= 0.5 else 'danger'}">
                <h3>Success Rate</h3>
                <div class="metric {'success' if summary['summary']['success_rate'] >= 0.8 else 'warning' if summary['summary']['success_rate'] >= 0.5 else 'danger'}">{summary['summary']['success_rate']:.1%}</div>
                <p>{summary['summary']['successful_tests']} / {summary['summary']['total_tests']} tests passed</p>
            </div>
            
            <div class="summary-card">
                <h3>Average Performance</h3>
                <div class="metric">{summary['summary']['average_test_time_ms']:.0f}ms</div>
                <p>Per test execution time</p>
            </div>
            
            <div class="summary-card">
                <h3>Quality Score</h3>
                <div class="metric {'success' if summary['quality_metrics']['average_confidence'] >= 0.7 else 'warning' if summary['quality_metrics']['average_confidence'] >= 0.5 else 'danger'}">{summary['quality_metrics']['average_confidence']:.1%}</div>
                <p>Average extraction confidence</p>
            </div>
            
            <div class="summary-card">
                <h3>Resource Usage</h3>
                <div class="metric {'warning' if summary['performance_metrics']['peak_memory_usage_mb'] > 500 else 'success'}">{summary['performance_metrics']['peak_memory_usage_mb']:.0f}MB</div>
                <p>Peak memory consumption</p>
            </div>
        </div>
        
        <h2>📊 Content Type Performance</h2>
        <table>
            <thead>
                <tr>
                    <th>Content Type</th>
                    <th>Tests</th>
                    <th>Success Rate</th>
                    <th>Progress</th>
                </tr>
            </thead>
            <tbody>
"""
        
        # Add content type rows
        for content_type, stats in sorted(summary["content_type_breakdown"].items(), key=lambda x: x[1]['success_rate'], reverse=True):
            success_rate = stats['success_rate']
            status_class = 'status-success' if success_rate >= 0.8 else 'status-failure'
            html_content += f"""
                <tr>
                    <td>{content_type.replace('_', ' ').title()}</td>
                    <td>{stats['successful']} / {stats['total']}</td>
                    <td class="{status_class}">{success_rate:.1%}</td>
                    <td>
                        <div class="progress-bar">
                            <div class="progress-fill" style="width: {success_rate * 100}%"></div>
                        </div>
                    </td>
                </tr>
"""
        
        html_content += """
            </tbody>
        </table>
        
        <h2>🎯 Difficulty Analysis</h2>
        <table>
            <thead>
                <tr>
                    <th>Difficulty</th>
                    <th>Tests</th>
                    <th>Success Rate</th>
                    <th>Progress</th>
                </tr>
            </thead>
            <tbody>
"""
        
        # Add difficulty rows
        for difficulty, stats in sorted(summary["difficulty_breakdown"].items()):
            success_rate = stats['success_rate']
            status_class = 'status-success' if success_rate >= 0.7 else 'status-failure'
            html_content += f"""
                <tr>
                    <td>{difficulty.title()}</td>
                    <td>{stats['successful']} / {stats['total']}</td>
                    <td class="{status_class}">{success_rate:.1%}</td>
                    <td>
                        <div class="progress-bar">
                            <div class="progress-fill" style="width: {success_rate * 100}%"></div>
                        </div>
                    </td>
                </tr>
"""
        
        html_content += """
            </tbody>
        </table>
"""
        
        # Add performance charts if we have data
        if time_percentiles:
            html_content += f"""
        <h2>⚡ Performance Distribution</h2>
        <div class="chart-container">
            <canvas id="performanceChart" width="400" height="200"></canvas>
        </div>
        
        <script>
        const ctx = document.getElementById('performanceChart').getContext('2d');
        new Chart(ctx, {{
            type: 'bar',
            data: {{
                labels: ['P50 (Median)', 'P90', 'P99'],
                datasets: [{{
                    label: 'Response Time (ms)',
                    data: [{time_percentiles['p50']:.0f}, {time_percentiles['p90']:.0f}, {time_percentiles['p99']:.0f}],
                    backgroundColor: ['#28a745', '#ffc107', '#dc3545'],
                    borderColor: ['#1e7e34', '#d39e00', '#c82333'],
                    borderWidth: 1
                }}]
            }},
            options: {{
                scales: {{
                    y: {{
                        beginAtZero: true,
                        title: {{
                            display: true,
                            text: 'Time (ms)'
                        }}
                    }}
                }},
                plugins: {{
                    title: {{
                        display: true,
                        text: 'Response Time Percentiles'
                    }}
                }}
            }}
        }});
        </script>
"""
        
        # Add error analysis
        if summary["error_analysis"]:
            html_content += """
        <h2>🚨 Error Analysis</h2>
        <div class="error-list">
"""
            for error, count in list(summary["error_analysis"].items())[:10]:
                html_content += f"<p><strong>({count}x)</strong> {error}</p>\n"
            
            html_content += """
        </div>
"""
        
        # Add detailed results table (first 100 results to avoid huge pages)
        html_content += f"""
        <h2>📋 Detailed Results</h2>
        <div class="filter-controls">
            <input type="text" id="urlFilter" placeholder="Filter by URL..." />
            <select id="statusFilter">
                <option value="">All Statuses</option>
                <option value="success">Success Only</option>
                <option value="failure">Failures Only</option>
            </select>
            <select id="contentTypeFilter">
                <option value="">All Content Types</option>
"""
        
        # Add content type options
        for content_type in set(r.url_case.content_type.value for r in results):
            html_content += f'<option value="{content_type}">{content_type.replace("_", " ").title()}</option>\n'
        
        html_content += """
            </select>
        </div>
        
        <table id="resultsTable">
            <thead>
                <tr>
                    <th>URL</th>
                    <th>Content Type</th>
                    <th>Status</th>
                    <th>Time (ms)</th>
                    <th>Words</th>
                    <th>Confidence</th>
                    <th>Method</th>
                </tr>
            </thead>
            <tbody>
"""
        
        # Add detailed result rows (limit to first 200 to avoid huge HTML files)
        for result in results[:200]:
            status_class = 'status-success' if result.success else 'status-failure'
            status_text = '✅ Success' if result.success else '❌ Failed'
            url_display = result.url_case.url[:80] + '...' if len(result.url_case.url) > 80 else result.url_case.url
            content_type = result.url_case.content_type.value
            method = result.extraction_method or 'N/A'
            
            html_content += f"""
                <tr class="result-row" data-url="{result.url_case.url}" data-status="{'success' if result.success else 'failure'}" data-content-type="{content_type}">
                    <td title="{result.url_case.url}">{url_display}</td>
                    <td>{content_type.replace('_', ' ').title()}</td>
                    <td class="{status_class}">{status_text}</td>
                    <td>{result.execution_time_ms}</td>
                    <td>{result.word_count}</td>
                    <td>{result.confidence:.2f}</td>
                    <td>{method}</td>
                </tr>
"""
        
        html_content += """
            </tbody>
        </table>
        
        <script>
        // Filter functionality
        const urlFilter = document.getElementById('urlFilter');
        const statusFilter = document.getElementById('statusFilter');
        const contentTypeFilter = document.getElementById('contentTypeFilter');
        const resultRows = document.querySelectorAll('.result-row');
        
        function applyFilters() {
            const urlText = urlFilter.value.toLowerCase();
            const statusValue = statusFilter.value;
            const contentTypeValue = contentTypeFilter.value;
            
            resultRows.forEach(row => {
                const url = row.dataset.url.toLowerCase();
                const status = row.dataset.status;
                const contentType = row.dataset.contentType;
                
                const urlMatch = !urlText || url.includes(urlText);
                const statusMatch = !statusValue || status === statusValue;
                const contentTypeMatch = !contentTypeValue || contentType === contentTypeValue;
                
                if (urlMatch && statusMatch && contentTypeMatch) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                }
            });
        }
        
        urlFilter.addEventListener('input', applyFilters);
        statusFilter.addEventListener('change', applyFilters);
        contentTypeFilter.addEventListener('change', applyFilters);
        </script>
        
    </div>
</body>
</html>
"""
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"🌐 HTML report saved: {report_path}")
    
    async def _generate_markdown_report(self, results: List[Any], summary: Dict[str, Any], timestamp: str) -> None:
        """Generate markdown report."""
        report_path = self.config.report_output_dir / f"pressure_test_report_{timestamp}.md"
        
        # Calculate additional stats
        success_results = [r for r in results if r.success]
        failed_results = [r for r in results if not r.success]
        
        content = f"""# 🎯 Web Extractor Pressure Test Report

**Generated:** {timestamp}  
**Test Mode:** {summary['summary']['test_mode'].upper()}  
**Duration:** {summary['summary']['total_execution_time_seconds']:.1f} seconds

## 📊 Executive Summary

| Metric | Value | Status |
|--------|-------|--------|
| **Total Tests** | {summary['summary']['total_tests']} | - |
| **Success Rate** | {summary['summary']['success_rate']:.1%} | {'🟢 Excellent' if summary['summary']['success_rate'] >= 0.9 else '🟡 Good' if summary['summary']['success_rate'] >= 0.75 else '🟠 Concerning' if summary['summary']['success_rate'] >= 0.5 else '🔴 Critical'} |
| **Average Time** | {summary['summary']['average_test_time_ms']:.0f}ms | {'🟢 Fast' if summary['summary']['average_test_time_ms'] < 5000 else '🟡 Acceptable' if summary['summary']['average_test_time_ms'] < 15000 else '🔴 Slow'} |
| **Average Confidence** | {summary['quality_metrics']['average_confidence']:.1%} | {'🟢 High' if summary['quality_metrics']['average_confidence'] >= 0.7 else '🟡 Medium' if summary['quality_metrics']['average_confidence'] >= 0.5 else '🔴 Low'} |
| **Peak Memory** | {summary['performance_metrics']['peak_memory_usage_mb']:.0f}MB | {'🟡 High' if summary['performance_metrics']['peak_memory_usage_mb'] > 500 else '🟢 Normal'} |

## 📈 Quality Metrics

- **Average Word Count:** {summary['quality_metrics']['average_word_count']:.0f}
- **URLs Meeting Word Threshold:** {summary['quality_metrics']['urls_meeting_word_threshold']}/{summary['summary']['total_tests']} ({summary['quality_metrics']['urls_meeting_word_threshold']/summary['summary']['total_tests']:.1%})
- **URLs Meeting Confidence Threshold:** {summary['quality_metrics']['urls_meeting_confidence_threshold']}/{summary['summary']['total_tests']} ({summary['quality_metrics']['urls_meeting_confidence_threshold']/summary['summary']['total_tests']:.1%})

## 📝 Content Type Performance

| Content Type | Success Rate | Tests | Performance |
|--------------|-------------|-------|------------|
"""

        for content_type, stats in sorted(summary["content_type_breakdown"].items(), key=lambda x: x[1]['success_rate'], reverse=True):
            rate = stats['success_rate']
            icon = "🟢" if rate >= 0.8 else "🟡" if rate >= 0.5 else "🔴"
            content += f"| {content_type.replace('_', ' ').title()} | {rate:.1%} | {stats['successful']}/{stats['total']} | {icon} |\n"

        content += f"""

## 🎯 Difficulty Breakdown

| Difficulty | Success Rate | Tests | Status |
|------------|-------------|-------|--------|
"""

        for difficulty, stats in sorted(summary["difficulty_breakdown"].items()):
            rate = stats['success_rate']
            icon = "🟢" if rate >= 0.7 else "🟡" if rate >= 0.4 else "🔴"
            content += f"| {difficulty.title()} | {rate:.1%} | {stats['successful']}/{stats['total']} | {icon} |\n"

        # Top errors section
        if summary["error_analysis"]:
            content += f"""

## 🚨 Top Error Types

"""
            for error, count in list(summary["error_analysis"].items())[:10]:
                content += f"- **({count}x)** {error}\n"

        # Performance analysis
        content += f"""

## ⚡ Performance Analysis

### Resource Usage
- **Peak Memory Usage:** {summary['performance_metrics']['peak_memory_usage_mb']:.1f} MB
- **Average CPU Usage:** {summary['performance_metrics']['average_cpu_usage_percent']:.1f}%
"""

        if summary['performance_metrics']['system_peak_memory_mb'] > 0:
            content += f"- **System Peak Memory:** {summary['performance_metrics']['system_peak_memory_mb']:.1f} MB\n"
        if summary['performance_metrics']['system_avg_cpu_percent'] > 0:
            content += f"- **System Average CPU:** {summary['performance_metrics']['system_avg_cpu_percent']:.1f}%\n"

        # Recommendations
        content += f"""

## 💡 Recommendations

"""
        
        success_rate = summary['summary']['success_rate']
        avg_confidence = summary['quality_metrics']['average_confidence']
        peak_memory = summary['performance_metrics']['peak_memory_usage_mb']
        error_count = len(summary["error_analysis"])

        if success_rate < 0.75:
            content += "- ⚠️ **Success rate below 75%** - Investigate failing content types and improve error handling\n"
        if avg_confidence < 0.60:
            content += "- ⚠️ **Average confidence below 60%** - Review extraction quality and consider tuning algorithms\n"
        if peak_memory > 500:
            content += "- ⚠️ **High memory usage detected** - Monitor for memory leaks and consider optimization\n"
        if error_count > 10:
            content += "- ⚠️ **Many different error types** - Review and consolidate error handling patterns\n"
        if summary['summary']['average_test_time_ms'] > 15000:
            content += "- ⚠️ **Slow average response time** - Investigate performance bottlenecks\n"
        
        if success_rate >= 0.85 and avg_confidence >= 0.70 and peak_memory <= 300:
            content += "- ✅ **System performing well** - Consider expanding test coverage or load testing\n"

        # Sample failures for analysis
        if failed_results:
            content += f"""

## 🔍 Sample Failures Analysis

Here are some representative failures for investigation:

"""
            for i, result in enumerate(failed_results[:5], 1):
                url_short = result.url_case.url[:60] + "..." if len(result.url_case.url) > 60 else result.url_case.url
                content += f"""### Failure #{i}
- **URL:** `{url_short}`
- **Content Type:** {result.url_case.content_type.value}
- **Error:** {result.error_message or 'Unknown error'}
- **Duration:** {result.execution_time_ms}ms

"""

        content += f"""

## 📊 Test Configuration

```json
{{
  "test_mode": "{self.config.test_mode.value}",
  "max_concurrent_tests": {self.config.max_concurrent_tests},
  "test_timeout_seconds": {self.config.test_timeout_seconds},
  "retry_failed_tests": {str(self.config.retry_failed_tests).lower()},
  "max_retries": {self.config.max_retries}
}}
```

---

*Report generated by Web Extractor Pressure Testing Suite*
"""

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"📝 Markdown report saved: {report_path}")