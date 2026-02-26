"""PE-specific document types and extraction schemas.

Defines Private Equity document classifications, structured extraction
schemas for each PE document type, and classification rules.
"""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from .interfaces import ClassificationRule


class PEDocumentType(str, Enum):
    """Private Equity document type classifications."""
    K1_TAX = "k1_tax"
    CAPITAL_CALL = "capital_call"
    DISTRIBUTION_NOTICE = "distribution_notice"
    QUARTERLY_REPORT = "quarterly_report"
    FINANCIAL_STATEMENT = "financial_statement"
    SUBSCRIPTION_AGREEMENT = "subscription_agreement"
    SIDE_LETTER = "side_letter"
    PPM = "ppm"
    LPA = "lpa"
    INVESTOR_LETTER = "investor_letter"
    NAV_STATEMENT = "nav_statement"
    WIRE_INSTRUCTIONS = "wire_instructions"
    OTHER = "other"


# -- PE Extraction Schemas --

class K1TaxSchema(BaseModel):
    """Schema for K-1 tax document extraction."""
    tax_year: Optional[str] = None
    partnership_name: Optional[str] = None
    partnership_ein: Optional[str] = None
    partner_name: Optional[str] = None
    partner_tin: Optional[str] = None
    partner_type: Optional[str] = None
    ordinary_business_income: Optional[float] = None
    net_rental_income: Optional[float] = None
    interest_income: Optional[float] = None
    dividends: Optional[float] = None
    royalties: Optional[float] = None
    net_short_term_capital_gain: Optional[float] = None
    net_long_term_capital_gain: Optional[float] = None
    net_section_1231_gain: Optional[float] = None
    other_income: Optional[float] = None
    guaranteed_payments: Optional[float] = None
    distributions: Optional[float] = None
    partner_capital_account_beginning: Optional[float] = None
    partner_capital_account_ending: Optional[float] = None
    partner_share_of_liabilities: Optional[float] = None


class CapitalCallSchema(BaseModel):
    """Schema for capital call notice extraction."""
    fund_name: Optional[str] = None
    call_date: Optional[str] = None
    due_date: Optional[str] = None
    call_number: Optional[str] = None
    total_call_amount: Optional[float] = None
    investor_commitment: Optional[float] = None
    investor_share: Optional[float] = None
    management_fees: Optional[float] = None
    organizational_expenses: Optional[float] = None
    investment_amount: Optional[float] = None
    prior_contributions: Optional[float] = None
    remaining_commitment: Optional[float] = None
    wire_instructions: Optional[Dict[str, str]] = None
    purpose: Optional[str] = None


class DistributionNoticeSchema(BaseModel):
    """Schema for distribution notice extraction."""
    fund_name: Optional[str] = None
    distribution_date: Optional[str] = None
    distribution_type: Optional[str] = None
    total_distribution: Optional[float] = None
    investor_share: Optional[float] = None
    return_of_capital: Optional[float] = None
    capital_gains: Optional[float] = None
    dividend_income: Optional[float] = None
    interest_income: Optional[float] = None
    other_income: Optional[float] = None
    withholding_tax: Optional[float] = None
    net_distribution: Optional[float] = None
    cumulative_distributions: Optional[float] = None
    payment_method: Optional[str] = None


class QuarterlyReportSchema(BaseModel):
    """Schema for quarterly report extraction."""
    fund_name: Optional[str] = None
    reporting_period: Optional[str] = None
    report_date: Optional[str] = None
    nav: Optional[float] = None
    nav_per_unit: Optional[float] = None
    total_commitments: Optional[float] = None
    called_capital: Optional[float] = None
    uncalled_capital: Optional[float] = None
    total_distributions: Optional[float] = None
    net_irr: Optional[float] = None
    gross_irr: Optional[float] = None
    tvpi: Optional[float] = None
    dpi: Optional[float] = None
    rvpi: Optional[float] = None
    portfolio_companies: List[Dict[str, Any]] = Field(default_factory=list)
    investment_summary: Optional[str] = None


class FinancialStatementSchema(BaseModel):
    """Schema for financial statement extraction."""
    entity_name: Optional[str] = None
    statement_date: Optional[str] = None
    statement_type: Optional[str] = None
    period: Optional[str] = None
    total_assets: Optional[float] = None
    total_liabilities: Optional[float] = None
    net_assets: Optional[float] = None
    total_revenue: Optional[float] = None
    total_expenses: Optional[float] = None
    net_income: Optional[float] = None
    cash_and_equivalents: Optional[float] = None
    investments_at_fair_value: Optional[float] = None
    management_fee_payable: Optional[float] = None
    partners_capital: Optional[float] = None
    auditor: Optional[str] = None
    audit_opinion: Optional[str] = None


class SubscriptionAgreementSchema(BaseModel):
    """Schema for subscription agreement extraction."""
    fund_name: Optional[str] = None
    investor_name: Optional[str] = None
    investor_type: Optional[str] = None
    commitment_amount: Optional[float] = None
    subscription_date: Optional[str] = None
    investor_address: Optional[str] = None
    investor_tax_id: Optional[str] = None
    accredited_investor: Optional[bool] = None
    qualified_purchaser: Optional[bool] = None
    erisa_status: Optional[str] = None
    tax_exempt: Optional[bool] = None
    wire_instructions: Optional[Dict[str, str]] = None
    side_letter_reference: Optional[str] = None
    signatures: List[Dict[str, Any]] = Field(default_factory=list)


# -- Schema Registry --

PE_SCHEMA_REGISTRY: Dict[PEDocumentType, type] = {
    PEDocumentType.K1_TAX: K1TaxSchema,
    PEDocumentType.CAPITAL_CALL: CapitalCallSchema,
    PEDocumentType.DISTRIBUTION_NOTICE: DistributionNoticeSchema,
    PEDocumentType.QUARTERLY_REPORT: QuarterlyReportSchema,
    PEDocumentType.FINANCIAL_STATEMENT: FinancialStatementSchema,
    PEDocumentType.SUBSCRIPTION_AGREEMENT: SubscriptionAgreementSchema,
}


# -- Classification Rules --

PE_CLASSIFICATION_RULES: List[ClassificationRule] = [
    ClassificationRule(
        label=PEDocumentType.K1_TAX.value,
        description="Schedule K-1 tax forms from partnerships, showing partner's share of income, deductions, and credits",
        keywords=["schedule k-1", "k-1", "partner's share", "form 1065", "tax year", "partnership income", "ordinary business income"],
    ),
    ClassificationRule(
        label=PEDocumentType.CAPITAL_CALL.value,
        description="Capital call notices requesting investors to fund committed capital",
        keywords=["capital call", "drawdown notice", "call notice", "commitment", "due date", "wire instructions", "capital contribution"],
    ),
    ClassificationRule(
        label=PEDocumentType.DISTRIBUTION_NOTICE.value,
        description="Distribution notices informing investors of fund distributions",
        keywords=["distribution notice", "distribution", "return of capital", "capital gains", "net distribution", "payment"],
    ),
    ClassificationRule(
        label=PEDocumentType.QUARTERLY_REPORT.value,
        description="Quarterly or periodic fund performance reports",
        keywords=["quarterly report", "quarterly update", "fund performance", "irr", "tvpi", "dpi", "portfolio update", "nav"],
    ),
    ClassificationRule(
        label=PEDocumentType.FINANCIAL_STATEMENT.value,
        description="Audited or unaudited financial statements of the fund",
        keywords=["financial statement", "balance sheet", "income statement", "net assets", "audit", "fair value", "partners capital"],
    ),
    ClassificationRule(
        label=PEDocumentType.SUBSCRIPTION_AGREEMENT.value,
        description="Subscription agreements for fund investment",
        keywords=["subscription agreement", "subscription", "commitment", "accredited investor", "qualified purchaser", "erisa"],
    ),
    ClassificationRule(
        label=PEDocumentType.SIDE_LETTER.value,
        description="Side letters providing specific terms for individual investors",
        keywords=["side letter", "supplemental terms", "most favored nation", "mfn", "fee reduction", "co-investment"],
    ),
    ClassificationRule(
        label=PEDocumentType.PPM.value,
        description="Private Placement Memorandum offering documents",
        keywords=["private placement memorandum", "ppm", "offering memorandum", "confidential", "investment strategy", "risk factors"],
    ),
    ClassificationRule(
        label=PEDocumentType.LPA.value,
        description="Limited Partnership Agreement governing fund terms",
        keywords=["limited partnership agreement", "lpa", "partnership agreement", "general partner", "limited partner", "management fee", "carried interest"],
    ),
    ClassificationRule(
        label=PEDocumentType.INVESTOR_LETTER.value,
        description="Letters or communications sent to investors",
        keywords=["dear investor", "dear limited partner", "fund update", "market outlook", "investor letter", "annual letter"],
    ),
    ClassificationRule(
        label=PEDocumentType.NAV_STATEMENT.value,
        description="Net Asset Value statements showing fund or investor account values",
        keywords=["nav statement", "net asset value", "account statement", "unit value", "account balance", "valuation"],
    ),
    ClassificationRule(
        label=PEDocumentType.WIRE_INSTRUCTIONS.value,
        description="Wire transfer instructions for fund transactions",
        keywords=["wire instructions", "wire transfer", "bank name", "aba number", "swift", "account number", "beneficiary"],
    ),
]
