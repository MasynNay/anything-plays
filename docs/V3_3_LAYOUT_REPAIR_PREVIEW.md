# Guided layout repair preview

Open Input Behavior → Control playground → Layout inspector → Preview conflict repair. If positive-area overlap exists, compare the current layout against a deterministic symmetric grid using the existing grid-cell generator. No conflicts means no change.

Only enabled zones are reflowed; the order, mappings, disabled zone rectangles and remaining settings are kept. When primary and secondary share geometry, the union of their enabled zones is considered and both reports must preserve all previously reachable actions. Independent secondary geometry is evaluated separately and never gets a Shuffle zone. An unavailable port stays unavailable. Intentional overlaps may be useful.

The preview shows both geometries and per-object overlap/reachability counts plus the list of moved zones. It does not claim physical reachability or pixel accuracy. Nothing is applied, saved, or armed. This is the first guided-repair increment; transactional application, stale-snapshot fencing and undo are future work. The original layout is always preserved.
