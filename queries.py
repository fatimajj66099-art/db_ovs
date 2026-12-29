CURATED = {
 "Leaderboard (window functions)": "SELECT * FROM vw_leaderboard ORDER BY election,position,rnk",
 "Turnout (CTEs)": "SELECT * FROM vw_turnout_by_election",
 "Votes by party (4-table JOIN, HAVING)": """
SELECT e.title election, p.title position, c.party, COUNT(v.id) votes
FROM votes v JOIN candidates c ON c.id=v.candidate_id
JOIN positions p ON p.id=c.position_id JOIN elections e ON e.id=p.election_id
GROUP BY e.id,p.id,c.party HAVING COUNT(v.id)>=2 ORDER BY votes DESC""",
 "Eligible voters yet to vote (anti-join)": """
SELECT e.title election, v.voter_no FROM voter_eligibility x
JOIN voters v ON v.id=x.voter_id JOIN elections e ON e.id=x.election_id
WHERE e.status='OPEN' AND v.is_verified=1 AND v.is_eligible=1 AND NOT EXISTS(
 SELECT 1 FROM ballot_receipts r WHERE r.election_id=e.id AND r.voter_id=v.id)""",
 "Receipt audit (no choices)": "SELECT * FROM vw_voter_receipt_audit",
 "Open elections (partial index)": "SELECT title,ends_at FROM elections WHERE status='OPEN' ORDER BY ends_at",
}
VIOLATIONS = {
 "UNIQUE: double vote": "INSERT INTO ballot_receipts(election_id,position_id,voter_id,receipt_hash) VALUES(1,1,1,'x')",
 "CHECK: end before start": "INSERT INTO elections(title,starts_at,ends_at) VALUES('Bad','2027-02-01','2027-01-01')",
 "CHECK: zero seats": "INSERT INTO positions(election_id,title,seats,max_selections) VALUES(3,'Bad',0,0)",
 "FOREIGN KEY: orphan candidate": "INSERT INTO candidates(election_id,position_id,full_name) VALUES(3,999,'Ghost')",
 "TRIGGER: reopen closed election": "UPDATE elections SET status='OPEN' WHERE id=2",
 "TRIGGER: erase audit log": "DELETE FROM audit_log",
}
