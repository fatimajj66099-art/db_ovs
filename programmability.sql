CREATE TRIGGER trg_vote_rules BEFORE INSERT ON votes BEGIN
 SELECT RAISE(ABORT,'Election is not open') WHERE NOT EXISTS(SELECT 1 FROM elections
  WHERE id=NEW.election_id AND status='OPEN' AND datetime('now') BETWEEN datetime(starts_at) AND datetime(ends_at));
 SELECT RAISE(ABORT,'Too many selections for this position') WHERE
  (SELECT COUNT(*) FROM votes WHERE receipt_id=NEW.receipt_id) >=
  (SELECT max_selections FROM positions WHERE id=NEW.position_id);
END;
CREATE TRIGGER trg_voter_ok BEFORE INSERT ON ballot_receipts BEGIN
 SELECT RAISE(ABORT,'Voter is unverified or ineligible') WHERE EXISTS(
  SELECT 1 FROM voters WHERE id=NEW.voter_id AND (is_verified=0 OR is_eligible=0));
END;
CREATE TRIGGER trg_new_election BEFORE INSERT ON elections WHEN NEW.status<>'DRAFT'
BEGIN SELECT RAISE(ABORT,'New elections must start as DRAFT'); END;
CREATE TRIGGER trg_transition BEFORE UPDATE OF status ON elections WHEN NEW.status<>OLD.status BEGIN
 SELECT RAISE(ABORT,'Illegal status transition') WHERE NOT
  ((OLD.status='DRAFT' AND NEW.status='OPEN') OR (OLD.status='OPEN' AND NEW.status='CLOSED'));
 SELECT RAISE(ABORT,'Every election needs positions with enough candidates') WHERE NEW.status='OPEN' AND
  (NOT EXISTS(SELECT 1 FROM positions WHERE election_id=NEW.id) OR EXISTS(SELECT 1 FROM positions p
   WHERE p.election_id=NEW.id AND (SELECT COUNT(*) FROM candidates c WHERE c.position_id=p.id)<p.seats));
END;
CREATE TRIGGER trg_audit_status AFTER UPDATE OF status ON elections BEGIN
 INSERT INTO audit_log(event,detail) VALUES('STATUS',NEW.title||': '||OLD.status||' -> '||NEW.status);
END;
CREATE TRIGGER trg_candidate_lock BEFORE INSERT ON candidates
WHEN (SELECT status FROM elections WHERE id=NEW.election_id)<>'DRAFT'
BEGIN SELECT RAISE(ABORT,'Candidates can only be added while DRAFT'); END;
CREATE TRIGGER trg_audit_nu BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT,'audit_log is immutable'); END;
CREATE TRIGGER trg_audit_nd BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT,'audit_log is immutable'); END;

CREATE VIEW vw_live_tallies AS
SELECT e.id election_id, e.title election, p.id position_id, p.title position, p.seats,
 c.full_name candidate, c.party, COUNT(v.id) votes
FROM elections e JOIN positions p ON p.election_id=e.id JOIN candidates c ON c.position_id=p.id
LEFT JOIN votes v ON v.candidate_id=c.id GROUP BY c.id;

CREATE VIEW vw_leaderboard AS
WITH w AS (SELECT *,
 RANK() OVER(PARTITION BY position_id ORDER BY votes DESC) rnk,
 DENSE_RANK() OVER(PARTITION BY position_id ORDER BY votes DESC) dense_rnk,
 COUNT(*) OVER(PARTITION BY position_id ORDER BY votes DESC) at_or_above,
 COUNT(*) OVER(PARTITION BY position_id,votes) same_votes,
 ROUND(100.0*votes/NULLIF(SUM(votes) OVER(PARTITION BY position_id),0),1) share_pct,
 votes-LEAD(votes) OVER(PARTITION BY position_id ORDER BY votes DESC) margin_over_next
 FROM vw_live_tallies)
SELECT election_id,election,position,candidate,party,votes,share_pct,rnk,dense_rnk,margin_over_next,
 same_votes>1 is_tied,
 CASE WHEN votes=0 THEN 'No votes' WHEN rnk>seats THEN 'Trailing'
  WHEN at_or_above>seats THEN 'Tie for last seat' ELSE 'Winning' END outcome
FROM w;

CREATE VIEW vw_turnout_by_election AS
WITH el AS (SELECT election_id, COUNT(*) eligible FROM voter_eligibility GROUP BY election_id),
vt AS (SELECT election_id, COUNT(DISTINCT voter_id) voted FROM ballot_receipts GROUP BY election_id)
SELECT e.id election_id, e.title election, e.status, COALESCE(el.eligible,0) eligible,
 COALESCE(vt.voted,0) voted, ROUND(100.0*COALESCE(vt.voted,0)/NULLIF(el.eligible,0),1) turnout_pct
FROM elections e LEFT JOIN el ON el.election_id=e.id LEFT JOIN vt ON vt.election_id=e.id;

CREATE VIEW vw_voter_receipt_audit AS
SELECT r.election_id, e.title election, p.title position, vr.voter_no, r.cast_at
FROM ballot_receipts r JOIN voters vr ON vr.id=r.voter_id
JOIN elections e ON e.id=r.election_id JOIN positions p ON p.id=r.position_id;
