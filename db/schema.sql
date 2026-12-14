-- PostgreSQL 18. Apply schema.sql and seed.sql together using psql -1 -v ON_ERROR_STOP=1.
CREATE SCHEMA coffee;
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE coffee.concept (
    id text PRIMARY KEY,
    name_ko text NOT NULL,
    kind text NOT NULL
);

CREATE TABLE coffee.domain (
    id text PRIMARY KEY,
    name_ko text NOT NULL UNIQUE
);
CREATE TABLE coffee.concept_domain (
    concept_id text NOT NULL REFERENCES coffee.concept,
    domain_id text NOT NULL REFERENCES coffee.domain,
    PRIMARY KEY (concept_id, domain_id)
);

CREATE TABLE coffee.predicate (
    id text PRIMARY KEY,
    name_ko text NOT NULL
);

CREATE TABLE coffee.source_edition (
    id text PRIMARY KEY,
    title text NOT NULL,
    url text NOT NULL,
    published_on date,
    checked_on date NOT NULL,
    locator text NOT NULL,
    CHECK (published_on IS NULL OR published_on <= checked_on)
);

CREATE TABLE coffee.claim (
    id text PRIMARY KEY
);

-- Each revision describes the relationship as known during recorded_during.
-- supported_during describes the dates supported by evidence, not a guessed effective date.
CREATE TABLE coffee.claim_revision (
    claim_id text NOT NULL REFERENCES coffee.claim,
    revision integer NOT NULL CHECK (revision > 0),
    subject_id text NOT NULL REFERENCES coffee.concept,
    predicate_id text NOT NULL REFERENCES coffee.predicate,
    object_id text NOT NULL REFERENCES coffee.concept,
    supported_during daterange,
    recorded_during tstzrange NOT NULL DEFAULT tstzrange(transaction_timestamp(), NULL, '[)'),
    review_state text NOT NULL CHECK (review_state IN ('verified', 'needs_review', 'disputed')),
    checked_on date NOT NULL,
    review_due_on date,
    source_edition_id text NOT NULL REFERENCES coffee.source_edition,
    PRIMARY KEY (claim_id, revision),
    CHECK (supported_during IS NULL OR NOT isempty(supported_during)),
    CHECK (NOT isempty(recorded_during) AND lower(recorded_during) IS NOT NULL
           AND lower_inc(recorded_during) AND NOT upper_inc(recorded_during)),
    CHECK (review_due_on IS NULL OR review_due_on > checked_on),
    EXCLUDE USING gist (claim_id WITH =, recorded_during WITH &&)
);

CREATE TABLE coffee.concept_alias (
    concept_id text NOT NULL REFERENCES coffee.concept,
    alias text NOT NULL CHECK (btrim(alias) <> ''),
    PRIMARY KEY (concept_id, alias)
);

CREATE TABLE coffee.lot_source (
    id text PRIMARY KEY,
    source_edition_id text NOT NULL REFERENCES coffee.source_edition,
    body text NOT NULL CHECK (btrim(body) <> '')
);

-- Proposed IDs may refer to concepts that will be created during approval.
CREATE TABLE coffee.lot_candidate (
    id text PRIMARY KEY,
    source_id text NOT NULL REFERENCES coffee.lot_source,
    evidence_line integer NOT NULL CHECK (evidence_line > 0),
    evidence_quote text NOT NULL CHECK (btrim(evidence_quote) <> '' AND strpos(evidence_quote, chr(10)) = 0),
    subject_id text,
    predicate_id text NOT NULL REFERENCES coffee.predicate,
    object_id text,
    subject_match text NOT NULL CHECK (subject_match IN ('existing', 'new', 'unresolved')),
    object_match text NOT NULL CHECK (object_match IN ('existing', 'new', 'unresolved')),
    CHECK (predicate_id IN ('grown-in', 'processed-by', 'part-of-region')),
    CHECK ((subject_match = 'unresolved') = (subject_id IS NULL)),
    CHECK ((object_match = 'unresolved') = (object_id IS NULL))
);

CREATE TABLE coffee.lot_review (
    candidate_id text NOT NULL REFERENCES coffee.lot_candidate,
    review_no integer NOT NULL CHECK (review_no > 0),
    decision text NOT NULL CHECK (decision IN ('approved', 'edited_approved', 'held', 'rejected')),
    reason text NOT NULL CHECK (btrim(reason) <> ''),
    reviewer text NOT NULL CHECK (btrim(reviewer) <> ''),
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    claim_id text,
    revision integer,
    PRIMARY KEY (candidate_id, review_no),
    UNIQUE (claim_id, revision),
    FOREIGN KEY (claim_id, revision) REFERENCES coffee.claim_revision MATCH FULL,
    CHECK ((decision IN ('approved', 'edited_approved')) = (claim_id IS NOT NULL))
);

CREATE VIEW coffee.lot_review_queue AS
SELECT c.*, COALESCE(r.decision, 'pending') AS status,
       COALESCE(r.review_no, 0) AS review_no
FROM coffee.lot_candidate AS c
LEFT JOIN LATERAL (
    SELECT decision, review_no
    FROM coffee.lot_review
    WHERE candidate_id = c.id
    ORDER BY review_no DESC
    LIMIT 1
) AS r ON true;

CREATE FUNCTION coffee.review_lot_candidate(
    candidate_key text, expected_review_no integer, verdict text,
    review_reason text, reviewer_name text, final_subject text,
    final_predicate text, final_object text, confirmed_on date
) RETURNS text
LANGUAGE plpgsql AS $$
DECLARE
    candidate coffee.lot_candidate%ROWTYPE;
    original coffee.lot_source%ROWTYPE;
    prior_decision text;
    prior_review_no integer;
    subject_kind text;
    object_kind text;
    approved_claim_id text;
BEGIN
    SELECT * INTO STRICT candidate
    FROM coffee.lot_candidate WHERE id = candidate_key FOR UPDATE;

    SELECT decision, review_no INTO prior_decision, prior_review_no
    FROM coffee.lot_review WHERE candidate_id = candidate_key
    ORDER BY review_no DESC LIMIT 1;

    IF expected_review_no IS DISTINCT FROM COALESCE(prior_review_no, 0) THEN
        RAISE EXCEPTION 'Candidate % has a newer review', candidate_key;
    END IF;
    IF prior_decision IN ('approved', 'edited_approved', 'rejected') THEN
        RAISE EXCEPTION 'Candidate % is closed', candidate_key;
    END IF;

    IF verdict IN ('approved', 'edited_approved') THEN
        IF confirmed_on IS NULL OR confirmed_on > CURRENT_DATE THEN
            RAISE EXCEPTION 'Approval requires a confirmation date on or before today';
        END IF;
        IF verdict = 'approved' AND (
            candidate.subject_id IS DISTINCT FROM final_subject OR
            candidate.predicate_id IS DISTINCT FROM final_predicate OR
            candidate.object_id IS DISTINCT FROM final_object
        ) THEN
            RAISE EXCEPTION 'Changed relationships require edited_approved';
        END IF;

        SELECT * INTO STRICT original FROM coffee.lot_source WHERE id = candidate.source_id;
        IF strpos(split_part(original.body, chr(10), candidate.evidence_line), candidate.evidence_quote) = 0 THEN
            RAISE EXCEPTION 'Evidence quote does not occur on the specified source line';
        END IF;
        SELECT kind INTO STRICT subject_kind FROM coffee.concept WHERE id = final_subject;
        SELECT kind INTO STRICT object_kind FROM coffee.concept WHERE id = final_object;
        IF NOT COALESCE(
            (final_predicate = 'grown-in' AND subject_kind = 'lot' AND object_kind = 'place') OR
            (final_predicate = 'processed-by' AND subject_kind = 'lot' AND object_kind = 'processing_method') OR
            (final_predicate = 'part-of-region' AND subject_kind = 'place' AND object_kind = 'place' AND final_subject <> final_object),
            false
        ) THEN
            RAISE EXCEPTION 'Invalid relationship for lot review';
        END IF;

        approved_claim_id := 'lot-review:' || candidate_key;
        INSERT INTO coffee.claim (id) VALUES (approved_claim_id);
        INSERT INTO coffee.claim_revision (
            claim_id, revision, subject_id, predicate_id, object_id, supported_during,
            review_state, checked_on, source_edition_id
        ) VALUES (
            approved_claim_id, 1, final_subject, final_predicate, final_object,
            daterange(confirmed_on, NULL, '[)'), 'verified', confirmed_on, original.source_edition_id
        );
    ELSIF final_subject IS NOT NULL OR final_predicate IS NOT NULL OR
          final_object IS NOT NULL OR confirmed_on IS NOT NULL THEN
        RAISE EXCEPTION 'Final relationship and date require approval';
    END IF;

    INSERT INTO coffee.lot_review (
        candidate_id, review_no, decision, reason, reviewer, claim_id, revision
    ) VALUES (
        candidate_key, COALESCE(prior_review_no, 0) + 1, verdict, review_reason, reviewer_name,
        approved_claim_id, CASE WHEN approved_claim_id IS NOT NULL THEN 1 END
    );
    RETURN approved_claim_id;
END;
$$;

-- Paragraphs cite the exact claim revision used when the text was written.
CREATE TABLE coffee.article (
    id text PRIMARY KEY,
    concept_id text NOT NULL REFERENCES coffee.concept,
    audience text NOT NULL CHECK (audience IN ('beginner', 'professional')),
    title text NOT NULL,
    UNIQUE (concept_id, audience)
);
CREATE TABLE coffee.paragraph (
    article_id text NOT NULL REFERENCES coffee.article,
    position integer NOT NULL CHECK (position > 0),
    block_type text NOT NULL CHECK (block_type IN ('paragraph', 'heading', 'quotation')),
    body text NOT NULL,
    PRIMARY KEY (article_id, position)
);
CREATE TABLE coffee.paragraph_evidence (
    article_id text NOT NULL,
    position integer NOT NULL,
    claim_id text NOT NULL,
    revision integer NOT NULL,
    PRIMARY KEY (article_id, position, claim_id, revision),
    FOREIGN KEY (article_id, position) REFERENCES coffee.paragraph,
    FOREIGN KEY (claim_id, revision) REFERENCES coffee.claim_revision
);

CREATE FUNCTION coffee.graph_at(on_date date, known_at timestamptz)
RETURNS SETOF coffee.claim_revision
LANGUAGE sql STABLE AS $$
    SELECT r.*
    FROM coffee.claim_revision AS r
    WHERE r.recorded_during @> known_at
      AND r.supported_during @> on_date
      AND r.review_state = 'verified'
      AND (r.review_due_on IS NULL OR on_date < r.review_due_on);
$$;

CREATE VIEW coffee.current_edges AS
SELECT r.claim_id, r.revision, r.subject_id, s.name_ko AS subject_name,
       r.predicate_id, p.name_ko AS predicate_name, r.object_id, o.name_ko AS object_name,
       e.url AS source_url, r.checked_on, r.review_due_on
FROM coffee.graph_at(CURRENT_DATE, CURRENT_TIMESTAMP) AS r
JOIN coffee.concept AS s ON s.id = r.subject_id
JOIN coffee.predicate AS p ON p.id = r.predicate_id
JOIN coffee.concept AS o ON o.id = r.object_id
JOIN coffee.source_edition AS e ON e.id = r.source_edition_id;
