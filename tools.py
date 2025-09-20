## Importing libraries and files
import os
import re
import json
import requests
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
import logging

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

## Creating simple search tool using direct API calls
class SearchTool:
    """Simple search tool using Serper API"""
    
    def __init__(self):
        self.api_key = os.getenv("SERPER_DEV_API_KEY")
        self.base_url = "https://google.serper.dev/search"
    
    def search(self, query: str) -> str:
        """
        Search the web using Serper API
        
        Args:
            query (str): Search query
            
        Returns:
            str: Search results
        """
        if not self.api_key:
            return "Error: SERPER_DEV_API_KEY not found in environment variables"
        
        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        }
        
        payload = {
            "q": query,
            "num": 5
        }
        
        try:
            response = requests.post(self.base_url, json=payload, headers=headers)
            response.raise_for_status()
            
            data = response.json()
            results = []
            
            if "organic" in data:
                for result in data["organic"][:3]:  # Top 3 results
                    results.append(f"Title: {result.get('title', 'N/A')}")
                    results.append(f"URL: {result.get('link', 'N/A')}")
                    results.append(f"Description: {result.get('snippet', 'N/A')}")
                    results.append("---")
            
            return "\n".join(results) if results else "No results found"
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Search API error: {e}")
            return f"Search error: {str(e)}"
        except Exception as e:
            logger.error(f"Unexpected search error: {e}")
            return f"Search failed: {str(e)}"
    
    def __call__(self, query: str) -> str:
        """Make the tool callable"""
        return self.search(query)

# Create search tool instance
search_tool = SearchTool()

## Creating custom financial document reader tool
class FinancialDocumentTool:
    """Professional financial document processing tool"""
    
    @staticmethod
    def read_data_tool(path: str = 'data/sample.pdf') -> str:
        """
        Read and process financial documents (PDF format)
        
        Args:
            path (str): Path to the financial document
            
        Returns:
            str: Processed document content
        """
        try:
            # Validate file exists and is PDF
            if not os.path.exists(path):
                return f"Error: File not found at path: {path}"
            
            if not path.lower().endswith('.pdf'):
                return f"Error: Only PDF files are supported. Received: {path}"
            
            # Load PDF document
            loader = PyPDFLoader(path)
            docs = loader.load()
            
            if not docs:
                return "Error: No content found in the PDF document"
            
            # Process document content
            full_report = ""
            for page_num, doc in enumerate(docs):
                content = doc.page_content.strip()
                
                # Clean up formatting
                content = re.sub(r'\n{3,}', '\n\n', content)  # Remove excessive line breaks
                content = re.sub(r' {2,}', ' ', content)      # Remove excessive spaces
                content = re.sub(r'\t+', ' ', content)        # Replace tabs with spaces
                
                # Add page separator for multi-page documents
                if page_num > 0:
                    full_report += f"\n--- Page {page_num + 1} ---\n"
                
                full_report += content + "\n"
            
            logger.info(f"Successfully processed PDF document: {path}")
            return full_report.strip()
            
        except Exception as e:
            error_msg = f"Error processing document {path}: {str(e)}"
            logger.error(error_msg)
            return error_msg

    @staticmethod
    def validate_financial_document(content: str) -> Dict[str, Any]:
        """
        Validate if the document contains financial information
        
        Args:
            content (str): Document content to validate
            
        Returns:
            Dict: Validation results with confidence score and detected elements
        """
        financial_keywords = {
            'statements': ['balance sheet', 'income statement', 'cash flow', 'statement of operations'],
            'metrics': ['revenue', 'profit', 'ebitda', 'assets', 'liabilities', 'equity'],
            'ratios': ['debt to equity', 'current ratio', 'return on equity', 'profit margin'],
            'regulatory': ['sec filing', '10-k', '10-q', '8-k', 'annual report', 'quarterly report']
        }
        
        content_lower = content.lower()
        detected_elements = {}
        total_keywords = 0
        found_keywords = 0
        
        for category, keywords in financial_keywords.items():
            detected_elements[category] = []
            for keyword in keywords:
                total_keywords += 1
                if keyword in content_lower:
                    found_keywords += 1
                    detected_elements[category].append(keyword)
        
        confidence_score = (found_keywords / total_keywords) * 100 if total_keywords > 0 else 0
        
        return {
            'is_financial_document': confidence_score > 20,  # 20% threshold
            'confidence_score': round(confidence_score, 2),
            'detected_elements': detected_elements,
            'content_length': len(content),
            'validation_passed': confidence_score > 20 and len(content) > 500
        }

## Creating Investment Analysis Tool
class InvestmentTool:
    """Professional investment analysis tool"""
    
    @staticmethod
    def analyze_investment(financial_document_data: str) -> str:
        """
        Analyze financial document for investment insights
        
        Args:
            financial_document_data (str): Financial document content
            
        Returns:
            str: Investment analysis results
        """
        try:
            if not financial_document_data or len(financial_document_data.strip()) < 100:
                return "Error: Insufficient financial data for investment analysis"
            
            # Clean and process the data
            processed_data = InvestmentTool._clean_financial_data(financial_document_data)
            
            # Extract key financial metrics
            metrics = InvestmentTool._extract_financial_metrics(processed_data)
            
            # Generate investment analysis
            analysis = InvestmentTool._generate_investment_analysis(metrics, processed_data)
            
            logger.info("Investment analysis completed successfully")
            return analysis
            
        except Exception as e:
            error_msg = f"Error in investment analysis: {str(e)}"
            logger.error(error_msg)
            return error_msg
    
    @staticmethod
    def _clean_financial_data(data: str) -> str:
        """Clean and normalize financial data"""
        # Remove excessive whitespace
        data = re.sub(r'\s+', ' ', data)
        
        # Normalize currency symbols and numbers
        data = re.sub(r'\$\s*(\d)', r'$\1', data)
        data = re.sub(r'(\d),(\d{3})', r'\1,\2', data)
        
        return data.strip()
    
    @staticmethod
    def _extract_financial_metrics(data: str) -> Dict[str, List[str]]:
        """Extract financial metrics from document content"""
        metrics = {
            'revenue_indicators': [],
            'profitability_indicators': [],
            'financial_positions': [],
            'cash_flow_indicators': []
        }
        
        # Revenue patterns
        revenue_patterns = [
            r'revenue[:\s]+\$?([\d,]+(?:\.\d{2})?)',
            r'sales[:\s]+\$?([\d,]+(?:\.\d{2})?)',
            r'total revenue[:\s]+\$?([\d,]+(?:\.\d{2})?)'
        ]
        
        # Profitability patterns
        profit_patterns = [
            r'net income[:\s]+\$?([\d,]+(?:\.\d{2})?)',
            r'profit[:\s]+\$?([\d,]+(?:\.\d{2})?)',
            r'earnings[:\s]+\$?([\d,]+(?:\.\d{2})?)'
        ]
        
        data_lower = data.lower()
        
        # Extract revenue metrics
        for pattern in revenue_patterns:
            matches = re.findall(pattern, data_lower)
            metrics['revenue_indicators'].extend(matches)
        
        # Extract profitability metrics
        for pattern in profit_patterns:
            matches = re.findall(pattern, data_lower)
            metrics['profitability_indicators'].extend(matches)
        
        return metrics
    
    @staticmethod
    def _generate_investment_analysis(metrics: Dict, raw_data: str) -> str:
        """Generate comprehensive investment analysis"""
        analysis = []
        
        analysis.append("=== INVESTMENT ANALYSIS REPORT ===\n")
        analysis.append("DISCLAIMER: This is educational analysis only. Consult with qualified financial advisors before making investment decisions.\n")
        
        # Financial metrics summary
        if metrics['revenue_indicators']:
            analysis.append("REVENUE INDICATORS FOUND:")
            analysis.append(f"- Identified {len(metrics['revenue_indicators'])} revenue data points")
        
        if metrics['profitability_indicators']:
            analysis.append("PROFITABILITY INDICATORS FOUND:")
            analysis.append(f"- Identified {len(metrics['profitability_indicators'])} profitability metrics")
        
        # Document analysis summary
        analysis.append(f"\nDOCUMENT ANALYSIS:")
        analysis.append(f"- Content length: {len(raw_data)} characters")
        analysis.append(f"- Financial keyword density: {InvestmentTool._calculate_keyword_density(raw_data):.2f}%")
        
        analysis.append("\nKEY CONSIDERATIONS FOR INVESTORS:")
        analysis.append("- Review complete financial statements for comprehensive analysis")
        analysis.append("- Consider industry benchmarks and peer comparisons")
        analysis.append("- Evaluate management quality and business strategy")
        analysis.append("- Assess market conditions and competitive landscape")
        analysis.append("- Understand risk factors and mitigation strategies")
        
        analysis.append("\nNEXT STEPS:")
        analysis.append("- Conduct detailed financial ratio analysis")
        analysis.append("- Perform industry and competitive analysis")
        analysis.append("- Review recent market developments")
        analysis.append("- Consult with qualified financial professionals")
        
        return "\n".join(analysis)
    
    @staticmethod
    def _calculate_keyword_density(data: str) -> float:
        """Calculate financial keyword density in the document"""
        financial_keywords = ['revenue', 'profit', 'assets', 'liabilities', 'equity', 'cash', 'income', 'expenses']
        words = data.lower().split()
        
        if not words:
            return 0.0
        
        keyword_count = sum(1 for word in words if any(keyword in word for keyword in financial_keywords))
        return (keyword_count / len(words)) * 100

## Creating Risk Assessment Tool
class RiskTool:
    """Professional risk assessment tool"""
    
    @staticmethod
    def create_risk_assessment(financial_document_data: str) -> str:
        """
        Create comprehensive risk assessment based on financial document
        
        Args:
            financial_document_data (str): Financial document content
            
        Returns:
            str: Risk assessment report
        """
        try:
            if not financial_document_data or len(financial_document_data.strip()) < 100:
                return "Error: Insufficient data for risk assessment"
            
            # Analyze risk factors
            risk_factors = RiskTool._analyze_risk_factors(financial_document_data)
            
            # Generate risk assessment report
            risk_report = RiskTool._generate_risk_report(risk_factors, financial_document_data)
            
            logger.info("Risk assessment completed successfully")
            return risk_report
            
        except Exception as e:
            error_msg = f"Error in risk assessment: {str(e)}"
            logger.error(error_msg)
            return error_msg
    
    @staticmethod
    def _analyze_risk_factors(data: str) -> Dict[str, List[str]]:
        """Analyze and categorize risk factors from financial document"""
        risk_categories = {
            'financial_risks': [],
            'operational_risks': [],
            'market_risks': [],
            'regulatory_risks': [],
            'competitive_risks': []
        }
        
        data_lower = data.lower()
        
        # Financial risk indicators
        financial_risk_keywords = ['debt', 'liability', 'default', 'covenant', 'liquidity', 'bankruptcy']
        for keyword in financial_risk_keywords:
            if keyword in data_lower:
                risk_categories['financial_risks'].append(f"Potential {keyword} risk identified")
        
        # Operational risk indicators
        operational_risk_keywords = ['operational', 'management', 'employee', 'system', 'process']
        for keyword in operational_risk_keywords:
            if f"{keyword} risk" in data_lower or f"risk of {keyword}" in data_lower:
                risk_categories['operational_risks'].append(f"Operational risk related to {keyword}")
        
        # Market risk indicators
        market_risk_keywords = ['market', 'economic', 'demand', 'pricing', 'competition']
        for keyword in market_risk_keywords:
            if f"{keyword} risk" in data_lower:
                risk_categories['market_risks'].append(f"Market risk: {keyword}")
        
        return risk_categories
    
    @staticmethod
    def _generate_risk_report(risk_factors: Dict, raw_data: str) -> str:
        """Generate comprehensive risk assessment report"""
        report = []
        
        report.append("=== RISK ASSESSMENT REPORT ===\n")
        report.append("DISCLAIMER: This risk assessment is for educational purposes only. Professional risk management consultation is recommended.\n")
        
        # Risk categories analysis
        total_risks = sum(len(risks) for risks in risk_factors.values())
        report.append(f"RISK SUMMARY:")
        report.append(f"- Total risk factors identified: {total_risks}")
        report.append(f"- Document length analyzed: {len(raw_data)} characters\n")
        
        # Detailed risk analysis
        for category, risks in risk_factors.items():
            if risks:
                category_name = category.replace('_', ' ').title()
                report.append(f"{category_name.upper()}:")
                for risk in risks:
                    report.append(f"  • {risk}")
                report.append("")
        
        # Risk management recommendations
        report.append("RISK MANAGEMENT RECOMMENDATIONS:")
        report.append("• Conduct regular financial health assessments")
        report.append("• Implement comprehensive internal controls")
        report.append("• Monitor market conditions and competitive landscape")
        report.append("• Maintain adequate liquidity reserves")
        report.append("• Develop contingency planning strategies")
        report.append("• Regular compliance and regulatory review")
        
        report.append("\nRISK MONITORING FRAMEWORK:")
        report.append("• Establish key risk indicators (KRIs)")
        report.append("• Implement regular risk assessment cycles")
        report.append("• Create risk reporting mechanisms")
        report.append("• Develop risk escalation procedures")
        
        if total_risks == 0:
            report.append("\nNOTE: Limited risk factors identified in current analysis.")
            report.append("Consider conducting more comprehensive risk assessment with additional data sources.")
        
        return "\n".join(report)

# Create tool instances
investment_tool = InvestmentTool()
risk_tool = RiskTool()