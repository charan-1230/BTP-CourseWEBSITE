"""Fill an EMPTY database with demo data for manual testing. Run from the repo root:
    .venv/bin/python -m scripts.seed_demo

It goes through the services, so every rule is respected, and it only adds rows (it never changes or deletes anything).
It refuses to run when the current semester already has a professor. Every demo account uses the password below.
"""
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models import PaperSubmission, TermPaperReview, User
from app.services import collaboration, discussions, modules, papers, proposals, submissions, term_papers, users

PASSWORD = "demo-pass-1"
DOMAIN = "demo.test"

PEOPLE = [  # (role, name, local part)
    ("professor", "Prof. Meera Rao", "prof"),
    ("TA", "Tara Iyer", "ta1"),
    ("TA", "Tarun Das", "ta2"),
    ("student", "Asha Nair", "asha"),
    ("student", "Ravi Kulkarni", "ravi"),
    ("student", "Neha Singh", "neha"),
    ("student", "Kiran Patel", "kiran"),
    ("student", "Divya Menon", "divya"),
    ("student", "Newbie Student", "newbie"),  # never does anything: tests the empty states
]

MODULES = [  # (name, description, [(title, url, year, doi, abstract)])
    ("Foundations of Distributed Systems", "Time, clocks and **failure models**. Start here.", [
        ("Time, Clocks, and the Ordering of Events in a Distributed System", "https://lamport.azurewebsites.net/pubs/time-clocks.pdf", "1978", "10.1145/359545.359563",
         "Defines the happened-before relation and logical clocks."),
        ("Impossibility of Distributed Consensus with One Faulty Process", "https://groups.csail.mit.edu/tds/papers/Lynch/jacm85.pdf", "1985", "10.1145/3149.214121", None),
        ("The Byzantine Generals Problem", "https://lamport.azurewebsites.net/pubs/byz.pdf", "1982", "10.1145/357172.357176", None),
    ]),
    ("Consensus Protocols", "Paxos, Raft and friends.", [
        ("The Part-Time Parliament", "https://lamport.azurewebsites.net/pubs/lamport-paxos.pdf", "1998", "10.1145/279227.279229", "The original Paxos paper."),
        ("In Search of an Understandable Consensus Algorithm", "https://raft.github.io/raft.pdf", "2014", None, "Raft."),
        ("Paxos Made Simple", "https://lamport.azurewebsites.net/pubs/paxos-simple.pdf", "2001", None, None),
    ]),
    ("Storage Systems", None, [
        ("The Google File System", "https://research.google/pubs/the-google-file-system/", "2003", "10.1145/945445.945450", None),
        ("Bigtable: A Distributed Storage System for Structured Data", "https://research.google/pubs/bigtable-a-distributed-storage-system-for-structured-data/", "2006", None, None),
    ]),
    ("Archived Topics", "Older readings kept for reference.", [
        ("Dynamo: Amazon's Highly Available Key-value Store", "https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf", "2007", None, None),
    ]),
    ("Empty Module", "No papers: use it to try deleting a module.", []),
]


def main() -> None:
    settings = get_settings()
    with get_session_factory()() as db:
        if users.users_repo.professor_exists(db, settings.current_semester):
            raise SystemExit(f"{settings.current_semester} already has a professor; refusing to seed a non-empty semester.")
        who = {local: users.create_user(db, name, f"{local}@{DOMAIN}", role, PASSWORD) for role, name, local in PEOPLE}
        ta1, asha, ravi, neha, kiran, divya = (who[k] for k in ("ta1", "asha", "ravi", "neha", "kiran", "divya"))

        everything = []
        for name, description, rows in MODULES:
            module = modules.create_module(db, ta1, name, description)
            for title, url, year, doi, abstract in rows:
                everything.append(papers.add_paper(db, ta1, module.module_id, title, url, abstract=abstract, publication_year=year, doi=doi))
        clocks, flp, _byz, paxos, raft, _simple, gfs = everything[:7]

        # Summaries: paper "clocks" is open (far deadline), "flp" is closed (deadline passed), the others accept summaries with no deadline.
        submissions.set_settings(db, ta1, clocks.paper_id, True, "2030-01-01T10:00")
        submissions.save_submission(db, asha, clocks.paper_id, "## Key idea\nLogical clocks give a **partial order** of events.")
        submissions.save_submission(db, ravi, clocks.paper_id, "Happened-before is the core relation.")
        db.add_all([PaperSubmission(paper_id=flp.paper_id, student_user_id=asha.user_id, content="No deterministic protocol is safe and live with one crash.")])
        db.commit()
        submissions.set_settings(db, ta1, flp.paper_id, True, "2020-01-01T10:00")

        # Discussions with nested replies, from students and staff.
        thread = discussions.create_discussion(db, asha, clocks.paper_id, "Why are logical clocks enough?", "I do not see why physical time is not needed.")
        top = discussions.add_comment(db, ravi, thread.discussion_id, "Because only the **order** of events matters here.")
        discussions.add_comment(db, asha, thread.discussion_id, "That makes sense, thanks!", top.comment_id)
        discussions.add_comment(db, ta1, thread.discussion_id, "Also see Section 4 of the paper.")
        discussions.add_comment(db, neha, thread.discussion_id, "What about concurrent events?")
        discussions.create_discussion(db, ravi, paxos.paper_id, "Paxos vs Raft", "Which one is easier to implement?")

        # Proposals: available, taken, and one graded (frozen).
        idea = proposals.create_proposal(db, asha, "Visualising Raft elections", "A browser tool that animates leader election.", "https://raft.github.io/")
        proposals.create_proposal(db, ravi, "Benchmarking consensus libraries", "Compare **etcd**, ZooKeeper and Consul under failures.")
        proposals.create_proposal(db, neha, "Clock drift study", "Measure NTP drift on cheap cloud VMs.")
        graded_idea = proposals.create_proposal(db, kiran, "Toy Paxos in Go", "A small Paxos implementation with tests.")

        # Term papers and collaboration: pending, accepted, rejected; plus a graded term paper.
        tp = term_papers.create_term_paper(db, asha, idea.proposal_id, "Raft Visualiser", "Interactive **demo** of leader election.", "https://github.com/demo/raft-visualiser")
        ravi_request = collaboration.request_collaboration(db, ravi, tp.term_paper_id, "I can do the front-end.")
        collaboration.resolve_request(db, asha, ravi_request.collaboration_request_id, "accept")
        collaboration.request_collaboration(db, neha, tp.term_paper_id, "Happy to write tests.")
        divya_request = collaboration.request_collaboration(db, divya, tp.term_paper_id, None)
        collaboration.resolve_request(db, asha, divya_request.collaboration_request_id, "reject")
        graded = term_papers.create_term_paper(db, kiran, graded_idea.proposal_id, "Toy Paxos", None, "https://github.com/demo/toy-paxos")
        db.add(TermPaperReview(term_paper_id=graded.term_paper_id, reviewer_user_id=ta1.user_id, grade=8))
        db.commit()

    print(f"Seeded {settings.current_semester}. Every account's password is {PASSWORD!r}: " + ", ".join(f"{local}@{DOMAIN}" for _, _, local in PEOPLE))


if __name__ == "__main__":
    main()
