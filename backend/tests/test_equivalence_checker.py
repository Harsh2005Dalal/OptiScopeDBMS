import pytest
from app.services.equivalence_checker import EquivalenceChecker

def test_identical_results():
    base = [[1, "Alice", 100.50], [2, "Bob", 200.75]]
    cand = [[1, "Alice", 100.50], [2, "Bob", 200.75]]
    is_eq, msg = EquivalenceChecker.verify_equivalence(base, cand)
    assert is_eq is True
    assert "Verified equivalent" in msg

def test_permutation_invariance():
    # Candidates may return tuples in different order unless explicitly sorted
    base = [[1, "Alice"], [2, "Bob"]]
    cand = [[2, "Bob"], [1, "Alice"]]
    is_eq, msg = EquivalenceChecker.verify_equivalence(base, cand)
    assert is_eq is True

def test_mismatched_row_counts():
    base = [[1, "Alice"], [2, "Bob"]]
    cand = [[1, "Alice"]]
    is_eq, msg = EquivalenceChecker.verify_equivalence(base, cand)
    assert is_eq is False
    assert "Row count mismatch" in msg

def test_mismatched_values():
    base = [[1, "Alice", 100.0]]
    cand = [[1, "Alice", 999.0]]
    is_eq, msg = EquivalenceChecker.verify_equivalence(base, cand)
    assert is_eq is False
    assert "Content mismatch" in msg

def test_null_value_handling():
    base = [[1, None, 50.0], [2, "Test", None]]
    cand = [[2, "Test", None], [1, None, 50.0]]
    is_eq, _ = EquivalenceChecker.verify_equivalence(base, cand)
    assert is_eq is True
