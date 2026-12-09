# Reviewed layout application

The layout repair preview now offers an explicit Apply reviewed layout action when a conflict exists. It compares the original routing signature (including first-hit ordering, console and backend) before confirmation and again after confirmation; stale previews cannot overwrite intervening layout or mapping edits. A fresh proposal is recomputed at commit time, and only the affected geometry is copied into the current full portable profile. Non-geometric portable settings and local-only settings are preserved.

The existing transactional control-import path pauses object controls, persists the validated profile, and exposes its existing Undo import action. The detached playground and its child views close after successful application. Cancel and no-op do not change settings. If the persistence path fails, existing transaction rollback behavior applies; this is not a guarantee against all disk failures. Undo is the existing single-step in-session undo, not persistent history.

The proposal remains a symmetric reflow, not a guarantee of physical reach or an optimal layout. Future research: minimal-motion rectangle repair, explicit accessibility reach regions, and multi-step local layout history with privacy-safe comparison.
