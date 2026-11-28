import hashlib
import json
from typing import List, Any, Tuple

class EquivalenceChecker:
    """
    Verifies that alternative candidate execution plans return mathematically equivalent results
    to the baseline PostgreSQL plan, accounting for duplicate tuples and NULL values.
    """

    @classmethod
    def verify_equivalence(
        cls,
        baseline_rows: List[List[Any]],
        candidate_rows: List[List[Any]]
    ) -> Tuple[bool, str]:
        # 1. Check tuple count
        if len(baseline_rows) != len(candidate_rows):
            return False, f"Row count mismatch: baseline produced {len(baseline_rows)} rows, candidate produced {len(candidate_rows)} rows."

        if not baseline_rows and not candidate_rows:
            return True, "Both plans returned 0 rows (equivalent empty result)."

        # 2. Check column count on sample
        if len(baseline_rows[0]) != len(candidate_rows[0]):
            return False, f"Column count mismatch: baseline produced {len(baseline_rows[0])} columns, candidate produced {len(candidate_rows[0])} columns."

        # 3. Canonical serialization and hashing
        base_hash = cls._compute_canonical_hash(baseline_rows)
        cand_hash = cls._compute_canonical_hash(candidate_rows)

        if base_hash == cand_hash:
            return True, f"Verified equivalent: identical {len(baseline_rows)} rows (hash match: {base_hash[:8]})."
        else:
            return False, f"Content mismatch: baseline hash ({base_hash[:8]}) != candidate hash ({cand_hash[:8]})."

    @classmethod
    def _compute_canonical_hash(cls, rows: List[List[Any]]) -> str:
        serialized_rows = []
        for row in rows:
            formatted_cells = []
            for cell in row:
                if cell is None:
                    formatted_cells.append("<NULL>")
                elif isinstance(cell, float):
                    # Round float to avoid precision noise across plans
                    formatted_cells.append(f"{round(cell, 6):.6f}")
                else:
                    formatted_cells.append(str(cell))
            serialized_rows.append("|".join(formatted_cells))

        # Sort serialized rows to be permutation-invariant unless order is deterministic
        serialized_rows.sort()
        full_payload = "\n".join(serialized_rows)
        return hashlib.sha256(full_payload.encode("utf-8")).hexdigest()
