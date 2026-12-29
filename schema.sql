CREATE TABLE voters(
 id INTEGER PRIMARY KEY, voter_no TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL,
 salt TEXT NOT NULL, password_hash TEXT NOT NULL CHECK(length(password_hash)=64),
 is_verified INTEGER NOT NULL DEFAULT 0 CHECK(is_verified IN(0,1)),
 is_eligible INTEGER NOT NULL DEFAULT 1 CHECK(is_eligible IN(0,1)));
CREATE TABLE elections(
 id INTEGER PRIMARY KEY, title TEXT NOT NULL UNIQUE,
 status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(status IN('DRAFT','OPEN','CLOSED')),
 starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
 CHECK(datetime(starts_at) IS NOT NULL AND datetime(ends_at)>datetime(starts_at)));
CREATE TABLE positions(
 id INTEGER PRIMARY KEY, election_id INTEGER NOT NULL REFERENCES elections(id),
 title TEXT NOT NULL, seats INTEGER NOT NULL CHECK(seats>=1),
 max_selections INTEGER NOT NULL CHECK(max_selections BETWEEN 1 AND seats),
 UNIQUE(election_id,title), UNIQUE(id,election_id));
CREATE TABLE candidates(
 id INTEGER PRIMARY KEY, election_id INTEGER NOT NULL, position_id INTEGER NOT NULL,
 full_name TEXT NOT NULL, party TEXT NOT NULL DEFAULT 'Independent', manifesto TEXT,
 UNIQUE(position_id,full_name), UNIQUE(id,position_id,election_id),
 FOREIGN KEY(position_id,election_id) REFERENCES positions(id,election_id));
CREATE TABLE voter_eligibility(
 election_id INTEGER NOT NULL REFERENCES elections(id),
 voter_id INTEGER NOT NULL REFERENCES voters(id), PRIMARY KEY(election_id,voter_id));
CREATE TABLE ballot_receipts(
 id INTEGER PRIMARY KEY, election_id INTEGER NOT NULL, position_id INTEGER NOT NULL,
 voter_id INTEGER NOT NULL, receipt_hash TEXT NOT NULL,
 cast_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(election_id,position_id,voter_id), UNIQUE(id,election_id,position_id),
 FOREIGN KEY(position_id,election_id) REFERENCES positions(id,election_id),
 FOREIGN KEY(election_id,voter_id) REFERENCES voter_eligibility(election_id,voter_id));
CREATE TABLE votes(
 id INTEGER PRIMARY KEY, receipt_id INTEGER NOT NULL, election_id INTEGER NOT NULL,
 position_id INTEGER NOT NULL, candidate_id INTEGER NOT NULL,
 UNIQUE(receipt_id,candidate_id),
 FOREIGN KEY(receipt_id,election_id,position_id) REFERENCES ballot_receipts(id,election_id,position_id),
 FOREIGN KEY(candidate_id,position_id,election_id) REFERENCES candidates(id,position_id,election_id));
CREATE TABLE audit_log(
 id INTEGER PRIMARY KEY, at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 event TEXT NOT NULL, detail TEXT);
CREATE INDEX ix_votes_tally ON votes(election_id,position_id,candidate_id);
CREATE INDEX ix_receipt_hash ON ballot_receipts(receipt_hash);
CREATE INDEX ix_open_elections ON elections(ends_at) WHERE status='OPEN';
