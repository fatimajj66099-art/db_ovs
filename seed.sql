WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<12),
s AS (SELECT i, lower(hex(randomblob(16))) salt FROM n)
INSERT INTO voters(id,voter_no,full_name,salt,password_hash,is_verified,is_eligible)
SELECT i, printf('V%03d',i), 'Demo Voter '||i, salt, sha256(salt||'pass123'), i<>11, i<>12 FROM s;
INSERT INTO elections(id,title,starts_at,ends_at) VALUES
 (1,'Student Council 2026','2026-01-01 00:00:00','2099-01-01 00:00:00'),
 (2,'CS Society 2025','2025-01-01 00:00:00','2099-01-01 00:00:00'),
 (3,'Library Committee 2027','2027-01-01 00:00:00','2027-02-01 00:00:00');
INSERT INTO positions VALUES (1,1,'President',1,1),(2,1,'Senate',2,2),(3,2,'Chair',1,1);
INSERT INTO candidates(id,election_id,position_id,full_name,party,manifesto) VALUES
 (1,1,1,'Ayesha Khan','Progress','Longer lab hours'),(2,1,1,'Bilal Ahmed','Unity','Better transport'),
 (3,1,1,'Hira Malik','Independent','Open budgets'),(4,1,2,'Usman Tariq','Progress','More societies'),
 (5,1,2,'Sana Iqbal','Unity','Mentoring'),(6,1,2,'Zain Raza','Independent','Campus Wi-Fi'),
 (7,2,3,'Mariam Ali','Code Club','Weekly hackathons'),(8,2,3,'Hamza Shah','AI Circle','Research groups');
INSERT INTO voter_eligibility SELECT e.id,v.id FROM elections e, voters v WHERE v.id<=11;
UPDATE elections SET status='OPEN' WHERE id IN(1,2);
INSERT INTO ballot_receipts(election_id,position_id,voter_id,receipt_hash)
SELECT p.election_id,p.id,v.id,sha256(hex(randomblob(16))) FROM positions p, voters v
WHERE (p.election_id=1 AND v.id<=5) OR (p.election_id=2 AND v.id<=10);
INSERT INTO votes(receipt_id,election_id,position_id,candidate_id)
SELECT id,election_id,position_id,CASE position_id
 WHEN 1 THEN CASE WHEN voter_id<=3 THEN 1 ELSE 2 END WHEN 2 THEN 4
 ELSE CASE WHEN voter_id%2=1 THEN 7 ELSE 8 END END FROM ballot_receipts;
INSERT INTO votes(receipt_id,election_id,position_id,candidate_id)
SELECT id,1,2,CASE WHEN voter_id<=3 THEN 5 ELSE 6 END FROM ballot_receipts WHERE position_id=2;
UPDATE elections SET status='CLOSED', ends_at='2025-01-08 00:00:00' WHERE id=2;
