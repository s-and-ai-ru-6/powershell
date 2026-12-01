# Hints for Zipper

* The `FromTree` method should produce a zipper that correctly reflects the original tree structure.
* Ensure that the `Value` property returns the current node's value, and that navigation methods (`GoLeft`, `GoRight`, `GoUp`) move the focus without losing the breadcrumb trail.
* When modifying the tree, use `SetLeft`, `SetRight`, and `SetValue` which return a new zipper instance – the original zipper remains unchanged.
* The `ToTree` method should reconstruct the full tree from the current zipper state; the resulting tree must be equal to the original tree if no changes were made.
* Pay attention to handling `$null` children – navigating into a `null` leaf should not cause errors, and `SetRight` can replace a `$null` with a subtree.
