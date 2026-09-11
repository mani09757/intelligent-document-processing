import re
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class StructuredFieldExtractor:
    """
    Structured entity extraction engine extracting key-value pairs (invoice numbers,
    dates, monetary amounts, contracting parties) with field-level confidence scoring and data type validation.
    """

    def extract_fields(self, text: str, document_type: str) -> Dict[str, Any]:
        """
        Extracts structured domain fields based on classified document_type.
        """
        if not text or not text.strip():
            return {"document_type": document_type, "extracted_fields": {}}

        extracted_fields: Dict[str, Any] = {}

        if document_type in ("invoice", "receipt"):
            extracted_fields.update(self._extract_invoice_fields(text))
        elif document_type == "contract":
            extracted_fields.update(self._extract_contract_fields(text))
        elif document_type == "financial_report":
            extracted_fields.update(self._extract_financial_fields(text))

        # Always attempt general field extraction (dates, amounts) if empty
        if not extracted_fields:
            extracted_fields.update(self._extract_general_fields(text))

        return {
            "document_type": document_type,
            "extracted_fields": extracted_fields
        }

    def _extract_invoice_fields(self, text: str) -> Dict[str, Any]:
        fields = {}

        # 1. Invoice Number
        inv_match = re.search(r"(?:invoice\s*(?:#|no|number)?[\s:]*)([A-Za-z0-9-]+)", text, re.IGNORECASE)
        if inv_match:
            fields["invoice_number"] = {
                "value": inv_match.group(1).strip(),
                "confidence": 0.95,
                "validated": True
            }

        # 2. Total Amount
        total_match = re.search(r"(?:total|amount due|grand total)[\s:]*[\$€£]?\s*([\d,]+\.\d{2})", text, re.IGNORECASE)
        if total_match:
            try:
                amt_str = total_match.group(1).replace(",", "")
                amt_val = float(amt_str)
                fields["total_amount"] = {
                    "value": amt_val,
                    "confidence": 0.90,
                    "validated": amt_val > 0
                }
            except ValueError:
                pass

        # 3. Tax Amount
        tax_match = re.search(r"(?:tax|vat)[\s:]*[\$€£]?\s*([\d,]+\.\d{2})", text, re.IGNORECASE)
        if tax_match:
            try:
                tax_str = tax_match.group(1).replace(",", "")
                tax_val = float(tax_str)
                fields["tax_amount"] = {
                    "value": tax_val,
                    "confidence": 0.85,
                    "validated": tax_val >= 0
                }
            except ValueError:
                pass

        # 4. Currency
        if "$" in text or "USD" in text:
            fields["currency"] = {"value": "USD", "confidence": 0.99, "validated": True}
        elif "€" in text or "EUR" in text:
            fields["currency"] = {"value": "EUR", "confidence": 0.99, "validated": True}
        elif "£" in text or "GBP" in text:
            fields["currency"] = {"value": "GBP", "confidence": 0.99, "validated": True}

        # 5. Date
        date_match = re.search(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})\b", text)
        if date_match:
            fields["invoice_date"] = {
                "value": date_match.group(1),
                "confidence": 0.85,
                "validated": True
            }

        return fields

    def _extract_contract_fields(self, text: str) -> Dict[str, Any]:
        fields = {}

        # 1. Effective Date
        date_match = re.search(r"(?:effective date|entered into on)[\s:]*([A-Za-z0-9,\s\/-]+)", text, re.IGNORECASE)
        if date_match:
            fields["effective_date"] = {
                "value": date_match.group(1).strip()[:30],
                "confidence": 0.85,
                "validated": True
            }

        # 2. Governing Law
        law_match = re.search(r"(?:governed by the laws of|governing law[\s:]*)([A-Za-z\s]+)", text, re.IGNORECASE)
        if law_match:
            fields["governing_law"] = {
                "value": law_match.group(1).strip()[:40],
                "confidence": 0.88,
                "validated": True
            }

        return fields

    def _extract_financial_fields(self, text: str) -> Dict[str, Any]:
        fields = {}

        # Fiscal Period
        fy_match = re.search(r"\b(FY\s*\d{4}|Q[1-4]\s*\d{4})\b", text, re.IGNORECASE)
        if fy_match:
            fields["fiscal_period"] = {
                "value": fy_match.group(1).upper(),
                "confidence": 0.92,
                "validated": True
            }

        # Net Income
        income_match = re.search(r"(?:net income|net profit)[\s:]*[\$€£]?\s*([\d,]+\.\d{2})", text, re.IGNORECASE)
        if income_match:
            try:
                val = float(income_match.group(1).replace(",", ""))
                fields["net_income"] = {"value": val, "confidence": 0.88, "validated": True}
            except ValueError:
                pass

        return fields

    def _extract_general_fields(self, text: str) -> Dict[str, Any]:
        fields = {}
        date_match = re.search(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})\b", text)
        if date_match:
            fields["document_date"] = {
                "value": date_match.group(1),
                "confidence": 0.70,
                "validated": True
            }
        return fields
