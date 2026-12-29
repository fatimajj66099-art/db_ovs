import secrets
import sqlite3
import plotly.express as px
import streamlit as st
import db
from queries import CURATED, VIOLATIONS

st.set_page_config(page_title="Online Voting System", page_icon="🗳️", layout="wide")
db.init()
st.title("Online Voting System")
booth, admin, stats, lab = st.tabs(["Ballot booth", "Admin console", "Analytics", "SQL workbench"])

def secret(name, default):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default

def run(fn, ok):
    try:
        fn()
        st.success(ok)
    except (sqlite3.Error, ValueError) as e:
        st.error(db.friendly(e))

def pick(label, df, col="title", key=None):
    names = dict(zip(df["id"].tolist(), df[col]))
    return st.selectbox(label, list(names), format_func=names.get, key=key)

with booth:
    if "voter" not in st.session_state:
        with st.form("login"):
            no = st.text_input("Voter number")
            pw = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in"):
                try:
                    st.session_state.voter = db.login(no.strip().upper(), pw)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
    else:
        voter = st.session_state.voter
        if st.button("Sign out"):
            st.session_state.clear()
            st.rerun()
        if "receipt" in st.session_state:
            st.success("Ballot cast. Save this receipt ID; it is shown only in this session.")
            st.code(st.session_state.receipt)
        ballots = db.query("""SELECT e.id,e.title FROM elections e JOIN voter_eligibility x ON x.election_id=e.id
            WHERE x.voter_id=? AND e.status='OPEN' AND datetime('now') BETWEEN datetime(e.starts_at)
            AND datetime(e.ends_at) AND NOT EXISTS(SELECT 1 FROM ballot_receipts r
            WHERE r.election_id=e.id AND r.voter_id=x.voter_id)""", (voter,))
        if ballots.empty:
            st.info("No open ballots waiting for you.")
        else:
            eid = pick("Election", ballots)
            choices = {}
            for p in db.query("SELECT * FROM positions WHERE election_id=?", (eid,)).itertuples():
                c = db.query("SELECT id,full_name||' ('||party||') - '||COALESCE(manifesto,'') label "
                             "FROM candidates WHERE position_id=?", (p.id,))
                names = dict(zip(c["id"].tolist(), c["label"]))
                if p.max_selections == 1:
                    one = st.radio(p.title, list(names), format_func=names.get, index=None, key=f"p{p.id}")
                    choices[p.id] = [] if one is None else [one]
                else:
                    choices[p.id] = st.multiselect(f"{p.title} (up to {p.max_selections})", list(names),
                        format_func=names.get, max_selections=p.max_selections, key=f"p{p.id}")
            if st.button("Cast ballot", type="primary"):
                try:
                    st.session_state.receipt = db.cast_ballot(voter, eid, choices)
                    st.rerun()
                except (sqlite3.Error, ValueError) as e:
                    st.error(db.friendly(e))
    st.subheader("Verify a receipt")
    token = st.text_input("Receipt ID")
    if token:
        found = db.query("""SELECT e.title election,p.title position,r.cast_at FROM ballot_receipts r
            JOIN positions p ON p.id=r.position_id JOIN elections e ON e.id=r.election_id
            WHERE r.receipt_hash=?""", (db.sha(token.strip()),))
        if found.empty:
            st.warning("No ballot matches this receipt.")
        else:
            st.dataframe(found, hide_index=True)

with admin:
    if not st.session_state.get("admin"):
        pw = st.text_input("Admin password", type="password")
        if st.button("Unlock console"):
            if secrets.compare_digest(pw.encode(), str(secret("ADMIN_PASSWORD", "admin123")).encode()):
                st.session_state.admin = True
                st.rerun()
            db.audit("ADMIN_LOGIN_FAILED", "admin console")
            st.error("Wrong password.")
    else:
        with st.form("new_election"):
            st.subheader("Create election")
            title = st.text_input("Title")
            start = st.text_input("Starts (UTC, YYYY-MM-DD HH:MM:SS)", "2026-01-01 00:00:00")
            end = st.text_input("Ends (UTC)", "2027-12-31 23:59:59")
            if st.form_submit_button("Create draft") and title.strip():
                def create():
                    db.execute("INSERT INTO elections(title,starts_at,ends_at) VALUES(?,?,?)", (title.strip(), start, end))
                    db.audit("ELECTION_CREATED", title)
                run(create, "Draft created.")
        els = db.query("SELECT * FROM elections")
        eid = pick("Manage election", els, key="manage")
        status = els.loc[els.id == eid, "status"].iloc[0]
        st.write(f"Status: **{status}**")
        nxt = {"DRAFT": "OPEN", "OPEN": "CLOSED"}.get(status)
        if nxt and st.button(f"Change to {nxt}"):
            run(lambda: db.execute("UPDATE elections SET status=? WHERE id=?", (nxt, eid)), f"Now {nxt}.")
        if status == "DRAFT":
            with st.form("position"):
                name = st.text_input("Position title")
                seats = st.number_input("Seats", 1, 20, 1)
                mx = st.number_input("Max selections", 1, 20, 1)
                if st.form_submit_button("Add position") and name.strip():
                    def add_pos():
                        db.execute("INSERT INTO positions(election_id,title,seats,max_selections) VALUES(?,?,?,?)",
                                   (eid, name.strip(), seats, mx))
                        db.audit("POSITION_ADDED", name)
                    run(add_pos, "Position added.")
            pos = db.query("SELECT id,title FROM positions WHERE election_id=?", (eid,))
            if not pos.empty:
                with st.form("candidate"):
                    pid = pick("Position", pos)
                    cname = st.text_input("Candidate name")
                    party = st.text_input("Party", "Independent")
                    manifesto = st.text_area("Manifesto")
                    if st.form_submit_button("Register candidate") and cname.strip():
                        def add_cand():
                            db.execute("INSERT INTO candidates(election_id,position_id,full_name,party,manifesto) "
                                       "VALUES(?,?,?,?,?)", (eid, pid, cname.strip(), party, manifesto))
                            db.audit("CANDIDATE_ADDED", cname)
                        run(add_cand, "Candidate registered.")
        if status != "CLOSED":
            voters = db.query("SELECT id,voter_no FROM voters")
            vid = pick("Voter", voters, "voter_no")
            if st.button("Grant eligibility"):
                def grant():
                    db.execute("INSERT INTO voter_eligibility VALUES(?,?)", (eid, vid))
                    db.audit("ELIGIBILITY", f"election={eid} voter={vid}")
                run(grant, "Eligibility granted.")
        st.subheader("Audit log")
        st.dataframe(db.query("SELECT * FROM audit_log ORDER BY id DESC"), hide_index=True)

with stats:
    turnout = db.query("SELECT * FROM vw_turnout_by_election")
    a, b, c = st.columns(3)
    a.metric("Elections", len(turnout))
    b.metric("Open now", int((turnout.status == "OPEN").sum()))
    c.metric("Ballots (voter per election)", int(turnout.voted.sum()))
    st.plotly_chart(px.bar(turnout, x="election", y="turnout_pct", title="Turnout %"))
    eid = pick("Results for", db.query("SELECT id,title FROM elections"), key="results")
    board = db.query("SELECT * FROM vw_leaderboard WHERE election_id=? ORDER BY position,rnk", (eid,))
    if board.empty:
        st.info("No candidates yet.")
    else:
        st.plotly_chart(px.bar(board, x="candidate", y="votes", color="party", facet_col="position").update_xaxes(matches=None))
        st.dataframe(board.drop(columns=["election_id", "election"]), hide_index=True)
    if st.button("Refresh tallies"):
        st.rerun()

with lab:
    name = st.selectbox("Curated query", list(CURATED))
    sql = CURATED[name]
    st.code(sql, language="sql")
    result = db.query(sql)
    st.caption(f"{len(result)} rows")
    st.dataframe(result, hide_index=True)
    st.markdown("**Query plan**")
    st.dataframe(db.query("EXPLAIN QUERY PLAN " + sql), hide_index=True)  # fixed SQL only
    st.markdown("**Table row counts**")
    st.dataframe(db.query(" UNION ALL ".join(f"SELECT '{t}' AS table_name, COUNT(*) AS n FROM {t}" for t in
        ("voters", "elections", "positions", "candidates", "voter_eligibility", "ballot_receipts", "votes", "audit_log"))),
        hide_index=True)
    test = st.selectbox("Constraint test", list(VIOLATIONS))
    st.code(VIOLATIONS[test], language="sql")
    if st.button("Run test (always rolled back)"):
        with db.connect() as con:
            con.execute("BEGIN")
            try:
                con.execute(VIOLATIONS[test])
                st.warning("Statement was accepted (rolled back). Check the demo data.")
            except sqlite3.Error as e:
                st.error(f"Database rejected it: {e}")
            finally:
                if con.in_transaction:
                    con.execute("ROLLBACK")
    for f in ("schema.sql", "programmability.sql"):
        with st.expander(f):
            st.code((db.ROOT / f).read_text(), language="sql")
    if st.session_state.get("admin"):
        if st.button("Reset and re-seed database"):
            db.init(reset=True)
            st.session_state.clear()
            st.rerun()
    else:
        st.caption("Unlock the admin console to reset the database.")
