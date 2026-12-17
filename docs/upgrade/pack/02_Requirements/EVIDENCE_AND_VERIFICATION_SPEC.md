# Evidence and Verification Specification

## Finding lifecycle
Candidate observation -> evidence normalization -> claim-specific policy -> status assignment -> optional human review -> final report.

## Status definitions
- VERIFIED: required evidence for this claim type is present and passes the applicable rule.
- PROBABLE: multiple supporting signals exist, but the verification threshold is not met.
- UNVERIFIED: insufficient corroboration; includes VLM-only observations.
- CONFLICTED: material evidence sources disagree and policy cannot resolve them.
- REJECTED: evidence contradicts the candidate claim under an explicit policy or reviewer decision.

## Severity
- CRITICAL: threatens document usability, correctness or release safety.
- HIGH: material defect affecting navigation, content visibility or publication compliance.
- MEDIUM: noticeable defect with limited impact.
- LOW: minor inconsistency or polish issue.
- INFO: observation or recommendation without a defect assertion.

Severity requires an impact rule; do not derive it from model confidence.

## Confidence
Confidence is a calibrated estimate or categorical quality indicator. If no calibration exists, use labels such as HIGH/MEDIUM/LOW with a documented interpretation. Do not present arbitrary decimals as calibrated probabilities.

## Claim-specific examples
- "Page is 8.5 x 11 inches": verify from page boxes and unit conversion.
- "TOC has 24 extracted entries": verify from parsed text/structure; this does not prove visual legibility.
- "No visible illustration": require rendered-pixel/region analysis plus relevant PDF object evidence; absence must be qualified by detector coverage.
- "Internal link points to page X": verify annotation/action/destination and destination validity.
- "Typography looks professional": subjective; UNVERIFIED/needs human review unless broken into measurable criteria.
- "Text is clipped": use PDF text geometry/clipping and rendered image evidence; heuristics must disclose limitations.

## Contradiction handling
1. Identify whether sources address the same claim and coordinate scope.
2. Check page indexing, coordinate systems, rendering scale, object types and extraction limitations.
3. Apply claim-specific policy.
4. If unresolved, retain CONFLICTED status.
5. Never silently discard the weaker source; preserve it with rejection rationale.

## Evidence completeness
Each finding includes:
- what was observed;
- where it was observed;
- how it was measured/inferred;
- which analyzer/rule version produced it;
- evidence references;
- uncertainty/limitations;
- status and severity rationale.
