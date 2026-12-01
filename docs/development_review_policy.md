# Development matching review policy

This policy applies to the expanded development audit, not to changes in the original frozen predictions or evaluation labels. Assistant recommendations must not be recorded as HU HANSEN's human approval without his confirmation.

## Relation scope

BASED_ON means that the identified film adapts the identified literary novel. It does not require the literal words "based on". Screenplay adaptation language and explicit adaptation expressions also qualify. However, BASED_ON is not declared transitive: a film remaking another film that adapts a novel does not, by that chain alone, establish the current film's BASED_ON edge.

For a remake-only passage, retain Unresolved for the proposed current-film edge, with reason `indirect_remake_chain_only`. The passage may explicitly support the earlier film's relation, but that requires a separate identified subject. Unresolved is not a claim that the current film has no literary source.

The Pinocchio 2022 Wikipedia lead is such a passage. Its previously human-approved current-film relation has separate Literary Hub evidence; that relation and its approval remain valid. Do not reuse that external evidence to label the Wikipedia lead as a direct statement.

## Context and references

Resolve "the book", "the film", surname references, and "first novel" using explicit context. Context in the same paragraph is preferred. Additional saved paragraphs from the same identified film article and pinned revision can support an explicit identity bridge; record their document IDs and supporting quotations separately. A title in article metadata alone or a shared title is insufficient.

For example, All Quiet on the Western Front's lead explicitly identifies the 2022 film, 1929 novel and Erich Maria Remarque before referring to "the book". That contextual reference can be accepted. The Enola Holmes paragraphs explicitly connect the first novel in Nancy Springer's series to The Case of the Missing Marquess; record the specific-book bridge rather than attaching the film to the entire series.

## Development-stage statements

Do not accept solely because rights were bought, an actor was attached, or an adaptation was proposed. Accept with context when the source explicitly connects the development history to the identified finished film and identifies the novel. Retain the development wording and its date; do not change the original evidence into a release-time assertion.

News of the World has a saved lead directly identifying its film/novel relationship and a production paragraph continuing the cast/director history. The Wonder likewise has a lead identifying the novel and a production paragraph naming its director, principal cast and filming. Those paragraphs may support contextual acceptance with the lead document recorded.

The Amateur lead directly states that the 2025 film is based on Robert Littell's 1981 novel. The year 1981 identifies the novel and an earlier film, not the current film's release year. The paragraph beginning with the 2006 Hugh Jackman project later mentions a 2023 project, but the continuity is not explicit enough for a confident current-film identity assignment. Keep the 2006 candidate Unresolved unless additional explicit evidence establishes continuity.

## Review record

Preserve raw detector outputs and record Accept, Reject or Unresolved only in the human review layer. Include corrected movie identity, novel title/author/type, the exact current-passage quote, separate supporting context/document IDs where used, reviewer and actual review date. Nonfiction and poetry remain outside the current novel-only model. These development reviews do not constitute blind independent evaluation gold or justify precision/recall/F1 without exhaustive reference annotation.

Entity identity and relation certainty are separate fields. Unresolved rows may retain human_work_title/author/type/year and a matched candidate Work ID while human_relation_supported remains uncertain. These fields remain in the audit; they do not create either a BASED_ON relationship or a new Work node. A rejected nonfiction row may correctly have human_relation_supported=yes: it is excluded by the novel-only scope, not annotated as a false real-world adaptation. Uncertainty about one passage does not invalidate an existing graph relation supported by another approved source.
