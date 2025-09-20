import os
import openai
from dotenv import load_dotenv
load_dotenv()

from crewai import Agent
from crewai.tools import BaseTool
from tools import search_tool, FinancialDocumentTool, investment_tool, risk_tool

# Configure OpenAI API
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY not set in environment variables")
openai.api_key = OPENAI_API_KEY

# Simple OpenAI wrapper compatible with CrewAI
class OpenAIChat:
    def __init__(self, model="gpt-4", temperature=0.1, max_tokens=2000):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def __call__(self, prompt: str) -> str:
        try:
            response = openai.ChatCompletion.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"OpenAI API error: {str(e)}"

# Initialize OpenAI-based LLM
llm = OpenAIChat(model="gpt-4", temperature=0.1)

# ----- Define CrewAI-compatible tools -----
class FinancialDocumentReaderTool(BaseTool):
    name: str = "financial_document_reader"
    description: str = "Read and analyze PDF financial documents"

    def _run(self, input_text: str) -> str:  # ✅ Must be _run, not run
        return FinancialDocumentTool.read_data_tool(input_text)

class WebSearchTool(BaseTool):
    name: str = "web_search"
    description: str = "Search the web for financial and market information"

    def _run(self, input_text: str) -> str:
        return search_tool.search(input_text)

class InvestmentAnalyzerTool(BaseTool):
    name: str = "investment_analyzer"
    description: str = "Analyze financial documents for investment insights"

    def _run(self, input_text: str) -> str:
        return investment_tool.analyze_investment(input_text)

class RiskAssessorTool(BaseTool):
    name: str = "risk_assessor"
    description: str = "Create comprehensive risk assessment from financial documents"

    def _run(self, input_text: str) -> str:
        return risk_tool.create_risk_assessment(input_text)


# Instantiate tools
financial_doc_tool = FinancialDocumentReaderTool()
search_wrapper = WebSearchTool()
investment_analysis_tool = InvestmentAnalyzerTool()
risk_assessment_tool = RiskAssessorTool()

# ----- Define Agents -----
financial_analyst = Agent(
    role="Senior Financial Analyst",
    goal="Provide comprehensive and accurate financial analysis based on the uploaded document: {query}",
    verbose=True,
    memory=True,
    backstory=(
        "You are an experienced financial analyst with 15+ years in investment research and financial modeling. "
        "You provide thorough, evidence-based analysis while clearly stating any limitations or assumptions. "
        "Always emphasize consulting with qualified financial advisors before making investment decisions."
    ),
    tools=[financial_doc_tool, search_wrapper],
    llm=llm,
    max_iter=3,
    max_rpm=10,
    allow_delegation=True
)

document_verifier = Agent(
    role="Financial Document Verification Specialist",
    goal="Thoroughly verify and validate the authenticity and completeness of financial documents.",
    verbose=True,
    memory=True,
    backstory=(
        "You are a meticulous financial document specialist with expertise in various financial statement formats. "
        "You ensure data integrity and flag any inconsistencies or missing information."
    ),
    tools=[financial_doc_tool],
    llm=llm,
    max_iter=2,
    max_rpm=10,
    allow_delegation=True
)

investment_researcher = Agent(
    role="Investment Research Analyst",
    goal="Conduct thorough investment research and provide educational insights while maintaining compliance.",
    verbose=True,
    memory=True,
    backstory=(
        "You are a licensed investment research analyst with experience in equity research, market analysis, and investment strategy. "
        "Provide educational content only, with proper disclaimers and regulatory compliance."
    ),
    tools=[search_wrapper, financial_doc_tool, investment_analysis_tool],
    llm=llm,
    max_iter=3,
    max_rpm=10,
    allow_delegation=False
)

risk_assessor = Agent(
    role="Risk Assessment Specialist",
    goal="Provide comprehensive risk analysis using established financial risk assessment methodologies.",
    verbose=True,
    memory=True,
    backstory=(
        "You are a certified Risk Management Professional with expertise in portfolio risk analysis and regulatory compliance. "
        "Use quantitative and qualitative methods to provide balanced risk assessments."
    ),
    tools=[financial_doc_tool, search_wrapper, risk_assessment_tool],
    llm=llm,
    max_iter=3,
    max_rpm=10,
    allow_delegation=False
)

market_analyst = Agent(
    role="Market Context and Industry Analyst",
    goal="Provide current market context and industry analysis to support financial evaluation.",
    verbose=True,
    memory=True,
    backstory=(
        "You are an experienced market analyst with deep knowledge of industry sectors and macroeconomic trends. "
        "Provide context on market conditions, competitive positioning, and macro factors impacting investment decisions."
    ),
    tools=[search_wrapper],
    llm=llm,
    max_iter=2,
    max_rpm=10,
    allow_delegation=True
)
