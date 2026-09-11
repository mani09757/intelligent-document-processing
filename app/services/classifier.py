import re
import logging
from typing import List, Dict
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class ClassificationResult(BaseModel):
    document_type: str
    confidence_score: float
    matched_keywords: List[str]


DOCUMENT_TYPE_KEYWORDS: Dict[str, List[str]] = {
    "invoice": [
        r"\binvoice\b", r"\bbill to\b", r"\binvoice number\b", r"\binvoice #\b",
        r"\bamount due\b", r"\bpayment terms\b", r"\bdue date\b", r"\bvat #\b", r"\btax id\b"
    ],
    "contract": [
        r"\bagreement\b", r"\bcontract\b", r"\bparties\b", r"\bhereby agree\b",
        r"\bterms and conditions\b", r"\bgoverning law\b", r"\bnon-disclosure\b",
        r"\bin witness whereof\b", r"\btermination\b"
    ],
    "receipt": [
        r"\breceipt\b", r"\btransaction #\b", r"\bcash\b", r"\bchange due\b",
        r"\bstore #\b", r"\bmerchant\b", r"\bthank you for shopping\b", r"\bsubtotal\b"
    ],
    "financial_report": [
        r"\bbalance sheet\b", r"\bcash flow\b", r"\bfiscal year\b", r"\bnet income\b",
        r"\bgross margin\b", r"\bannual report\b", r"\boperating expense\b", r"\bprofit and loss\b"
    ]
}


class DocumentClassifier:
    """
    Classification engine utilizing regular expression pattern matching and keyword density scoring
    to classify unstructured document text into target domain document categories.
    """

    def classify(self, text: str) -> ClassificationResult:
        """
        Classifies input text into invoice, contract, receipt, financial_report, or general.
        Calculates a normalized confidence score between 0.0 and 1.0.
        """
        if not text or not text.strip():
            return ClassificationResult(
                document_type="general",
                confidence_score=0.0,
                matched_keywords=[]
            )

        lower_text = text.lower()
        type_scores: Dict[str, float] = {}
        type_matches: Dict[str, List[str]] = {}

        for doc_type, patterns in DOCUMENT_TYPE_KEYWORDS.items():
            matches = []
            score = 0.0
            for pattern in patterns:
                found = re.findall(pattern, lower_text)
                if found:
                    matches.append(found[0])
                    score += len(found) * 1.5  # Weight per keyword occurrence

            type_scores[doc_type] = score
            type_matches[doc_type] = matches

        # Find highest scoring category
        best_type = max(type_scores, key=type_scores.get)
        best_score = type_scores[best_type]

        if best_score == 0.0:
            return ClassificationResult(
                document_type="general",
                confidence_score=0.5,
                matched_keywords=[]
            )

        # Normalize score into a confidence probability (cap at 0.98)
        confidence = min(0.5 + (best_score * 0.1), 0.98)

        return ClassificationResult(
            document_type=best_type,
            confidence_score=round(confidence, 2),
            matched_keywords=list(set(type_matches[best_type]))
        )
