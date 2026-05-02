import re
from typing import List, Dict, Tuple
from collections import Counter

from config import (
    TicketCategory,
    CATEGORY_KEYWORDS,
    PROCESS_GROUPS
)
from models import ClassificationResult


class ClassificationEngine:
    def __init__(self):
        self.category_keywords = CATEGORY_KEYWORDS
        self.process_groups = PROCESS_GROUPS
        self._compile_keyword_patterns()

    def _compile_keyword_patterns(self):
        self.keyword_patterns: Dict[TicketCategory, List[re.Pattern]] = {}
        for category, keywords in self.category_keywords.items():
            patterns = []
            for keyword in keywords:
                escaped_keyword = re.escape(keyword)
                pattern = re.compile(escaped_keyword, re.IGNORECASE)
                patterns.append(pattern)
            self.keyword_patterns[category] = patterns

    def _extract_matched_keywords(self, text: str, patterns: List[re.Pattern]) -> List[str]:
        matched = []
        for pattern in patterns:
            matches = pattern.findall(text)
            if matches:
                matched.extend(matches)
        return list(set(matched))

    def _calculate_category_score(
        self, 
        text: str, 
        patterns: List[re.Pattern]
    ) -> Tuple[float, List[str]]:
        matched_keywords = self._extract_matched_keywords(text, patterns)
        matched_count = len(matched_keywords)
        
        total_keywords = len(patterns)
        if total_keywords == 0:
            return 0.0, []
        
        score = matched_count / total_keywords
        return score, matched_keywords

    def classify(
        self, 
        title: str, 
        description: str = ""
    ) -> ClassificationResult:
        combined_text = f"{title} {description}"
        
        category_scores: Dict[TicketCategory, Tuple[float, List[str]]] = {}
        
        for category, patterns in self.keyword_patterns.items():
            score, matched_keywords = self._calculate_category_score(combined_text, patterns)
            category_scores[category] = (score, matched_keywords)
        
        best_category = TicketCategory.OTHER
        best_score = 0.0
        best_matched_keywords: List[str] = []
        
        for category, (score, matched_keywords) in category_scores.items():
            if score > best_score:
                best_score = score
                best_category = category
                best_matched_keywords = matched_keywords
            elif score == best_score and score > 0:
                if len(matched_keywords) > len(best_matched_keywords):
                    best_category = category
                    best_matched_keywords = matched_keywords
        
        assigned_group = self.process_groups.get(best_category, self.process_groups[TicketCategory.OTHER])
        
        return ClassificationResult(
            category=best_category,
            confidence=best_score if best_score > 0 else 0.5,
            matched_keywords=best_matched_keywords,
            assigned_group=assigned_group
        )

    def classify_with_details(
        self, 
        title: str, 
        description: str = ""
    ) -> Tuple[ClassificationResult, Dict[TicketCategory, float]]:
        combined_text = f"{title} {description}"
        
        category_scores: Dict[TicketCategory, float] = {}
        all_matched_keywords: Dict[TicketCategory, List[str]] = {}
        
        for category, patterns in self.keyword_patterns.items():
            score, matched_keywords = self._calculate_category_score(combined_text, patterns)
            category_scores[category] = score
            all_matched_keywords[category] = matched_keywords
        
        best_category = TicketCategory.OTHER
        best_score = 0.0
        best_matched_keywords: List[str] = []
        
        for category, score in category_scores.items():
            if score > best_score:
                best_score = score
                best_category = category
                best_matched_keywords = all_matched_keywords[category]
        
        assigned_group = self.process_groups.get(best_category, self.process_groups[TicketCategory.OTHER])
        
        result = ClassificationResult(
            category=best_category,
            confidence=best_score if best_score > 0 else 0.5,
            matched_keywords=best_matched_keywords,
            assigned_group=assigned_group
        )
        
        return result, category_scores


classification_engine = ClassificationEngine()
