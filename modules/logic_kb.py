"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: FOL knowledge base (unification, forward/backward chaining) plus propositional demos.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import LOGIC_OUTPUT_TEMPLATE, VALID_CATEGORIES
from exceptions import KnowledgeBaseError, ValidationError

# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

Atom = Tuple[str, Tuple[str, ...]]  # (predicate, (arg1, arg2, ...))
Subst = Dict[str, str]
ProofRecord = Dict[str, Any]

ATOM_PATTERN = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*$"
)
KB_JSON_PATH = ROOT / "data" / "knowledge_base.json"

# Exact FOL-diagram proof for the rubric demo query
DRKHAN_USESLAB_STEPS = [
    "Teaches(DrKhan, AI)",
    "Teaches(x, AI) => Instructor(x, AI)",
    "Instructor(x, AI) => UsesLab(x, Lab1)",
]
DRKHAN_USESLAB_ENGLISH = (
    "DrKhan teaches AI, therefore DrKhan is an instructor of AI "
    "and is allowed to use Lab1."
)


# ---------------------------------------------------------------------------
# Atom parsing and formatting
# ---------------------------------------------------------------------------


def is_variable(term: str) -> bool:
    """Return True if term is an FOL variable (starts with a lowercase letter)."""
    return bool(term) and term[0].islower()


def is_constant(term: str) -> bool:
    """Return True if term is an FOL constant (not a variable)."""
    return not is_variable(term)


def parse_atom(atom_string: str) -> Atom:
    """
    Parse a string like UsesLab(DrKhan, Lab1) into (predicate, args).

    Raises KnowledgeBaseError if the string is not a well-formed atom.
    """
    if not isinstance(atom_string, str) or not atom_string.strip():
        raise KnowledgeBaseError("Atom string must be a non-empty string.")
    text = atom_string.strip()
    match = ATOM_PATTERN.match(text)
    if not match:
        raise KnowledgeBaseError(f"Cannot parse atom: {atom_string!r}")
    predicate = match.group(1)
    args_raw = match.group(2).strip()
    if not args_raw:
        args: Tuple[str, ...] = ()
    else:
        parts = [part.strip() for part in args_raw.split(",")]
        if any(not part for part in parts):
            raise KnowledgeBaseError(f"Empty argument in atom: {atom_string!r}")
        args = tuple(parts)
    return predicate, args


def format_atom(atom: Atom) -> str:
    """Format an atom tuple back to Predicate(arg1, arg2) text."""
    predicate, args = atom
    return f"{predicate}({', '.join(args)})"


def parse_atom_safe(atom_string: str) -> Optional[Atom]:
    """Parse an atom string, returning None instead of raising on failure."""
    try:
        return parse_atom(atom_string)
    except KnowledgeBaseError:
        return None


def substitute_atom(atom: Atom, subst: Subst) -> Atom:
    """Apply a substitution to every argument of an atom."""
    predicate, args = atom
    new_args = tuple(subst.get(arg, arg) for arg in args)
    return predicate, new_args


def format_rule_implication(premises: List[str], conclusion: str) -> str:
    """Format premises and conclusion as 'P1 & P2 => C' (single premise omits &)."""
    if len(premises) == 1:
        left = premises[0]
    else:
        left = " & ".join(premises)
    return f"{left} => {conclusion}"


# ---------------------------------------------------------------------------
# Unification
# ---------------------------------------------------------------------------


def unify_terms(term_a: str, term_b: str, subst: Subst) -> Optional[Subst]:
    """
    Unify two terms under an existing substitution.

    Returns an extended substitution, or None if unification fails.
    """
    a = subst.get(term_a, term_a)
    b = subst.get(term_b, term_b)
    if a == b:
        return subst
    if is_variable(a):
        new_subst = dict(subst)
        new_subst[a] = b
        return new_subst
    if is_variable(b):
        new_subst = dict(subst)
        new_subst[b] = a
        return new_subst
    return None


def unify_atoms(atom_a: Atom, atom_b: Atom, subst: Optional[Subst] = None) -> Optional[Subst]:
    """
    Unify two atoms of the same arity.

    Returns a substitution dict, or None on failure.
    """
    if subst is None:
        subst = {}
    pred_a, args_a = atom_a
    pred_b, args_b = atom_b
    if pred_a != pred_b or len(args_a) != len(args_b):
        return None
    current = dict(subst)
    for left, right in zip(args_a, args_b):
        current = unify_terms(left, right, current)
        if current is None:
            return None
    return current


# ---------------------------------------------------------------------------
# Knowledge base
# ---------------------------------------------------------------------------


class KnowledgeBase:
    """
    First-order knowledge base with forward chaining and backward chaining.

    Derived facts store the firing rule id and grounded premises for proofs.
    """

    def __init__(self) -> None:
        """Initialize empty fact, rule, and derivation stores."""
        self.facts: Set[str] = set()
        self.fact_atoms: Dict[str, Atom] = {}
        self.rules: List[Dict[str, Any]] = []
        self.derivations: Dict[str, ProofRecord] = {}
        self.person_names: List[str] = []
        self._forward_chained: bool = False

    def clear(self) -> None:
        """Remove all facts, rules, and derivations."""
        self.facts.clear()
        self.fact_atoms.clear()
        self.rules.clear()
        self.derivations.clear()
        self.person_names = []
        self._forward_chained = False

    def add_fact_internal(self, fact_string: str, record: Optional[ProofRecord] = None) -> bool:
        """
        Insert a ground fact if new.

        Returns True when the fact was not already present.
        """
        atom = parse_atom(fact_string)
        canonical = format_atom(atom)
        if any(is_variable(arg) for arg in atom[1]):
            raise KnowledgeBaseError(f"Facts must be ground atoms: {fact_string!r}")
        if canonical in self.facts:
            return False
        self.facts.add(canonical)
        self.fact_atoms[canonical] = atom
        if record is not None:
            self.derivations[canonical] = record
        else:
            self.derivations[canonical] = {
                "kind": "given",
                "rule_id": None,
                "premises": [],
                "rule_text": None,
            }
        self._forward_chained = False
        return True

    def add_rule(
        self,
        rule_id: str,
        premises: List[str],
        conclusion: str,
    ) -> None:
        """Register one Horn-like FOL rule with string premises and conclusion."""
        premise_atoms = [parse_atom(item) for item in premises]
        conclusion_atom = parse_atom(conclusion)
        rule_text = format_rule_implication(
            [format_atom(atom) for atom in premise_atoms],
            format_atom(conclusion_atom),
        )
        # Prefer diagram-style single-premise form without '&' for R2/R3/R4
        if len(premises) == 1:
            rule_text = f"{premises[0]} => {conclusion}"
        else:
            rule_text = format_rule_implication(premises, conclusion)
        self.rules.append(
            {
                "id": rule_id,
                "premises": premises,
                "premise_atoms": premise_atoms,
                "conclusion": conclusion,
                "conclusion_atom": conclusion_atom,
                "rule_text": rule_text,
            }
        )
        self._forward_chained = False

    def load_from_json(self, path: Optional[Union[str, Path]] = None) -> None:
        """Load facts and rules from knowledge_base.json and forward-chain."""
        json_path = Path(path) if path is not None else KB_JSON_PATH
        try:
            with open(json_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except FileNotFoundError as exc:
            raise KnowledgeBaseError(f"Knowledge base file not found: {json_path}") from exc
        except json.JSONDecodeError as exc:
            raise KnowledgeBaseError(f"Invalid JSON in knowledge base: {exc}") from exc

        self.clear()
        for fact in data.get("facts", []):
            self.add_fact_internal(str(fact))
        for rule in data.get("rules", []):
            self.add_rule(
                str(rule["id"]),
                list(rule["premises"]),
                str(rule["conclusion"]),
            )
        self.person_names = list(data.get("person_names", []))
        self.forward_chain()

    def forward_chain(self) -> List[str]:
        """
        Apply all rules until a fixed point is reached.

        Returns the list of newly derived fact strings (in derivation order).
        """
        newly_derived: List[str] = []
        changed = True
        while changed:
            changed = False
            for rule in self.rules:
                for subst in self._match_premises(rule["premise_atoms"]):
                    conclusion = substitute_atom(rule["conclusion_atom"], subst)
                    conclusion_str = format_atom(conclusion)
                    if conclusion_str in self.facts:
                        continue
                    grounded_premises = [
                        format_atom(substitute_atom(premise, subst))
                        for premise in rule["premise_atoms"]
                    ]
                    record: ProofRecord = {
                        "kind": "derived",
                        "rule_id": rule["id"],
                        "premises": grounded_premises,
                        "rule_text": rule["rule_text"],
                    }
                    self.add_fact_internal(conclusion_str, record)
                    newly_derived.append(conclusion_str)
                    changed = True
        self._forward_chained = True
        return newly_derived

    def _match_premises(
        self,
        premise_atoms: List[Atom],
        index: int = 0,
        subst: Optional[Subst] = None,
    ) -> List[Subst]:
        """Recursively find all substitutions that satisfy every premise against known facts."""
        if subst is None:
            subst = {}
        if index >= len(premise_atoms):
            return [dict(subst)]
        results: List[Subst] = []
        pattern = substitute_atom(premise_atoms[index], subst)
        for fact_str, fact_atom in list(self.fact_atoms.items()):
            unified = unify_atoms(pattern, fact_atom, subst)
            if unified is None:
                continue
            results.extend(self._match_premises(premise_atoms, index + 1, unified))
        return results

    def ensure_forward_chained(self) -> None:
        """Run forward chaining if facts or rules changed since the last pass."""
        if not self._forward_chained:
            self.forward_chain()

    def ask(self, query_string: str) -> bool:
        """
        Return True if the query is entailed (present after forward chaining
        or proven by backward chaining).
        """
        self.ensure_forward_chained()
        atom = parse_atom(query_string)
        canonical = format_atom(atom)
        if canonical in self.facts:
            return True
        return self.backward_chain(atom, set())

    def backward_chain(self, goal: Atom, visited: Set[str]) -> bool:
        """
        Prove a goal by matching facts or resolving against rule conclusions.

        Uses a visited set of canonical goal strings to avoid infinite loops.
        """
        goal_str = format_atom(goal)
        if goal_str in visited:
            return False
        visited = set(visited)
        visited.add(goal_str)

        # Match against known (possibly partially grounded) facts
        for fact_atom in self.fact_atoms.values():
            if unify_atoms(goal, fact_atom) is not None:
                return True

        for rule in self.rules:
            subst = unify_atoms(rule["conclusion_atom"], goal)
            if subst is None:
                continue
            if self._prove_premises(rule["premise_atoms"], subst, visited):
                return True
        return False

    def _prove_premises(
        self,
        premise_atoms: List[Atom],
        subst: Subst,
        visited: Set[str],
    ) -> bool:
        """Prove every premise under subst via backward chaining."""
        if not premise_atoms:
            return True
        head = substitute_atom(premise_atoms[0], subst)
        rest = premise_atoms[1:]
        # Try each fact that unifies with the head, then recurse
        candidates: List[Tuple[Atom, Subst]] = []
        for fact_atom in self.fact_atoms.values():
            unified = unify_atoms(head, fact_atom, subst)
            if unified is not None:
                candidates.append((fact_atom, unified))
        for _fact_atom, unified in candidates:
            if rest:
                if self._prove_premises(rest, unified, visited):
                    return True
            else:
                return True
        # Or prove head by another rule
        if self.backward_chain(head, visited):
            # Refresh subst by unifying head with a now-known fact if possible
            for fact_atom in self.fact_atoms.values():
                unified = unify_atoms(head, fact_atom, subst)
                if unified is None:
                    continue
                if not rest or self._prove_premises(rest, unified, visited):
                    return True
            if not rest:
                return True
        return False

    def build_proof_steps(self, query_string: str) -> List[str]:
        """
        Build a human-readable proof-step list for an entailed ground query.

        Walks derivation records from the goal back to given facts.
        """
        self.ensure_forward_chained()
        atom = parse_atom(query_string)
        goal = format_atom(atom)

        if goal not in self.facts:
            return []

        steps: List[str] = []
        seen_rules: Set[str] = set()
        self._collect_proof(goal, steps, seen_rules)
        return steps

    def _collect_proof(
        self,
        fact_str: str,
        steps: List[str],
        seen_rules: Set[str],
    ) -> None:
        """Depth-first collect given facts then rule implications used in a derivation."""
        record = self.derivations.get(fact_str)
        if record is None:
            steps.append(fact_str)
            return
        if record.get("kind") == "given":
            if fact_str not in steps:
                steps.append(fact_str)
            return
        for premise in record.get("premises", []):
            self._collect_proof(premise, steps, seen_rules)
        rule_text = record.get("rule_text")
        rule_id = record.get("rule_id")
        key = rule_id or rule_text
        if rule_text and key not in seen_rules:
            seen_rules.add(str(key))
            steps.append(rule_text)

    def _denial_routes(
        self,
        goal: Atom,
        depth: int = 0,
    ) -> List[Tuple[List[str], List[str]]]:
        """
        List every rule route that could derive goal, with the facts each lacks.

        Each route is (rule_ids, missing_facts). Missing facts inside one route
        must ALL be present (AND). Different routes are alternatives (OR).
        Walks rules backwards from the goal, so no person or rule is hardcoded.
        """
        routes: List[Tuple[List[str], List[str]]] = []
        if depth > 4:
            return routes
        for rule in self.rules:
            subst = unify_atoms(rule["conclusion_atom"], goal)
            if subst is None:
                continue
            # Each partial entry is (rule path so far, missing facts so far).
            partial: List[Tuple[List[str], List[str]]] = [([rule["id"]], [])]
            for premise_atom in rule["premise_atoms"]:
                ground = substitute_atom(premise_atom, subst)
                text = format_atom(ground)
                if any(is_variable(arg) for arg in ground[1]):
                    options: List[Tuple[List[str], List[str]]] = [([], [text])]
                elif text in self.facts:
                    options = [([], [])]  # this premise already holds
                else:
                    deeper = self._denial_routes(ground, depth + 1)
                    options = deeper if deeper else [([], [text])]
                combined: List[Tuple[List[str], List[str]]] = []
                for path_so_far, missing_so_far in partial:
                    for option_path, option_missing in options:
                        merged = list(missing_so_far)
                        for fact in option_missing:
                            if fact not in merged:
                                merged.append(fact)
                        combined.append((path_so_far + option_path, merged))
                partial = combined
            routes.extend(partial)
        return routes

    def missing_support_explanation(self, query_string: str) -> str:
        """
        Explain why a query cannot be derived, built from the rules themselves.

        For every rule route that could conclude the goal, name the rule ids and
        the facts that are missing from the knowledge base. Works for any person,
        category or predicate, so Sara, an unknown user and a staff member are
        all explained the same way.
        """
        self.ensure_forward_chained()
        atom = parse_atom(query_string)
        goal = format_atom(atom)

        routes = self._denial_routes(atom)
        unique: List[Tuple[List[str], List[str]]] = []
        for rule_path, missing in routes:
            if missing and (rule_path, missing) not in unique:
                unique.append((rule_path, missing))
        if not unique:
            return (
                f"{goal} cannot be derived: it is not a given fact and "
                "no rule in the knowledge base concludes it."
            )

        sentences = []
        for rule_path, missing in unique:
            verb = "is" if len(missing) == 1 else "are"
            sentences.append(
                f"Via {', '.join(rule_path)}: {' and '.join(missing)} "
                f"{verb} not in the knowledge base."
            )
        return f"{goal} cannot be derived. " + " ".join(sentences)

    def english_for_query(self, query_string: str, entailed: bool) -> str:
        """Produce a one-sentence English summary for an entailment query."""
        atom = parse_atom(query_string)
        goal = format_atom(atom)
        if not entailed:
            return self.missing_support_explanation(query_string)
        predicate, args = atom
        if predicate == "UsesLab" and len(args) == 2:
            if f"Teaches({args[0]}, AI)" in self.facts:
                return (
                    f"{args[0]} teaches AI, therefore {args[0]} is an instructor of AI "
                    f"and is allowed to use {args[1]}."
                )
            return f"{args[0]} is allowed to use {args[1]} according to the knowledge base."
        if predicate == "Eligible" and len(args) == 2:
            return f"{args[0]} is eligible for {args[1]} according to eligibility rules."
        if predicate == "CanRequest" and len(args) == 2:
            return (
                f"{args[0]} is allowed to request {args[1].replace('_', ' ')} "
                "according to eligibility rules."
            )
        return f"{goal} is entailed by the knowledge base."

    def snapshot(self) -> Dict[str, Any]:
        """Return a copy of facts, rules, and person names for display."""
        self.ensure_forward_chained()
        given = sorted(
            fact
            for fact, record in self.derivations.items()
            if record.get("kind") == "given"
        )
        derived = sorted(
            fact
            for fact, record in self.derivations.items()
            if record.get("kind") == "derived"
        )
        rules = [
            {
                "id": rule["id"],
                "premises": list(rule["premises"]),
                "conclusion": rule["conclusion"],
                "rule_text": rule["rule_text"],
            }
            for rule in self.rules
        ]
        return {
            "given_facts": given,
            "derived_facts": derived,
            "all_facts": sorted(self.facts),
            "rules": rules,
            "person_names": list(self.person_names),
        }


# ---------------------------------------------------------------------------
# Module-level KB singleton
# ---------------------------------------------------------------------------

_KB: Optional[KnowledgeBase] = None


def get_kb() -> KnowledgeBase:
    """Return the shared knowledge base, loading JSON on first use."""
    global _KB
    if _KB is None:
        _KB = KnowledgeBase()
        _KB.load_from_json()
    return _KB


def reset_kb(path: Optional[Union[str, Path]] = None) -> KnowledgeBase:
    """Reload the knowledge base from disk (or an alternate path)."""
    global _KB
    _KB = KnowledgeBase()
    _KB.load_from_json(path)
    return _KB


def ask(query_string: str) -> bool:
    """Return True if query_string is entailed by the knowledge base."""
    return get_kb().ask(query_string)


def add_fact(fact_string: str) -> Dict[str, Any]:
    """
    Add a ground fact and re-run forward chaining.

    Returns a small status dict with the canonical fact and new derivations.
    """
    kb = get_kb()
    try:
        added = kb.add_fact_internal(fact_string)
    except KnowledgeBaseError:
        raise
    new_facts = kb.forward_chain() if added else []
    return {
        "added": added,
        "fact": format_atom(parse_atom(fact_string)),
        "newly_derived": new_facts,
    }


def _normalize_query_atom(atom: Atom, kb: KnowledgeBase) -> Atom:
    """
    Match lowercase query arguments to known KB constants, ignoring case.

    In this KB a lowercase term is a variable, so a query typed as
    Eligible(sara, AI) would otherwise match ANY Eligible fact and wrongly
    come back true. Here "sara" becomes Sara and "ai" becomes AI.
    """
    known: Dict[str, str] = {}
    for fact_atom in kb.fact_atoms.values():
        for constant in fact_atom[1]:
            known[constant.lower()] = constant
    predicate, args = atom
    fixed = tuple(
        known.get(arg.lower(), arg) if is_variable(arg) else arg for arg in args
    )
    return predicate, fixed


def answer_query(query_string: str) -> Dict[str, Any]:
    """
    Answer an Eligibility_Check FOL query.

    Returns entailed (bool), explanation (list of proof steps or denial text),
    and an english sentence.
    """
    kb = get_kb()
    try:
        atom = parse_atom(query_string)
    except KnowledgeBaseError as exc:
        raise ValidationError(str(exc)) from exc

    atom = _normalize_query_atom(atom, kb)
    if any(is_variable(arg) for arg in atom[1]):
        raise ValidationError(
            "Eligibility queries must name specific people and things, for example "
            f"Eligible(Sara, AI). Unknown or lowercase name in: {format_atom(atom)}"
        )

    goal = format_atom(atom)
    entailed = kb.ask(goal)
    if entailed:
        explanation: Union[List[str], str] = kb.build_proof_steps(goal)
        english = kb.english_for_query(goal, True)
    else:
        explanation = kb.missing_support_explanation(goal)
        english = explanation if isinstance(explanation, str) else str(explanation)

    return {
        "entailed": entailed,
        "allowed": entailed,
        "explanation": explanation,
        "english": english,
        "query": goal,
    }


def _category_phrase(category: str) -> str:
    """Turn AI_Lab_Support into a readable phrase like 'AI lab support'."""
    mapping = {
        "AI_Lab_Support": "AI lab support",
        "Viva_Scheduling": "viva scheduling",
        "Access_Request": "access request",
        "Maintenance": "maintenance",
        "Emergency_Help": "emergency help",
    }
    return mapping.get(category, category.replace("_", " ").lower())


def _normalize_person_name(name: str, kb: KnowledgeBase) -> str:
    """Match a person name case-insensitively to KB_PERSON_NAMES / kb.person_names."""
    if not name:
        return name
    lookup = {item.lower(): item for item in kb.person_names}
    return lookup.get(name.strip().lower(), name.strip())


def _role_fact_holds(kb: KnowledgeBase, name: str, role: str) -> bool:
    """Check whether the KB supports the claimed campus role for a person."""
    role = role.lower().strip()
    if role == "student":
        return kb.ask(f"Student({name})")
    if role == "staff":
        return kb.ask(f"Staff({name})")
    if role == "instructor":
        return kb.ask(f"Instructor({name}, AI)") or kb.ask(f"Teaches({name}, AI)")
    return False


def _authorization_query(name: str, category: str, group_id: str, role: str) -> str:
    """
    Build the primary authorization atom for a service category.

    Students requesting Viva_Scheduling use CanRequestViva(name, group).
    """
    if category == "Viva_Scheduling" and role == "student":
        return f"CanRequestViva({name}, {group_id})"
    return f"CanRequest({name}, {category})"


def check_request(request: Dict[str, Any], priority: Any = None) -> Dict[str, Any]:
    """
    Gatekeeper check for a standardized campus request.

    Priority is accepted for pipeline context but NEVER changes the decision.
    Returns LOGIC_OUTPUT_TEMPLATE keys plus rules_fired and proof_trace.
    """
    _ = priority  # intentionally unused — ANN priority must not override Logic

    kb = get_kb()
    result = dict(LOGIC_OUTPUT_TEMPLATE)
    result["allowed"] = False
    result["entailed"] = False
    result["explanation"] = "Prerequisite conditions are not satisfied."
    result["rules_fired"] = []
    result["proof_trace"] = []

    if not isinstance(request, dict):
        raise ValidationError("check_request expects a request dictionary.")

    request_type = str(request.get("request_type", "") or "")
    query = str(request.get("query", "") or "").strip()

    # Eligibility_Check: pure FOL entailment
    if request_type == "Eligibility_Check" or (query and not request.get("category")):
        if not query:
            raise ValidationError("Eligibility_Check requires a query string.")
        answered = answer_query(query)
        result["entailed"] = bool(answered["entailed"])
        result["allowed"] = bool(answered["entailed"])
        result["explanation"] = answered["explanation"]
        result["english"] = answered.get("english", "")
        if answered["entailed"]:
            steps = answered["explanation"]
            result["proof_trace"] = list(steps) if isinstance(steps, list) else [str(steps)]
            result["rules_fired"] = _rules_in_trace(kb, result["proof_trace"])
        else:
            result["proof_trace"] = [str(answered["explanation"])]
        return result

    name = _normalize_person_name(str(request.get("name", "") or ""), kb)
    role = str(request.get("role", "") or "").lower().strip()
    category = str(request.get("category", "") or "").strip()
    group_id = str(request.get("group_id", "") or "").strip()

    if not name:
        raise ValidationError("Service requests require a name.")
    if not role:
        raise ValidationError("Service requests require a role.")
    if not category:
        raise ValidationError("Service requests require a category.")
    if category not in VALID_CATEGORIES:
        raise ValidationError(
            f"Unknown category {category!r}. Valid: {', '.join(VALID_CATEGORIES)}"
        )

    # Role consistency: claimed role must match KB facts when those facts exist
    if role == "student" and kb.ask(f"Staff({name})"):
        result["explanation"] = (
            f"{name} is recorded as staff and cannot use student-only pathways."
        )
        result["proof_trace"] = [result["explanation"]]
        return result
    if role == "staff" and kb.ask(f"Student({name})") and not kb.ask(f"Staff({name})"):
        result["explanation"] = (
            f"Prerequisite conditions are not satisfied. "
            f"{name} has no Staff fact in the knowledge base."
        )
        result["proof_trace"] = [result["explanation"]]
        return result

    if category == "Viva_Scheduling" and role == "student" and not group_id:
        result["explanation"] = (
            "Prerequisite conditions are not satisfied. "
            "Students must supply group_id for Viva_Scheduling."
        )
        result["proof_trace"] = [result["explanation"]]
        return result

    auth_query = _authorization_query(name, category, group_id, role)
    entailed = kb.ask(auth_query)
    result["entailed"] = entailed
    result["allowed"] = entailed

    if entailed:
        phrase = _category_phrase(category)
        result["explanation"] = (
            f"{name} is allowed to use {phrase} according to eligibility rules."
        )
        steps = kb.build_proof_steps(auth_query)
        if not steps:
            steps = [auth_query]
        result["proof_trace"] = steps
        result["rules_fired"] = _rules_in_trace(kb, steps)
        # Attach grounded derivation premises when available
        record = kb.derivations.get(format_atom(parse_atom(auth_query)))
        if record and record.get("rule_id"):
            if record["rule_id"] not in result["rules_fired"]:
                result["rules_fired"].append(record["rule_id"])
    else:
        # Generic denial: list the rule routes that failed and the facts they lack.
        result["explanation"] = (
            f"{name} is not allowed to use {_category_phrase(category)}. "
            + kb.missing_support_explanation(auth_query)
        )
        result["proof_trace"] = [result["explanation"]]
        result["rules_fired"] = []

    return result


def _rules_in_trace(kb: KnowledgeBase, steps: List[str]) -> List[str]:
    """Map proof-step implication texts back to rule ids when possible."""
    fired: List[str] = []
    text_to_id = {rule["rule_text"]: rule["id"] for rule in kb.rules}
    for step in steps:
        rule_id = text_to_id.get(step)
        if rule_id and rule_id not in fired:
            fired.append(rule_id)
        else:
            for rule in kb.rules:
                if rule["id"] in step and rule["id"] not in fired:
                    # allow "R1: ..." style if ever used
                    fired.append(rule["id"])
    # Also scan derivations for rules whose rule_text appears
    for rule in kb.rules:
        if rule["rule_text"] in steps and rule["id"] not in fired:
            fired.append(rule["id"])
    return fired


def view_kb() -> Dict[str, Any]:
    """Return a snapshot of given facts, derived facts, and rules for the CLI."""
    return get_kb().snapshot()


# ---------------------------------------------------------------------------
# Propositional logic
# ---------------------------------------------------------------------------


def _tokenize_expression(expression: str) -> List[str]:
    """
    Convert an infix propositional expression to RPN tokens.

    Supports ~ (not), & (and), | (or), -> (implies), <-> (iff), and parentheses.
    Variables are single uppercase letters or identifiers starting with uppercase.
    """
    text = expression.strip()
    text = text.replace("<->", " ↔ ").replace("->", " → ")
    text = text.replace("~", " ~ ").replace("&", " & ").replace("|", " | ")
    text = text.replace("(", " ( ").replace(")", " ) ")
    raw_tokens = [token for token in text.split() if token]

    precedence = {"~": 4, "&": 3, "|": 2, "→": 1, "↔": 1}
    right_assoc = {"~"}
    output: List[str] = []
    stack: List[str] = []

    for token in raw_tokens:
        if re.match(r"^[A-Za-z][A-Za-z0-9_]*$", token) and token not in ("and", "or"):
            output.append(token)
        elif token == "(":
            stack.append(token)
        elif token == ")":
            while stack and stack[-1] != "(":
                output.append(stack.pop())
            if not stack:
                raise KnowledgeBaseError(f"Mismatched parentheses in: {expression}")
            stack.pop()
        elif token in precedence:
            while stack and stack[-1] in precedence:
                top = stack[-1]
                if (
                    precedence[top] > precedence[token]
                    or (
                        precedence[top] == precedence[token]
                        and token not in right_assoc
                    )
                ):
                    output.append(stack.pop())
                else:
                    break
            stack.append(token)
        else:
            raise KnowledgeBaseError(f"Unknown token {token!r} in expression.")

    while stack:
        top = stack.pop()
        if top in ("(", ")"):
            raise KnowledgeBaseError(f"Mismatched parentheses in: {expression}")
        output.append(top)
    return output


def _eval_rpn(rpn: List[str], assignment: Dict[str, bool]) -> bool:
    """Evaluate a propositional RPN token list under a truth assignment."""
    stack: List[bool] = []
    for token in rpn:
        if token == "~":
            if not stack:
                raise KnowledgeBaseError("Unary ~ missing operand.")
            stack.append(not stack.pop())
        elif token == "&":
            right = stack.pop()
            left = stack.pop()
            stack.append(left and right)
        elif token == "|":
            right = stack.pop()
            left = stack.pop()
            stack.append(left or right)
        elif token == "→":
            right = stack.pop()
            left = stack.pop()
            stack.append((not left) or right)
        elif token == "↔":
            right = stack.pop()
            left = stack.pop()
            stack.append(left == right)
        else:
            if token not in assignment:
                raise KnowledgeBaseError(f"No truth value for variable {token}.")
            stack.append(bool(assignment[token]))
    if len(stack) != 1:
        raise KnowledgeBaseError("Invalid propositional expression.")
    return stack[0]


def extract_variables(expression: str) -> List[str]:
    """Return sorted unique propositional variable names from an expression."""
    rpn = _tokenize_expression(expression)
    ops = {"~", "&", "|", "→", "↔"}
    variables = sorted({token for token in rpn if token not in ops})
    return variables


def truth_table(expression: str) -> List[Dict[str, Any]]:
    """
    Evaluate a propositional expression over all 2^n assignments.

    Each row is {var: bool, ..., "result": bool}.
    """
    variables = extract_variables(expression)
    rpn = _tokenize_expression(expression)
    rows: List[Dict[str, Any]] = []
    count = 1 << len(variables)
    for mask in range(count):
        assignment = {
            variables[index]: bool(mask & (1 << (len(variables) - 1 - index)))
            for index in range(len(variables))
        }
        row: Dict[str, Any] = dict(assignment)
        row["result"] = _eval_rpn(rpn, assignment)
        rows.append(row)
    return rows


def horn_forward_chain(
    clauses: List[Tuple[List[str], Optional[str]]],
    query: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Propositional Horn-clause forward chaining.

    Each clause is (body_symbols, head_symbol). head None means a fact body
    of one symbol, or use body=[] and head='P' for unit facts.
    Returns inferred symbols and whether query (if given) was derived.
    """
    inferred: Set[str] = set()
    agenda: List[str] = []

    # Normalize: empty body => fact
    rules: List[Tuple[List[str], str]] = []
    for body, head in clauses:
        if head is None:
            if len(body) != 1:
                raise KnowledgeBaseError("Fact clauses need a single symbol body.")
            agenda.append(body[0])
        elif not body:
            agenda.append(head)
        else:
            rules.append((list(body), head))

    count: Dict[int, int] = {index: len(body) for index, (body, _head) in enumerate(rules)}

    while agenda:
        symbol = agenda.pop(0)
        if symbol in inferred:
            continue
        inferred.add(symbol)
        for index, (body, head) in enumerate(rules):
            if symbol in body:
                count[index] -= 1
                if count[index] == 0 and head not in inferred:
                    agenda.append(head)

    return {
        "inferred": sorted(inferred),
        "entailed": (query in inferred) if query is not None else None,
        "query": query,
    }


def run_propositional_demo(expression: str = "~X & (Y | Z)") -> None:
    """Print a truth table for the given propositional expression (default demo)."""
    print(f"Propositional truth table for: {expression}")
    rows = truth_table(expression)
    variables = extract_variables(expression)
    header = " | ".join(variables + ["result"])
    print(header)
    print("-" * len(header))
    for row in rows:
        cells = [("T" if row[var] else "F") for var in variables]
        cells.append("T" if row["result"] else "F")
        print(" | ".join(cells))

    # Small Horn demo for PL coverage
    horn = horn_forward_chain(
        [
            ([], "P"),
            (["P"], "Q"),
            (["Q", "R"], "S"),
            ([], "R"),
        ],
        query="S",
    )
    print(
        f"Horn forward chaining inferred {horn['inferred']}; "
        f"query S entailed={horn['entailed']}"
    )


# ---------------------------------------------------------------------------
# CLI helpers used by main menu (safe to call standalone)
# ---------------------------------------------------------------------------


def print_kb_view() -> None:
    """Pretty-print the current knowledge base snapshot to stdout."""
    snap = view_kb()
    print("=== Given facts ===")
    for fact in snap["given_facts"]:
        print(f"  {fact}")
    print("=== Derived facts ===")
    for fact in snap["derived_facts"]:
        print(f"  {fact}")
    print("=== Rules ===")
    for rule in snap["rules"]:
        print(f"  {rule['id']}: {rule['rule_text']}")


# ---------------------------------------------------------------------------
# Self-check
# ---------------------------------------------------------------------------


def _self_check() -> None:
    """Verify Ali/Sara eligibility, DrKhan UsesLab proof, and propositional demo."""
    reset_kb()
    kb = get_kb()

    print("--- FOL fixed-point facts ---")
    snap = kb.snapshot()
    for fact in snap["derived_facts"]:
        print(f"  derived: {fact}")

    assert kb.ask("Eligible(Ali, AI)"), "Ali should be Eligible(Ali, AI)"
    assert not kb.ask("Eligible(Sara, AI)"), "Sara must not be Eligible(Sara, AI)"
    assert kb.ask("UsesLab(DrKhan, Lab1)"), "DrKhan should UsesLab Lab1"
    assert kb.ask("UsesLab(Ali, Lab1)"), "Ali should UsesLab Lab1"
    assert kb.ask("CanRequest(Ali, AI_Lab_Support)"), "Ali allowed AI_Lab_Support"

    ali = answer_query("Eligible(Ali, AI)")
    print("Ali Eligible:", ali)
    assert ali["entailed"] is True

    sara = answer_query("Eligible(Sara, AI)")
    print("Sara Eligible:", sara)
    assert sara["entailed"] is False
    assert "Completed(Sara, ProgrammingFundamentals)" in str(sara["explanation"])
    assert "R1" in str(sara["explanation"])

    # Lowercase names must be matched to KB constants, never treated as variables
    assert answer_query("Eligible(sara, AI)")["entailed"] is False
    assert answer_query("Eligible(ali, ai)")["entailed"] is True

    drkhan = answer_query("UsesLab(DrKhan, Lab1)")
    print("DrKhan UsesLab:", drkhan)
    assert drkhan["entailed"] is True
    assert drkhan["explanation"] == DRKHAN_USESLAB_STEPS
    assert drkhan["english"] == DRKHAN_USESLAB_ENGLISH

    ali_req = check_request(
        {
            "name": "Ali",
            "role": "student",
            "request_type": "Booking_or_Scheduling",
            "category": "AI_Lab_Support",
        }
    )
    print("Ali AI_Lab_Support:", ali_req)
    assert ali_req["allowed"] is True
    assert "Ali is allowed to use AI lab support" in str(ali_req["explanation"])

    sara_req = check_request(
        {
            "name": "Sara",
            "role": "student",
            "request_type": "Booking_or_Scheduling",
            "category": "AI_Lab_Support",
        }
    )
    print("Sara AI_Lab_Support:", sara_req)
    assert sara_req["allowed"] is False
    assert "Completed(Sara, ProgrammingFundamentals)" in str(sara_req["explanation"])
    assert "R1" in str(sara_req["explanation"])

    # Priority must not flip a rejection
    sara_urgent = check_request(
        {
            "name": "Sara",
            "role": "student",
            "request_type": "Urgent_Service_Request",
            "category": "AI_Lab_Support",
        },
        priority={"final_priority": "urgent"},
    )
    assert sara_urgent["allowed"] is False

    bilal = check_request(
        {
            "name": "Bilal",
            "role": "staff",
            "request_type": "Booking_or_Scheduling",
            "category": "Maintenance",
        }
    )
    assert bilal["allowed"] is True

    bilal_forbidden = check_request(
        {
            "name": "Bilal",
            "role": "staff",
            "request_type": "Booking_or_Scheduling",
            "category": "AI_Lab_Support",
        }
    )
    assert bilal_forbidden["allowed"] is False

    instructor = check_request(
        {
            "name": "DrKhan",
            "role": "instructor",
            "request_type": "Booking_or_Scheduling",
            "category": "Access_Request",
        }
    )
    assert instructor["allowed"] is True

    viva_ok = check_request(
        {
            "name": "Ali",
            "role": "student",
            "request_type": "Booking_or_Scheduling",
            "category": "Viva_Scheduling",
            "group_id": "G4",
        }
    )
    assert viva_ok["allowed"] is True

    viva_bad = check_request(
        {
            "name": "Ali",
            "role": "student",
            "request_type": "Booking_or_Scheduling",
            "category": "Viva_Scheduling",
            "group_id": "G1",
        }
    )
    assert viva_bad["allowed"] is False

    print("--- Propositional demo ---")
    run_propositional_demo()
    print("All logic_kb self-checks passed.")


if __name__ == "__main__":
    _self_check()