"""Core Analysis Agent for AI - Enhanced with LLM and RAG"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from .config import Config
from .llm_client import LLMClient, LLMResponse
from .rag_engine import EnhancedRAGEngine, BugInfo, SearchResult

logger = logging.getLogger(__name__)

@dataclass
class Issue:
    """Represents a detected issue in test logs"""
    title: str
    severity: str  # 'critical', 'high', 'medium', 'low'
    description: str
    suggestion: str
    category: str  # 'error', 'warning', 'performance', etc.
    root_cause: Optional[str] = None
    code_suggestion: Optional[str] = None
    similar_bugs: List[SearchResult] = field(default_factory=list)

@dataclass
class AnalysisResult:
    """Result of analysis"""
    issues: List[Issue]
    summary: Dict[str, Any]
    raw_data: Dict[str, Any]
    report_md: str
    success: bool = True
    error_message: Optional[str] = None

class AnalysisAgent:
    """Main agent for test log analysis with LLM and RAG"""
    
    def __init__(
        self,
        auto_add_new_bugs: bool = True,
        batch_size: int = 10
    ):
        self.auto_add_new_bugs = auto_add_new_bugs
        self.batch_size = batch_size
        self.llm_client: Optional[LLMClient] = None
        self.rag_engine: Optional[EnhancedRAGEngine] = None
        self._initialized = False
        
        logger.info("Analysis Agent created")
    
    async def _initialize(self):
        """Initialize LLM client and RAG engine"""
        if self._initialized:
            logger.debug("Agent already initialized")
            return
        
        try:
            logger.info("Initializing Analysis Agent...")
            
            # Initialize LLM client
            self.llm_client = LLMClient()
            
            # Initialize RAG engine
            self.rag_engine = EnhancedRAGEngine()
            await self.rag_engine.initialize()
            
            self._initialized = True
            logger.info("Analysis Agent initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize agent: {e}", exc_info=True)
            raise
    
    async def analyze(
        self,
        log_content: str,
        adb_log_path: Optional[str] = None,
        csv_path: Optional[str] = None
    ) -> AnalysisResult:
        """Analyze test log content with LLM and RAG"""
        
        try:
            await self._initialize()
            
            logger.info(f"Starting analysis (log size: {len(log_content)} chars)")
            
            # Step 1: Parse logs for errors
            errors = self._parse_errors(log_content)
            logger.info(f"Found {len(errors)} error entries")
            
            # Step 2: Use LLM for deeper analysis (in batches)
            analyzed_issues = await self._analyze_with_llm(errors)
            logger.info(f"Analyzed {len(analyzed_issues)} issues with LLM")
            
            # Step 3: Search similar bugs in knowledge base
            enriched_issues = await self._enrich_with_rag(analyzed_issues)
            
            # Step 4: Analyze ADB log if provided
            if adb_log_path:
                adb_issues = await self._analyze_adb_log(adb_log_path)
                enriched_issues.extend(adb_issues)
                logger.info(f"Added {len(adb_issues)} ADB issues")
            
            # Step 5: Analyze CSV results if provided
            if csv_path:
                csv_stats = await self._analyze_csv_results(csv_path)
                logger.info(f"CSV analysis complete: {csv_stats}")
            
            # Step 6: Generate report
            report = self._generate_report(enriched_issues)
            
            # Step 7: Auto-add new bugs if enabled
            if self.auto_add_new_bugs:
                added_count = await self._add_to_knowledge_base(enriched_issues)
                logger.info(f"Added {added_count} new bugs to knowledge base")
            
            return AnalysisResult(
                issues=enriched_issues,
                summary=self._calculate_summary(enriched_issues),
                raw_data={
                    'similar_bugs': [bug for issue in enriched_issues for bug in issue.similar_bugs],
                    'adb_analyzed': adb_log_path is not None,
                    'csv_analyzed': csv_path is not None
                },
                report_md=report
            )
            
        except Exception as e:
            logger.error(f"Analysis failed: {e}", exc_info=True)
            return AnalysisResult(
                issues=[],
                summary={},
                raw_data={'error': str(e)},
                report_md=f"# Analysis Failed\n\nError: {e}",
                success=False,
                error_message=str(e)
            )
    
    def _parse_errors(self, log_content: str) -> List[Dict[str, Any]]:
        """Extract errors from logs with improved parsing"""
        errors = []
        lines = log_content.split('\n')
        
        import re
        
        # Common error patterns
        error_patterns = [
            (r'CRITICAL|FATAL', 'critical'),
            (r'ERROR |Error:|Exception', 'high'),
            (r'WARNING |Warn:', 'medium'),
            (r'FAILED|FAIL ', 'high'),
            (r'SLOW|timeout|TIMEOUT', 'medium')
        ]
        
        for line_num, line in enumerate(lines, 1):
            for pattern, severity in error_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    errors.append({
                        'line': line.strip(),
                        'line_num': line_num,
                        'severity': severity,
                        'timestamp': self._extract_timestamp(line),
                        'stack_trace': self._extract_stack_trace(lines, line_num)
                    })
                break  # Only match first pattern per line
        
        return errors
    
    def _extract_timestamp(self, line: str) -> Optional[str]:
        """Extract timestamp from log line"""
        import re
        # Common timestamp formats
        patterns = [
            r'\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}',  # ISO format
            r'\d{2}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}',    # US format
            r'\w{3}\s+\d{2}:\d{2}:\d{2}',                 # Syslog
        ]
        
        for pattern in patterns:
            match = re.search(pattern, line)
            if match:
                return match.group()
        
        return None
    
    def _extract_stack_trace(self, lines: List[str], start_line: int) -> str:
        """Extract stack trace starting from a line"""
        stack_lines = []
        indent_pattern = r'^\s{4,}at\s+'  # Match indented stack frames
        
        for i in range(start_line, min(start_line + 50, len(lines))):
            line = lines[i]
            if i == start_line:
                continue  # Skip the error line itself
            
            import re
            if re.match(indent_pattern, line):
                stack_lines.append(line)
            elif line.strip() and not stack_lines:
                # Line not indented and no stack started
                break
            elif line.strip() and not re.match(indent_pattern, line):
                # Non-indented line after stack started
                break
        
        return '\n'.join(stack_lines) if stack_lines else ''
    
    async def _analyze_with_llm(self, errors: List[Dict[str, Any]]) -> List[Issue]:
        """Use LLM to analyze errors in batches"""
        if not errors:
            return []
        
        # Process in batches for efficiency
        batches = [
            errors[i:i + self.batch_size]
            for i in range(0, len(errors), self.batch_size)
        ]
        
        logger.info(f"Processing {len(errors)} errors in {len(batches)} batches")
        
        all_issues = []
        for batch_num, batch in enumerate(batches, 1):
            logger.debug(f"Processing batch {batch_num}/{len(batches)} ({len(batch)} errors)")
            
            # Analyze batch
            analyses = await self.llm_client.analyze_batch(batch)
            
            # Convert to Issue objects
            for error, analysis in zip(batch, analyses):
                issue = Issue(
                    title=analysis.get('suggestion', 'Unknown Issue')[:100],
                    severity=analysis.get('severity', error.get('severity', 'medium')),
                    description=error.get('line', 'N/A'),
                    suggestion=analysis.get('root_cause', 'Analysis unavailable'),
                    category=analysis.get('category', 'error'),
                    root_cause=analysis.get('root_cause'),
                    code_suggestion=analysis.get('code_suggestion')
                )
                all_issues.append(issue)
        
        return all_issues
    
    async def _analyze_adb_log(self, adb_log_path: str) -> List[Issue]:
        """Analyze ADB log file for Android-specific issues"""
        try:
            with open(adb_log_path, 'r', encoding='utf-8', errors='ignore') as f:
                adb_content = f.read()
            
            # Simple pattern matching for common Android errors
            import re
            adb_issues = []
            
            # ANR patterns
            anr_pattern = r'ANR in\s+(\S+)'
            for match in re.finditer(anr_pattern, adb_content):
                adb_issues.append(Issue(
                    title=f"ANR in {match.group(1)}",
                    severity='high',
                    description=match.group(0),
                    suggestion='Check for blocking operations on main thread',
                    category='android_anr'
                ))
            
            # Crash patterns
            crash_pattern = r'FATAL\s+EXCEPTION|AndroidRuntime'
            for match in re.finditer(crash_pattern, adb_content, re.IGNORECASE):
                adb_issues.append(Issue(
                    title='Application Crash Detected',
                    severity='critical',
                    description=match.group(0),
                    suggestion='Check stack trace for null pointer or uncaught exception',
                    category='android_crash'
                ))
            
            # Memory issues
            memory_pattern = r'Out of memory|OOM|Could not allocate'
            for match in re.finditer(memory_pattern, adb_content, re.IGNORECASE):
                adb_issues.append(Issue(
                    title='Memory Issue Detected',
                    severity='high',
                    description=match.group(0),
                    suggestion='Check for memory leaks or reduce memory usage',
                    category='android_memory'
                ))
            
            return adb_issues
            
        except FileNotFoundError:
            logger.warning(f"ADB log file not found: {adb_log_path}")
            return []
        except Exception as e:
            logger.error(f"Failed to analyze ADB log: {e}", exc_info=True)
            return []
    
    async def _analyze_csv_results(self, csv_path: str) -> Dict[str, Any]:
        """Analyze CSV test results for patterns"""
        try:
            import csv
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            
            if not rows:
                return {'error': 'Empty CSV file'}
            
            # Calculate statistics
            total = len(rows)
            passed = sum(1 for row in rows if row.get('status', '').lower() in ['pass', 'success', 'passed'])
            failed = total - passed
            pass_rate = (passed / total * 100) if total > 0 else 0
            
            return {
                'total_tests': total,
                'passed': passed,
                'failed': failed,
                'pass_rate': round(pass_rate, 2)
            }
            
        except FileNotFoundError:
            logger.warning(f"CSV file not found: {csv_path}")
            return {'error': 'File not found'}
        except Exception as e:
            logger.error(f"Failed to analyze CSV: {e}", exc_info=True)
            return {'error': str(e)}
    
    async def _enrich_with_rag(self, issues: List[Issue]) -> List[Issue]:
        """Enrich issues with similar bug info from RAG"""
        if not issues or not self.rag_engine:
            return issues
        
        logger.info("Enriching issues with RAG knowledge base...")
        
        for issue in issues:
            try:
                # Search for similar bugs
                similar_bugs = await self.rag_engine.search_similar_bugs(
                    error_message=issue.description[:200],
                    stack_trace=issue.code_suggestion or '',
                    k=3
                )
                
                issue.similar_bugs = similar_bugs
                
            except Exception as e:
                logger.warning(f"RAG enrichment failed for issue: {e}")
        
        return issues
    
    def _generate_report(self, issues: List[Issue]) -> str:
        """Generate markdown report"""
        report = """# Test Analysis Report

Generated by AI Test Analyzer

"""
        
        # Summary section
        if issues:
            critical_count = sum(1 for i in issues if i.severity == 'critical')
            high_count = sum(1 for i in issues if i.severity == 'high')
            medium_count = sum(1 for i in issues if i.severity == 'medium')
            low_count = sum(1 for i in issues if i.severity == 'low')
            
            report += """## Summary

- **Total Issues:** {total}
- **Critical:** {critical}
- **High:** {high}
- **Medium:** {medium}
- **Low:** {low}

""".format(
                total=len(issues),
                critical=critical_count,
                high=high_count,
                medium=medium_count,
                low=low_count
            )
        
        # Issues section
        report += """## Issues

"""
        
        for idx, issue in enumerate(issues, 1):
            emoji = {
                'critical': '🔴',
                'high': '🟠',
                'medium': '🟡',
                'low': '🟢'
            }.get(issue.severity, '⚪')
            
            report += f"""### {idx}. {emoji} {issue.title}

**Severity:** `{issue.severity}`
**Category:** `{issue.category.category() if hasattr(issue.category, 'category') else issue.category}`

**Description:**
```
{issue.description[:500]}
```

"""
            
            if issue.root_cause:
                report += f"""**Root Cause:**
{issue.root_cause}

"""
            
            if issue.suggestion:
                report += f"""**Suggestion:**
{issue.suggestion}

"""
            
            if issue.code_suggestion:
                report += f"""**Code Suggestion:**
```python
{issue.code_suggestion[:500]}
```

"""
            
            if issue.similar_bugs:
                report += """**Similar Bugs in Knowledge Base:**

"""
                for bug in issue.similar_bugs[:3]:  # Show top 3
                    report += f"- [{bug.bug_info.bug_id}] {bug.bug_info.title} (score: {bug.combined_score:.2f})\n"
                
                report += "\n"
            
            report += "---\n\n"
        
        return report
    
    def _calculate_summary(self, issues: List[Issue]) -> Dict[str, Any]:
        """Calculate summary statistics"""
        return {
            'total_issues': len(issues),
            'critical': sum(1 for i in issues if i.severity == 'critical'),
            'high': sum(1 for i in issues if i.severity == 'high'),
            'medium': sum(1 for i in issues if i.severity == 'medium'),
            'low': sum(1 for i in issues if i.severity == 'low'),
            'categories': {}
        }
    
    async def _add_to_knowledge_base(self, issues: List[Issue]) -> int:
        """Add new issues to RAG knowledge base"""
        if not issues or not self.rag_engine:
            return 0
        
        added_count = 0
        for issue in issues:
            # Only add issues with severity >= medium
            if issue.severity in ['critical', 'high', 'medium']:
                try:
                    is_new, bug_id, _ = await self.rag_engine.add_bug_if_not_exists(
                        error_message=issue.description,
                        stack_trace=issue.code_suggestion or '',
                        solution=issue.suggestion or 'Unknown',
                        root_cause=issue.root_cause or 'Unknown',
                        title=issue.title,
                        error_type=issue.category
                    )
                    
                    if is_new:
                        added_count += 1
                        
                except Exception as e:
                    logger.warning(f"Failed to add issue to KB: {e}")
        
        return added_count
