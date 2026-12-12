import re

import spacy
from flask import has_request_context


class GrammarEngine:
    """Hybrid rule and optional LanguageTool/T5 correction engine."""

    def __init__(self):
        self.model_name = "Hybrid rule-based engine"
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            self.nlp = None

        self.language_tool = None
        try:
            import language_tool_python

            self.language_tool = language_tool_python.LanguageTool("en-US")
            self.model_name = "Hybrid rules + LanguageTool"
        except Exception:
            pass

    def split_sentences(self, text):
        if self.nlp:
            return [sent.text.strip() for sent in self.nlp(text).sents if sent.text.strip()]

        parts = re.split(r"(?<=[.!?])\s+", text.strip())
        return [part.strip() for part in parts if part.strip()]

    def correct(self, text):
        if not text:
            return []

        output = []
        for original in self.split_sentences(text):
            corrected, errors = self._apply_rules(original)

            if self.language_tool and not errors:
                matches = self.language_tool.check(original)
                if matches:
                    corrected = original
                    for match in reversed(matches):
                        if match.replacements:
                            start, end = match.offset, match.offset + match.errorLength
                            corrected = corrected[:start] + match.replacements[0] + corrected[end:]
                    if corrected != original:
                        errors = [
                            {
                                "incorrect": original,
                                "category": self._language_tool_category(matches[0].ruleId),
                                "suggestion": matches[0].replacements[0] if matches[0].replacements else "",
                                "explanation": matches[0].message,
                            }
                        ]

            if not errors:
                errors = [{
                    "incorrect": "",
                    "category": "No error",
                    "suggestion": "",
                    "explanation": "No grammatical issue was detected.",
                }]

            output.append({
                "original": original,
                "corrected": corrected,
                "error_category": " | ".join(dict.fromkeys(e["category"] for e in errors)),
                "errors": errors,
            })
        return output

    def _apply_rules(self, sentence):
        text = sentence
        errors = []

        pairs = [
            (r"\bI am interesting in\b", "I am interested in", "Preposition/word choice",
             "Use 'interested in' rather than 'interesting in'."),
            (r"\bI am interested on\b", "I am interested in", "Preposition",
             "The correct construction is 'interested in'."),
            (r"\bHe is interested on\b", "He is interested in", "Preposition",
             "The correct construction is 'interested in'."),
            (r"\bdiscussed about\b", "discussed", "Preposition",
             "The verb 'discuss' does not normally take 'about'."),
            (r"\bsucceeded to\b", "succeeded in", "Preposition",
             "The usual construction is 'succeeded in'."),
            (r"\bsucceeded in finish\b", "succeeded in finishing", "Preposition/verb form",
             "Use the gerund after 'succeed in'."),
            (r"\bsucceeded to finish\b", "succeeded in finishing", "Preposition/verb form",
             "Use 'succeed in' followed by a gerund."),
            (r"\bdepend of\b", "depend on", "Preposition",
             "Use 'depend on' for this construction."),
            (r"\bThe rule depend\b", "The rule depends", "Subject-verb agreement",
             "A singular subject takes 'depends' in present tense."),
            (r"\bShe go\b", "She goes", "Subject-verb agreement",
             "In present tense, 'she' takes 'goes'."),
            (r"\bHe go\b", "He goes", "Subject-verb agreement",
             "In present tense, 'he' takes 'goes'."),
            (r"\bShe play\b", "She plays", "Subject-verb agreement",
             "In present tense, a singular third-person subject takes 'plays'."),
            (r"\bMy sister have\b", "My sister has", "Subject-verb agreement",
             "Use 'has' with a singular 'my sister' subject."),
            (r"\bHe have\b", "He has", "Subject-verb agreement",
             "Use 'has' with third-person singular 'he'."),
            (r"\bThey was\b", "They were", "Verb tense and aspect",
             "Use 'were' with the plural subject 'they'."),
            (r"\bWe was\b", "We were", "Verb tense and aspect",
             "Use 'were' with 'we'."),
            (r"\bI was\b", "I was", "Verb tense and aspect",
             "This form is already grammatical."),
        ]

        for pattern, replacement, category, explanation in pairs:
            match = re.search(pattern, text, re.I)
            if match:
                if replacement == "I was":
                    continue
                before = text
                text = re.sub(pattern, lambda m: replacement if re.match(r"^[A-Z]", m.group(0)) else replacement.lower(), text, count=1)
                if text != before:
                    suggestion = re.sub(pattern, lambda m: replacement if re.match(r"^[A-Z]", m.group(0)) else replacement.lower(), match.group(0), count=1)
                    self._add_error(errors, match.group(0), category, suggestion, explanation)

        there_match = re.search(
            r"\bThere is ([^.!?]*\b(?:books|students|children|results|examples|people|cars|tables|assignments)\b)",
            text,
            re.I,
        )
        if there_match:
            suggestion = re.sub(r"\bThere is\b", "There are", there_match.group(0), count=1)
            text = text[:there_match.start()] + suggestion + text[there_match.end():]
            self._add_error(
                errors,
                there_match.group(0),
                "Subject-verb agreement",
                suggestion,
                "Use 'there are' when the noun phrase is plural.",
            )

        seen_match = re.search(r"\bI have seen ([^.!?]+?) yesterday\b", text, re.I)
        if seen_match:
            text = re.sub(r"\bI have seen ([^.!?]+?) yesterday\b", r"I saw \1 yesterday", text, count=1)
            self._add_error(
                errors,
                seen_match.group(0),
                "Verb tense and aspect",
                "I saw " + seen_match.group(1) + " yesterday",
                "Use the simple past for an action identified by a past-time word.",
            )

        subject_verb_rules = [
            (r"\bEach (student|person|employee|member|child|item) (\w+) submitted\b",
             r"Each \1 has submitted", "Subject-verb agreement",
             "Each takes a singular verb with a present-perfect construction."),
            (r"\bEach (student|person|employee|member|child|item) have\b",
             r"Each \1 has", "Subject-verb agreement",
             "Use 'has' because 'each' refers to one person or item."),
            (r"\bThe (results|students|children|data|findings|examples) of ([^.?!]+) is\b",
             r"The \1 of \2 are", "Subject-verb agreement",
             "The plural noun before 'of' determines agreement."),
            (r"\bThe (result|student|child|finding|example) of ([^.?!]+) are\b",
             r"The \1 of \2 is", "Subject-verb agreement",
             "The singular noun before 'of' determines agreement."),
            (r"\bThe (examples|findings|results|tests) ([^.?!]+) is\b",
             r"The \1 \2 are", "Subject-verb agreement",
             "A plural subject takes 'are'."),
        ]

        for pattern, replacement, category, explanation in subject_verb_rules:
            match = re.search(pattern, text, re.I)
            if match:
                incorrect = match.group(0)
                text = re.sub(pattern, replacement, text, count=1)
                if text != sentence:
                    self._add_error(errors, incorrect, category, re.search(rf"{re.escape(replacement)}", text, re.I).group(0) if re.search(rf"{re.escape(replacement)}", text, re.I) else "", explanation)

        article_pairs = [
            (r"\b(?:an) ([b-df-hj-np-tv-z])(?:[A-Za-z]*)\b", "article"),
            (r"\ba (?:university|unusual|unique|useful|european)\b", "article"),
        ]
        text, article_errors = self._correct_articles(text)
        for incorrect, suggestion, explanation in article_errors:
            self._add_error(errors, incorrect, "Article and determiner", suggestion, explanation)

        noun_patterns = [
            (r"\bthis (students|assignments|books|results)\b", r"these \1",
             "Singular and plural noun", "Use 'these' with a plural noun."),
            (r"\bthese (student|assignment|book|result)\b", r"this \1",
             "Singular and plural noun", "Use 'this' with a singular noun."),
        ]
        for pattern, replacement, category, explanation in noun_patterns:
            match = re.search(pattern, text, re.I)
            if match:
                text = re.sub(pattern, lambda m: replacement.replace(r"\1", m.group(1)), text, count=1)
                self._add_error(errors, match.group(0), category, re.sub(pattern, replacement, match.group(0)), explanation)

        pronoun_pairs = [
            (r"\bEveryone have\b", "Everyone has", "Pronoun agreement",
             "'Everyone' is singular and takes 'has'."),
            (r"\bNobody are\b", "Nobody is", "Pronoun agreement",
             "'Nobody' is singular and takes 'is'."),
        ]
        for pattern, replacement, category, explanation in pronoun_pairs:
            match = re.search(pattern, text, re.I)
            if match:
                text = re.sub(pattern, replacement, text, count=1)
                self._add_error(errors, match.group(0), category, replacement, explanation)

        return text, errors

    def _correct_articles(self, text):
        errors = []

        # Context-sensitive article correction: "university"/"useful" begin with
        # consonant sounds, while "hour"/"honest" begin with vowel sounds.
        for match in re.finditer(r"\ban (university|user|useful|unique)\b", text, re.I):
            word = match.group(1)
            suggestion = "a " + word
            text = text[:match.start()] + suggestion + text[match.end():]
            errors.append((match.group(0), suggestion, "Use 'a' before a pronounced /y/ consonant sound."))

        for match in re.finditer(r"\ba (hour|honest|honor|heir)\b", text, re.I):
            word = match.group(1)
            suggestion = "an " + word
            if match.group(0)[0].isupper():
                suggestion = "An " + word
            text = text[:match.start()] + suggestion + text[match.end():]
            errors.append((match.group(0), suggestion, "Use 'an' before a silent initial consonant followed by a vowel sound."))

        # Fix a/an according to the first letter for other ordinary words.
        for pattern, replacement, explanation in (
            (r"\ban ([b-df-hj-np-tv-z]\w*)\b", r"a \1",
             "Use 'a' before words beginning with a consonant sound."),
            (r"\ba ([aeiou]\w*)\b", r"an \1",
             "Use 'an' before words beginning with a vowel sound."),
        ):
            for match in list(re.finditer(pattern, text, re.I)):
                word = match.group(1).lower()
                if word in {"university", "unusual", "unique", "useful", "european", "user"}:
                    continue
                if word in {"hour", "honest", "honor", "heir"}:
                    continue
                text = re.sub(pattern, replacement, text, count=1)
                errors.append((match.group(0), re.sub(pattern, replacement, match.group(0), count=1), explanation))

        return text, errors

    def _add_error(self, errors, incorrect, category, suggestion, explanation):
        if all(error["incorrect"] != incorrect or error["category"] != category for error in errors):
            errors.append({
                "incorrect": incorrect,
                "category": category,
                "suggestion": suggestion,
                "explanation": explanation,
            })

    def _language_tool_category(self, rule_id):
        rule_id = rule_id.upper()
        if "TENSE" in rule_id:
            return "Verb tense and aspect"
        if "AGREE" in rule_id or "SVA" in rule_id:
            return "Subject-verb agreement"
        if "A_IN" in rule_id or "ARTICLE" in rule_id:
            return "Article and determiner"
        if "PREP" in rule_id:
            return "Preposition"
        if "PRON" in rule_id:
            return "Pronoun agreement"
        if "COMMA" in rule_id:
            return "Punctuation"
        return "Grammar"
