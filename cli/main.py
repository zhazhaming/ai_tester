"""CLI main entry point - Enhanced"""

import asyncio
import sys
import os
import logging
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('ai_analyzer.log')
    ]
)

logger = logging.getLogger(__name__)

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from core.agent import AnalysisAgent
from core.rag_engine import EnhancedRAGEngine
from core.config import Config

async def analyze_command(
    log_path: str,
    adb_path: Optional[str] = None,
    csv_path: Optional[str] = None,
    output: str = "report.md"
):
    """Analyze test log files"""
    
    # Validate files exist
    if not os.path.exists(log_path):
        logger.error(f"Log file not found: {log_path}")
        print(f"❌ Error: Log file not found: {log_path}")
        return
    
    if adb_path and not os.path.exists(adb_path):
        logger.warning(f"ADB log file not found: {adb_path}")
        print(f"⚠️  Warning: ADB log file not found: {adb_path}")
        adb_path = None
    
    if csv_path and not os.path.exists(csv_path):
        logger.warning(f"CSV file not found: {csv_path}")
        print(f"⚠️  Warning: CSV file not found: {csv_path}")
        csv_path = None
    
    try:
        # Read log content
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            log_content = f.read()
        
        print(f"\n🔍 Analyzing: {log_path}")
        print(f"📊 Log size: {len(log_content):,} characters")
        if adb_path:
            print(f"🤖 ADB log: {adb_path}")
        if csv_path:
            print(f"📊 CSV results: {csv_path}")
        print()
        
        # Create agent and analyze
        agent = AnalysisAgent(auto_add_new_bugs=True, batch_size=10)
        
        result = await agent.analyze(
            log_content=log_content,
            adb_log_path=adb_path,
            csv_path=csv_path
        )
        
        if not result.success:
            print(f"❌ Analysis failed: {result.error_message}")
            logger.error(f"Analysis failed: {result.error_message}")
            return
        
        # Print results
        print(f"\n✅ Analysis Complete")
        print(f"\n📋 Summary:")
        print(f"   Total issues: {result.summary['total_issues']}")
        print(f"   🔴 Critical: {result.summary['critical']}")
        print(f"   🟠 High: {result.summary['high']}")
        print(f"   🟡 Medium: {result.summary['medium']}")
        print(f"   🟢 Low: {result.summary['low']}")
        
        print(f"\n📝 Issues Found: {len(result.issues)}")
        for idx, issue in enumerate(result.issues[:10], 1):  # Show first 10
            emoji = {
                'critical': '🔴',
                'high': '🟠',
                'medium': '🟡',
                'low': '🟢'
            }.get(issue.severity, '⚪')
            
            print(f"   {idx}. {emoji} {issue.title[:60]}")
        
        if len(result.issues) > 10:
            print(f"   ... and {len(result.issues) - 10} more")
        
        # Save report
        with open(output, 'w', encoding='utf-8') as f:
            f.write(result.report_md)
        
        print(f"\n📄 Report saved to: {output}")
        logger.info(f"Analysis report saved to: {output}")
        
    except UnicodeDecodeError as e:
        logger.error(f"Failed to decode log file: {e}")
        print(f"❌ Error: Failed to decode log file. Please check encoding.")
    except IOError as e:
        logger.error(f"IO error: {e}")
        print(f"❌ Error reading file: {e}")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        print(f"❌ Unexpected error: {e}")

def kb_stats_command():
    """Show knowledge base statistics"""
    try:
        print("\n📚 Knowledge Base Statistics\n")
        
        # Check if vector store exists
        from core.rag_engine import EnhancedRAGEngine
        rag = EnhancedRAGEngine()
        
        stats = rag.get_stats()
        
        print(f"📁 Persist Directory: {stats['persist_directory']}")
        print(f"📊 Total Bugs: {stats['total_bugs']}")
        print(f"⚙️  Initialized: {'Yes' if stats['initialized'] else 'No'}")
        print(f"⚖️  Semantic Weight: {stats['semantic_weight']}")
        print(f"⚖️  Stack Weight: {stats['stack_weight']}")
        
        print("\n💡 Tips:")
        print("   - Bugs are automatically added when analysis runs with --auto-add")
        print("   - Similar bugs are searched during analysis for suggestions")
        print("   - Vector store persists across sessions")
        
        logger.info("Knowledge base stats displayed")
        
    except Exception as e:
        logger.error(f"Failed to show KB stats: {e}", exc_info=True)
        print(f"❌ Error: {e}")

def config_command():
    """Show current configuration"""
    print("\n⚙️  Current Configuration\n")
    
    print(f"LLM Provider: {Config.LLM_PROVIDER}")
    
    if Config.LLM_PROVIDER == "ollama":
        print(f"  Ollama Model: {Config.OLLAMA_MODEL}")
        print(f"  Ollama URL: {Config.OLLAMA_BASE_URL}")
    elif Config.LLM_PROVIDER == "openai":
        print(f"  OpenAI Model: {Config.OPENAI_MODEL}")
        print(f"  OpenAI API Key: {'Set' if Config.OPENAI_API_KEY else 'Not set'}")
    elif Config.LLM_PROVIDER == "azure":
        print(f"  Azure API Version: {Config.AZURE_OPENAI_API_VERSION}")
        print(f"  Azure Base URL: {Config.AZURE_OPENAI_BASE_URL}")
    
    print(f"\nVector Store Path: {Config.VECTOR_STORE_PATH}")
    print(f"API Host: {Config.API_HOST}")
    print(f"API Port: {Config.API_PORT}")
    print(f"Log Level: {Config.LOG_LEVEL}")

def main():
    """Main CLI entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="AI Test Analyzer - Intelligent test log analysis with LLM",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze a log file
  ai-analyzer analyze -l test.log

  # Analyze with ADB and CSV
  ai-analyzer analyze -l test.log --adb adb.log --csv results.csv

  # Show knowledge base stats
  ai-analyzer kb-stats

  # Show configuration
  ai-analyzer config
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Analyze command
    analyze_parser = subparsers.add_parser('analyze', help='Analyze test logs')
    analyze_parser.add_argument('-l', '--log', required=True, help='Log file path')
    analyze_parser.add_argument('-a', '--adb', help='ADB log file path')
    analyze_parser.add_argument('-c', '--csv', help='CSV results file path')
    analyze_parser.add_argument('-o', '--output', default='report.md', help='Output report file (default: report.md)')
    
    # Knowledge base commands
    subparsers.add_parser('kb-stats', help='Show knowledge base statistics')
    
    # Config command
    subparsers.add_parser('config', help='Show current configuration')
    
    args = parser.parse_args()
    
    if args.command == 'analyze':
        asyncio.run(analyze_command(args.log, args.adb, args.csv, args.output))
    elif args.command == 'kb-stats':
        kb_stats_command()
    elif args.command == 'config':
        config_command()
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
