-- Korean examples, UTF-8. Scope: one documented case (SCA cupping standards).
-- The date for contemporary claims is the first verified observation in this dataset.
-- The 30-day review window is a project setting, not a date of withdrawal.
-- A one-day range on an announcement is the event day, not an assumed effective date.

INSERT INTO coffee.domain (id, name_ko) VALUES
    ('biology', '식물·품종·재배환경'),
    ('farming', '농업·생산자·산지 가공'),
    ('trade', '무역·물류·금융'),
    ('manufacturing', '로스팅·식품 제조·포장'),
    ('brewing', '추출·음료·장비'),
    ('assessment', '품질·감각·평가'),
    ('retail', '브랜드·유통·외식'),
    ('culture', '소비·역사·문화'),
    ('sustainability', '환경·노동·제도');

INSERT INTO coffee.concept (id, name_ko, kind) VALUES
    ('coffee.cupping.sensory-assessment', '커핑의 감각 평가', 'topic'),
    ('sca.102', 'SCA-102 시료 준비와 시음 절차', 'standard'),
    ('sca.103', 'SCA-103 묘사 평가', 'standard'),
    ('sca.104', 'SCA-104 품질 인상 평가', 'standard'),
    ('sca.2004-protocol', '2004년 SCA 커핑 프로토콜과 양식', 'standard'),
    ('sca.adoption.2024-11-04', '2024년 11월 4일 SCA 채택 발표', 'event'),
    ('sensory.attributes', '감각 특성과 강도', 'assessment_target'),
    ('sensory.quality-impression', '평가자가 받은 품질 인상', 'assessment_target');

INSERT INTO coffee.concept_domain (concept_id, domain_id) VALUES
    ('coffee.cupping.sensory-assessment', 'assessment'),
    ('sca.102', 'assessment'),
    ('sca.103', 'assessment'),
    ('sca.104', 'assessment'),
    ('sca.2004-protocol', 'assessment'),
    ('sca.adoption.2024-11-04', 'assessment'),
    ('sensory.attributes', 'assessment'),
    ('sensory.quality-impression', 'assessment');

INSERT INTO coffee.predicate (id, name_ko) VALUES
    ('assesses', '평가한다'),
    ('includes', '포함한다'),
    ('announces-adoption', '채택을 발표했다'),
    ('announces-replacement', '대체를 발표했다'),
    ('located-in', '위치한다'),
    ('produces', '제조한다'),
    ('exports', '수출한다');

INSERT INTO coffee.source_edition (id, title, url, published_on, checked_on, locator) VALUES
    ('sca.cva.2026-11-29', 'SCA 커피 가치평가', 'https://sca.coffee/value-assessment', NULL, '2026-11-29', 'The CVA Framework / Descriptive Assessment / Affective Assessment'),
    ('sca.announcement.2024-11-04', 'SCA 커핑 표준 채택 발표', 'https://sca.coffee/sca-news?offset=1731690000882', '2024-11-04', '2026-11-29', '2024년 11월 4일 공식 채택 공지. SCA-102·103·104와 2004년 프로토콜·양식의 대체 관계.');

INSERT INTO coffee.claim (id) VALUES
    ('sensory-description'),
    ('quality-impression'),
    ('cupping-description'),
    ('cupping-impression'),
    ('protocol-replacement'),
    ('adoption-102'),
    ('adoption-103'),
    ('adoption-104');

INSERT INTO coffee.claim_revision (claim_id, revision, subject_id, predicate_id, object_id, supported_during, review_state, checked_on, review_due_on, source_edition_id) VALUES
    ('sensory-description', 1, 'sca.103', 'assesses', 'sensory.attributes', '[2026-11-29,)', 'verified', '2026-11-29', '2026-12-29', 'sca.cva.2026-11-29'),
    ('quality-impression', 1, 'sca.104', 'assesses', 'sensory.quality-impression', '[2026-11-29,)', 'verified', '2026-11-29', '2026-12-29', 'sca.cva.2026-11-29'),
    ('cupping-description', 1, 'coffee.cupping.sensory-assessment', 'includes', 'sca.103', '[2026-11-29,)', 'verified', '2026-11-29', '2026-12-29', 'sca.cva.2026-11-29'),
    ('cupping-impression', 1, 'coffee.cupping.sensory-assessment', 'includes', 'sca.104', '[2026-11-29,)', 'verified', '2026-11-29', '2026-12-29', 'sca.cva.2026-11-29'),
    ('protocol-replacement', 1, 'sca.adoption.2024-11-04', 'announces-replacement', 'sca.2004-protocol', '[2024-11-04,2024-11-05)', 'verified', '2026-11-29', NULL, 'sca.announcement.2024-11-04'),
    ('adoption-102', 1, 'sca.adoption.2024-11-04', 'announces-adoption', 'sca.102', '[2024-11-04,2024-11-05)', 'verified', '2026-11-29', NULL, 'sca.announcement.2024-11-04'),
    ('adoption-103', 1, 'sca.adoption.2024-11-04', 'announces-adoption', 'sca.103', '[2024-11-04,2024-11-05)', 'verified', '2026-11-29', NULL, 'sca.announcement.2024-11-04'),
    ('adoption-104', 1, 'sca.adoption.2024-11-04', 'announces-adoption', 'sca.104', '[2024-11-04,2024-11-05)', 'verified', '2026-11-29', NULL, 'sca.announcement.2024-11-04');

INSERT INTO coffee.article (id, concept_id, audience, title) VALUES
    ('cupping.beginner', 'coffee.cupping.sensory-assessment', 'beginner', '두 사람이 같은 커피를 마시고 다른 평가를 할 수 있을까요?'),
    ('cupping.professional', 'coffee.cupping.sensory-assessment', 'professional', '샘플 구매 회의에서 묘사와 품질 판단을 어떻게 읽을까?');

INSERT INTO coffee.paragraph (article_id, position, block_type, body) VALUES
    ('cupping.beginner', 1, 'paragraph', '커핑은 정해진 방식으로 커피를 준비해 향을 맡고 맛을 보며 특징을 기록하는 일입니다. 두 사람이 같은 잔을 마시는 모습을 떠올려 보세요.'),
    ('cupping.beginner', 2, 'quotation', '“둘 다 귤 같은 향을 느꼈어요. 저는 그 향이 마음에 들었는데, 동료는 조금 덜했으면 좋겠대요.”'),
    ('cupping.beginner', 3, 'paragraph', '이 예에서 두 사람이 느낀 향은 비슷합니다. 서로 다른 부분은 그 향을 얼마나 좋게 평가했는지입니다. 그래서 커피를 맛볼 때는 ‘무슨 향이 났지?’와 ‘그 향이 어땠지?’를 따로 적어볼 수 있습니다.'),
    ('cupping.beginner', 4, 'paragraph', '다음에 커피를 마시면 떠오르는 맛 하나를 먼저 적어 보세요. 그 옆에 그 맛이 마음에 들었는지 한 문장을 보태면 두 가지를 모두 기억할 수 있습니다.'),
    ('cupping.professional', 1, 'paragraph', 'SCA 커피 가치평가(CVA)에서 SCA-103은 향·맛·질감 같은 감각 특성과 강도를 기록합니다. SCA-104는 평가자가 각 특성에서 받은 품질 인상을 다룹니다. 같은 시료에 대해 두 기록을 함께 읽으면 평가자들이 어디에서 의견을 달리했는지 살펴볼 수 있습니다.'),
    ('cupping.professional', 2, 'heading', '평가자 둘이 같은 향을 기록한 경우'),
    ('cupping.professional', 3, 'paragraph', '가령 두 평가자가 모두 감귤 향을 기록했는데 풍미에 대한 품질 평가는 달랐다고 합시다. 먼저 두 사람이 감귤 향의 강도도 비슷하게 기록했는지 확인합니다. 묘사와 강도가 비슷하다면, 구매 회의에서는 각 평가자가 어떤 고객이나 판매 용도를 염두에 뒀는지 묻습니다. 구매 판단에 활용하는 예입니다.'),
    ('cupping.professional', 4, 'heading', '다른 시기의 기록을 비교할 때'),
    ('cupping.professional', 5, 'paragraph', 'SCA는 2024년 11월 4일 SCA-102·103·104를 채택해 2004년 커핑 프로토콜과 양식을 대체한다고 발표했습니다. 과거 기록을 가져올 때는 사용한 양식과 버전을 시료·평가자 기록에 붙여 둡니다. 그래야 점수를 비교하기 전에 각 항목이 무엇을 평가했는지 확인할 수 있습니다.');

INSERT INTO coffee.paragraph_evidence (article_id, position, claim_id, revision) VALUES
    ('cupping.beginner', 3, 'sensory-description', 1),
    ('cupping.beginner', 3, 'quality-impression', 1),
    ('cupping.professional', 1, 'sensory-description', 1),
    ('cupping.professional', 1, 'quality-impression', 1),
    ('cupping.professional', 5, 'protocol-replacement', 1);

-- Fictional lot review examples.
INSERT INTO coffee.predicate (id, name_ko) VALUES
    ('grown-in', '재배지'),
    ('processed-by', '가공 방식'),
    ('part-of-region', '포함 지역');

INSERT INTO coffee.concept (id, name_ko, kind) VALUES
    ('demo.lot-a', '가상 로트 A', 'lot'),
    ('demo.lot-b', '가상 로트 B', 'lot'),
    ('demo.huila', '우일라', 'place'),
    ('demo.colombia', '콜롬비아', 'place'),
    ('demo.washed', '워시드', 'processing_method');

INSERT INTO coffee.concept_alias (concept_id, alias) VALUES
    ('demo.washed', 'Washed');

INSERT INTO coffee.source_edition (id, title, url, checked_on, locator) VALUES
    ('demo.edition', '가상 로트 검수 예시', 'urn:coffee:demo:lot-review', CURRENT_DATE, 'lot_source 원문');

INSERT INTO coffee.lot_source (id, source_edition_id, body) VALUES
    ('demo.lot-a', 'demo.edition', '콜롬비아 우일라, 워시드'),
    ('demo.lot-b', 'demo.edition', '콜롬비아 우일라, 내추럴');

INSERT INTO coffee.lot_candidate (
    id, source_id, evidence_line, evidence_quote,
    subject_id, predicate_id, object_id, subject_match, object_match
) VALUES
    ('demo.a-origin', 'demo.lot-a', 1, '콜롬비아 우일라', 'demo.lot-a', 'grown-in', 'demo.huila', 'existing', 'existing'),
    ('demo.a-processing', 'demo.lot-a', 1, '워시드', 'demo.lot-a', 'processed-by', 'demo.washed', 'existing', 'existing'),
    ('demo.huila-parent', 'demo.lot-a', 1, '콜롬비아 우일라', 'demo.huila', 'part-of-region', 'demo.colombia', 'existing', 'existing'),
    ('demo.b-origin', 'demo.lot-b', 1, '콜롬비아 우일라', 'demo.lot-b', 'grown-in', 'demo.huila', 'existing', 'existing'),
    ('demo.b-processing', 'demo.lot-b', 1, '내추럴', 'demo.lot-b', 'processed-by', 'demo.natural', 'existing', 'new');

SELECT coffee.review_lot_candidate(
    'demo.a-origin', 0, 'approved', '가상 원문에 국가와 생산지가 명시됨', 'demo-reviewer',
    'demo.lot-a', 'grown-in', 'demo.huila', CURRENT_DATE
);
SELECT coffee.review_lot_candidate(
    'demo.a-processing', 0, 'approved', '가상 원문에 가공법이 명시됨', 'demo-reviewer',
    'demo.lot-a', 'processed-by', 'demo.washed', CURRENT_DATE
);
SELECT coffee.review_lot_candidate(
    'demo.huila-parent', 0, 'approved', '가상 예시의 행정구역 계층 확인', 'demo-reviewer',
    'demo.huila', 'part-of-region', 'demo.colombia', CURRENT_DATE
);
