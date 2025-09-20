## Importing libraries and files
from crewai import Task

from agents import (
    financial_analyst, 
    document_verifier, 
    investment_researcher, 
    risk_assessor, 
    market_analyst,
    financial_doc_tool,
    search_wrapper
)

## Document Verification Task
document_verification = Task(
    description="""
    Thoroughly verify and validate the uploaded financial document to ensure it contains legitimate financial data.
    
    Your responsibilities:
    1. Use the financial_document_reader tool to read the document at {file_path}
    2. Confirm the document is a valid financial document (10-K, 10-Q, annual report, financial statements, etc.)
    3. Check for data completeness and consistency
    4. Identify the company, reporting period, and document type
    5. Flag any missing critical financial information
    6. Validate data integrity and format
    
    User query context: {query}
    
    Be thorough and professional in your verification process.
    """,
    
    expected_output="""
    A comprehensive document verification report including:
    - Document type and authenticity confirmation
    - Company identification and reporting period
    - Completeness assessment of financial data
    - Any data quality issues or missing information
    - Recommendation on document suitability for analysis
    - Clear statement if document is not suitable for financial analysis
    """,
    
    agent=document_verifier,
    async_execution=False,
)

## Financial Document Analysis Task
analyze_financial_document = Task(
    description="""
    Conduct a comprehensive financial analysis of the uploaded document to address the user's specific query.
    
    Your analysis should include:
    1. Use the financial_document_reader tool to read the document at {file_path}
    2. Key financial metrics extraction and calculation
    3. Trend analysis over multiple periods (if available)
    4. Financial ratio analysis (liquidity, profitability, leverage, efficiency)
    5. Revenue and expense breakdown analysis
    6. Balance sheet strength assessment
    7. Cash flow analysis
    8. Identification of financial strengths and weaknesses
    
    User query: {query}
    
    Base all analysis strictly on the data provided in the financial document. If information is missing, clearly state this limitation.
    Include appropriate disclaimers about the educational nature of the analysis.
    """,
    
    expected_output="""
    A detailed financial analysis report containing:
    - Executive summary addressing the user's query
    - Key financial metrics and ratios with explanations
    - Financial performance trends and insights
    - Strengths and areas of concern identified in the financials
    - Data limitations or assumptions made in the analysis
    - Clear disclaimer that this is educational analysis only and professional advice should be sought for investment decisions
    """,
    
    agent=financial_analyst,
    async_execution=False,
)

## Market Context and Industry Analysis Task
market_context_analysis = Task(
    description="""
    Provide current market context and industry analysis to complement the financial document analysis.
    
    Research and analyze:
    1. Use the web_search tool to research current industry trends and outlook
    2. Competitive landscape and market position
    3. Macroeconomic factors affecting the industry
    4. Recent market developments and regulatory changes
    5. Industry benchmarks and peer comparisons
    6. Market sentiment and analyst perspectives
    
    User context: {query}
    
    Use only reputable financial news sources, industry reports, and market data. Clearly cite all sources.
    """,
    
    expected_output="""
    A comprehensive market and industry context report including:
    - Industry overview and current market conditions
    - Key market trends and drivers
    - Competitive positioning insights
    - Relevant macroeconomic factors
    - Industry benchmarks for comparison
    - Recent developments affecting the sector
    - All sources properly cited
    - Disclaimer about market volatility and uncertainty
    """,
    
    agent=market_analyst,
    async_execution=False,
)

## Investment Research and Educational Insights Task
investment_research = Task(
    description="""
    Provide educational investment research insights based on the financial analysis, while maintaining strict compliance with regulations.
    
    Your research should cover:
    1. Use the financial_document_reader tool to access document data from {file_path}
    2. Use the investment_analyzer tool for detailed investment insights
    3. Investment thesis and key value drivers
    4. Business model analysis and competitive advantages
    5. Financial performance relative to peers
    6. Growth prospects and challenges
    7. Key metrics investors typically consider
    8. Educational content about valuation methodologies
    
    User query context: {query}
    
    Important: This must be educational content only. Include clear disclaimers that this is not investment advice.
    Do not make specific buy/sell recommendations.
    """,
    
    expected_output="""
    An educational investment research report containing:
    - Business overview and investment thesis
    - Key financial performance indicators
    - Competitive positioning and market opportunity
    - Growth drivers and potential challenges
    - Educational content on relevant valuation approaches
    - Peer comparison insights
    - Key risks and considerations for potential investors
    - Clear disclaimers about educational nature and need for professional advice
    - No specific investment recommendations or price targets
    """,
    
    agent=investment_researcher,
    async_execution=False,
)

## Professional Risk Assessment Task
risk_assessment = Task(
    description="""
    Conduct a comprehensive risk assessment using established financial risk analysis methodologies.
    
    Analyze the following risk categories:
    1. Use the financial_document_reader tool to access document data from {file_path}
    2. Use the risk_assessor tool for comprehensive risk analysis
    3. Financial risks (liquidity, credit, market, operational)
    4. Business risks (competitive, regulatory, technological)
    5. Industry-specific risks
    6. Macroeconomic risks
    7. ESG (Environmental, Social, Governance) risks
    8. Risk mitigation strategies currently in place
    
    User query: {query}
    
    Use quantitative analysis where possible and provide balanced risk assessment.
    Reference established risk management frameworks.
    """,
    
    expected_output="""
    A comprehensive risk assessment report including:
    - Executive summary of key risk factors
    - Detailed analysis of financial risks with metrics
    - Business and operational risk evaluation
    - Industry and market risk assessment
    - ESG risk factors and considerations
    - Current risk mitigation strategies
    - Risk rating or scoring with methodology explanation
    - Recommendations for risk monitoring and management
    - Appropriate disclaimers about risk assessment limitations
    """,
    
    agent=risk_assessor,
    async_execution=False,
)

## Comprehensive Report Compilation Task
compile_comprehensive_report = Task(
    description="""
    Compile all analysis results into a comprehensive, professional financial analysis report.
    
    Integrate findings from:
    1. Document verification results
    2. Financial analysis insights
    3. Market context and industry analysis
    4. Investment research perspectives
    5. Risk assessment findings
    
    User's original query: {query}
    
    Ensure the final report directly addresses the user's question while providing comprehensive analysis.
    Maintain professional standards and include all necessary disclaimers.
    """,
    
    expected_output="""
    A comprehensive financial analysis report containing:
    - Executive summary addressing the user's specific query
    - Document verification status and data quality assessment
    - Key financial findings and insights
    - Market context and industry positioning
    - Educational investment perspectives
    - Risk assessment summary
    - Conclusions and key takeaways
    - Comprehensive disclaimers about educational nature
    - Recommendations for further professional consultation
    - Clear, professional formatting with proper citations
    """,
    
    agent=financial_analyst,
    async_execution=False,
)