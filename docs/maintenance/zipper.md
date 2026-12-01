# Zipper – Mutation Documentation

**Exercise:** `zipper`

**Mutation introduced:** Updated the example implementation (`Zipper.example.ps1`) to explicitly pass the input tree's root value and child subtrees to the zipper constructor, along with an empty breadcrumb trail. The change does not alter the learner's stub files.

**Rationale:** Naming the root value, left subtree, right subtree, and empty trail makes the root-focus initialization in `FromTree` easier to follow. The refactor preserves the original behavior.

**Verification:**
- Regression check script `work/R09-T044/check.py` confirms that hashes of `Zipper.ps1` and `Zipper.tests.ps1` remain unchanged.
- All Pester tests pass (14 total) both before and after applying the mutation.
- Anchor cases `"data is retained"` and `"left, right and value"` succeed.
- Failure‑mode checks (stub, zero‑test, assertion‑failure, non‑zero‑child‑exit) all fail as expected.

**Documentation location:** `docs/maintenance/zipper.md`
